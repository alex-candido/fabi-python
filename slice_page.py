#!/usr/bin/env python3
"""
Slices one page from a PDF into a single-page PDF.
Reads JSON from stdin, writes result to stdout.

Input (stdin JSON):
  { "pdf_path": "...", "page": 6, "output_dir": "..." }

Output (stdout JSON):
  { "status": "ok", "path": "/abs/path/page_06.pdf", "width_pts": 566.9, "height_pts": 779.5 }

On error:
  { "status": "error", "message": "..." }  + exit code 1
"""

import json
import os
import sys

import fitz  # PyMuPDF


def slice_page(pdf_path, page_number, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    doc = fitz.open(pdf_path)
    if page_number < 1 or page_number > len(doc):
        doc.close()
        raise ValueError(f"Page {page_number} out of range (PDF has {len(doc)} pages)")

    page = doc[page_number - 1]
    width_pts = page.rect.width
    height_pts = page.rect.height

    out_path = os.path.join(output_dir, f"page_{page_number:02d}.pdf")
    new_doc = fitz.open()
    new_doc.insert_pdf(doc, from_page=page_number - 1, to_page=page_number - 1)
    new_doc.save(out_path)
    new_doc.close()
    doc.close()

    return os.path.abspath(out_path), width_pts, height_pts


if __name__ == "__main__":
    try:
        raw = sys.stdin.read()
        params = json.loads(raw)

        pdf_path = params["pdf_path"]
        page_number = int(params["page"])
        output_dir = params["output_dir"]

        if not os.path.isfile(pdf_path):
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        path, width_pts, height_pts = slice_page(pdf_path, page_number, output_dir)

        print(json.dumps({
            "status": "ok",
            "path": path,
            "width_pts": round(width_pts, 4),
            "height_pts": round(height_pts, 4),
        }))

    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
        sys.exit(1)
