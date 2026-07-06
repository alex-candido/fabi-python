#!/usr/bin/env python3
"""
Crops image regions from a PDF given normalized box_2d coordinates.
Reads JSON from stdin, writes result to stdout. Does NOT write manifest.json —
the caller is responsible for accumulating crops across batches and writing the manifest.

Input (stdin JSON):
  {
    "pdf_path": "...",
    "output_dir": "...",
    "dpi": 216,
    "margin_pts": 2,
    "pages": [
      {
        "page": 1,
        "bboxes": [
          { "question_number": 91, "marker_index": 1, "box_2d": [110, 140, 443, 400], "confidence": "high" }
        ]
      }
    ]
  }

Output (stdout JSON):
  { "status": "ok", "total": 6, "output_dir": "...", "crops": [...] }

On error:
  { "status": "error", "message": "..." }  + exit code 1
"""

import json
import os
import sys

import fitz  # PyMuPDF

MIN_PX = 20


def crop_page(doc, page_number, bboxes, dpi, margin_pts, output_dir):
    if page_number < 1 or page_number > len(doc):
        raise ValueError(f"Page {page_number} out of range (PDF has {len(doc)} pages)")

    page = doc[page_number - 1]
    w, h = page.rect.width, page.rect.height
    matrix = fitz.Matrix(dpi / 72, dpi / 72)

    crops = []
    for bbox in bboxes:
        if isinstance(bbox, str):
            bbox = json.loads(bbox)
        box_2d = bbox["box_2d"]
        if isinstance(box_2d, str):
            box_2d = json.loads(box_2d)
        q = bbox["question_number"]
        idx = bbox["marker_index"]
        conf = bbox.get("confidence", "high")
        ymin, xmin, ymax, xmax = box_2d

        rect = fitz.Rect(
            xmin * w / 1000 - margin_pts,
            ymin * h / 1000 - margin_pts,
            xmax * w / 1000 + margin_pts,
            ymax * h / 1000 + margin_pts,
        ) & page.rect

        if rect.is_empty or rect.width < MIN_PX or rect.height < MIN_PX:
            crops.append({
                "question_number": q,
                "marker_index": idx,
                "filename": None,
                "confidence": "low",
                "box_2d_normalized": [ymin, xmin, ymax, xmax],
                "bbox_pts": None,
                "width_px": None,
                "height_px": None,
                "skipped": True,
            })
            continue

        pix = page.get_pixmap(matrix=matrix, clip=rect, alpha=False)

        if pix.width < MIN_PX or pix.height < MIN_PX:
            crops.append({
                "question_number": q,
                "marker_index": idx,
                "filename": None,
                "confidence": "low",
                "box_2d_normalized": [ymin, xmin, ymax, xmax],
                "bbox_pts": {"x0": round(rect.x0, 2), "y0": round(rect.y0, 2),
                             "x1": round(rect.x1, 2), "y1": round(rect.y1, 2)},
                "width_px": pix.width,
                "height_px": pix.height,
                "skipped": True,
            })
            continue

        filename = f"q{q}_{idx}.png"
        pix.save(os.path.join(output_dir, filename))

        crops.append({
            "question_number": q,
            "marker_index": idx,
            "filename": filename,
            "confidence": conf,
            "box_2d_normalized": [ymin, xmin, ymax, xmax],
            "bbox_pts": {"x0": round(rect.x0, 2), "y0": round(rect.y0, 2),
                         "x1": round(rect.x1, 2), "y1": round(rect.y1, 2)},
            "width_px": pix.width,
            "height_px": pix.height,
        })

    return crops


def crop_images(pdf_path, pages, dpi, margin_pts, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    doc = fitz.open(pdf_path)
    all_crops = []

    for page_entry in pages:
        page_number = int(page_entry["page"])
        bboxes = page_entry["bboxes"]
        if isinstance(bboxes, str):
            bboxes = json.loads(bboxes)
        crops = crop_page(doc, page_number, bboxes, dpi, margin_pts, output_dir)
        all_crops.extend(crops)

    doc.close()

    saved = [c for c in all_crops if not c.get("skipped")]
    return len(saved), os.path.abspath(output_dir), saved


if __name__ == "__main__":
    try:
        raw = sys.stdin.read()
        params = json.loads(raw)

        pdf_path   = params["pdf_path"]
        output_dir = params["output_dir"]
        dpi        = int(params.get("dpi", 216))
        margin_pts = float(params.get("margin_pts", 2))
        pages      = params["pages"]
        if isinstance(pages, str):
            pages = json.loads(pages)

        if not os.path.isfile(pdf_path):
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        total, abs_output_dir, crops = crop_images(pdf_path, pages, dpi, margin_pts, output_dir)

        print(json.dumps({
            "status": "ok",
            "total": total,
            "output_dir": abs_output_dir,
            "crops": crops,
        }))

    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
        sys.exit(1)
