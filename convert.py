import sys
import argparse
import os
import base64

from pathlib import Path
from openai import OpenAI
import fitz  # PyMuPDF

def pdf_to_base64_images(pdf_path):
    """Convert PDF pages to base64 encoded PNG strings."""
    doc = fitz.open(pdf_path)
    base64_images = []
    for page in doc:
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # High resolution
        img_data = pix.tobytes("png")
        base64_images.append(base64.b64encode(img_data).decode("utf-8"))
    doc.close()
    return base64_images

def main():
    parser = argparse.ArgumentParser(description="Convert a PDF file to Markdown using Gemini Vision OCR.")
    parser.add_argument("pdf_file", help="Path to the input PDF file")
    args = parser.parse_args()

    input_path = Path(args.pdf_file)

    if not input_path.is_file():
        print(f"Error: The file '{input_path}' does not exist.")
        sys.exit(1)

    if input_path.suffix.lower() != '.pdf':
        print(f"Error: Expected a .pdf file, but got '{input_path.suffix}'.")
        sys.exit(1)

    output_path = input_path.with_suffix('.md')
    gemini_api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    if not gemini_api_key:
        print("Error: GEMINI_API_KEY environment variable is not set.")
        sys.exit(1)

    print(f"Processing: '{input_path}' using Gemini Vision OCR...")

    client = OpenAI(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key=gemini_api_key
    )

    try:
        base64_images = pdf_to_base64_images(input_path)
        full_markdown = []

        for i, b64_img in enumerate(base64_images):
            print(f"Processing page {i + 1}/{len(base64_images)}...")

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

            page_content = response.choices[0].message.content
            full_markdown.append(page_content)

        output_path.write_text("\n\n".join(full_markdown), encoding='utf-8')
        print(f"Success! Saved as: '{output_path}'")

    except Exception as e:
        print(f"Conversion failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
