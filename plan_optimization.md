# Optimization Plan: Speeding up PDF-to-Markdown Conversion

This document outlines architectural and implementation strategies to significantly improve the performance and throughput of the PDF-to-Markdown converter.

---

## 1. The Core Bottleneck: Sequential API Latency

Currently, the conversion process in `convert.py` operates sequentially:
1. **Render page $N$ to image.**
2. **Upload and send page $N$ to Gemini via `client.chat.completions.create`.**
3. **Wait** (idle network I/O + model inference time).
4. **Receive response and append to document.**
5. **Repeat for page $N+1$.**

For a 10-page document, where each page takes approximately 2–3 seconds to upload and process, the total execution time is **20–30 seconds**. As the page count scales, the wait time scales linearly ($O(N)$).

---

## 2. Primary Optimization: Parallel Page Processing 🚀

Since the primary bottleneck is I/O-bound (network latency and remote model inference), we can achieve a massive speedup by processing multiple pages concurrently.

### Proposed Approach: `concurrent.futures.ThreadPoolExecutor`
By dispatching API requests in a multi-threaded pool, we can process several pages simultaneously. This brings the execution timeline down to nearly $O(1)$ relative to the page count (up to the worker limit).

> [!NOTE]
> Python's Global Interpreter Lock (GIL) does not impact this approach because the threads spend >99% of their time waiting for network I/O (Gemini API responses).

### Proposed Code Design

Instead of the sequential loop, we introduce a threaded worker:

```python
import concurrent.futures

def process_single_page(page_index, b64_img, client):
    """Worker function executed in parallel threads."""
    try:
        response = client.chat.completions.create(
            model="gemini-2.5-flash",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Convert this PDF page into clean Markdown. Preserve all text, headers, and tables accurately. Do not include any preamble or commentary, just the Markdown content.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{b64_img}",
                            },
                        },
                    ],
                }
            ],
        )
        return page_index, response.choices[0].message.content
    except Exception as e:
        print(f"Error processing page {page_index + 1}: {e}")
        return page_index, f"\n\n* [Error: Failed to convert page {page_index + 1}] *\n\n"
```

Then, in the `main()` function:

```python
# Create tasks for all pages
tasks = [(i, img, client) for i, img in enumerate(base64_images)]

print(f"Processing {len(base64_images)} pages concurrently using ThreadPoolExecutor...")

# We use map to maintain order, or collect results and sort them
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
    # Submit all tasks
    futures = {executor.submit(process_single_page, idx, img, client): idx for idx, img, client in tasks}
    
    # Pre-allocate list for ordering
    markdown_pages = ["" for _ in base64_images]
    
    # Process as they complete to show active progress
    for future in concurrent.futures.as_completed(futures):
        idx = futures[future]
        try:
            page_idx, content = future.result()
            markdown_pages[page_idx] = content
            print(f"✓ Page {page_idx + 1}/{len(base64_images)} completed.")
        except Exception as exc:
            print(f"Page {idx + 1} generated an exception: {exc}")

full_markdown = "\n\n".join(markdown_pages)
```

### Expected Speedup
* **Sequential (Current)**: ~30 seconds for 10 pages.
* **Parallel (Threaded, `max_workers=5`)**: ~6–8 seconds for 10 pages (a **4x speedup**).

---

## 3. Secondary Optimization: Dynamic Scaling (DPI Tuning) 🖼️

Currently, the script hardcodes a `2.0` scale matrix to render high-resolution PNGs:
```python
pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
```
While high resolution (approx. 144 DPI) is ideal for complex tables and tiny fonts, it increases:
* Render times inside PyMuPDF.
* The size of the base64 payload transmitted over the network.
* Image token counts and processing latency within the Gemini model.

### Proposed Improvement: Adjustable Scaling
Add a `--scale` CLI argument (defaulting to `2.0` or `1.5`) so users can optimize for their specific documents:

```python
parser.add_argument(
    "--scale", 
    type=float, 
    default=1.5, 
    help="Image scaling factor. 1.0 = 72 DPI (fast, low-res), 2.0 = 144 DPI (slower, high-res)."
)
```

> [!TIP]
> Setting `--scale 1.5` reduces the total pixel area by **43.7%** compared to `2.0`, dramatically lowering network payload sizes and inference times with minimal impact on standard OCR legibility.

---

## 4. Alternative: Asynchronous I/O (`asyncio`) ⚡

An alternative concurrency model is asynchronous event-driven I/O using Python's `asyncio` and `AsyncOpenAI`:

* **Pros**: Lower memory overhead than threading; standard async pattern in modern Python.
* **Cons**: Requires refactoring the entire script's entry point to be async (`async def main()`, `await asyncio.gather(...)`), which can add complexity for a simple CLI utility.
* **Verdict**: Threading (`ThreadPoolExecutor`) is cleaner and highly performant for this specific script structure without requiring async refactoring.
