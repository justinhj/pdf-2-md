# Project Overview
`pdf-to-md-converter` is a robust utility that converts PDF files into Markdown format using Gemini's Vision capabilities. Instead of relying on fragile internal PDF text extraction, it treats each page as an image and uses Gemini 2.0 Flash to perform full-page OCR, ensuring high accuracy even for documents with broken encodings (CID issues) or complex layouts.

## Main Technologies
- **Python**: (>=3.10)
- **Gemini 2.0 Flash**: Used via the OpenAI-compatible endpoint for high-quality Vision OCR.
- **PyMuPDF (fitz)**: Used to convert PDF pages into high-resolution images.
- **OpenAI Python Client**: Used to communicate with the Gemini API.
- **uv**: Used for project management and dependency handling.

## Architecture
- `convert.py`: The main CLI script. It performs the following steps:
    1. Converts each PDF page into a base64-encoded PNG image using PyMuPDF.
    2. Sends each image to Gemini with a prompt to convert the visual content into Markdown.
    3. Concatenates the results into a single `.md` file.
- `pyproject.toml`: Manages dependencies including `pymupdf` and `openai`.

# Building and Running

## Installation
Ensure you have `uv` installed. Sync the environment:
```bash
uv sync
```

## Running the Converter
The script **requires** a Gemini API key.
```bash
export GEMINI_API_KEY="your_api_key_here"
uv run convert.py <path_to_pdf_file>
```
The script will generate a Markdown file in the same directory as the input PDF.

# Development Conventions

## Dependency Management
Dependencies are managed via `uv`. 
- `pymupdf`: Handles the PDF-to-Image conversion.
- `openai`: Provides the interface to the Gemini API.

## Code Style
- Follow PEP 8 guidelines.
- The script uses `gemini-2.0-flash` for the best balance of speed and OCR quality.
- High-resolution (2x scaling) image conversion is used to ensure small text is readable by the model.
