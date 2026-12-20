"""Render exactly one bounded PDF page in a disposable process."""

import json
from pathlib import Path
import sys
import pypdfium2 as pdfium

req = json.load(sys.stdin)
with pdfium.PdfDocument(Path(req["path"]).read_bytes()) as doc:
    if not 0 <= req["page"] < len(doc) <= 12:
        raise ValueError("page_limit")
    page = doc[req["page"]]
    try:
        w, h = page.get_size()
        if w * h * 4 > 16_000_000:
            raise ValueError("pixel_limit")
        bitmap = page.render(scale=2)
        image = bitmap.to_pil()
        image.save(req["output"], format="PNG")
        image.close()
        bitmap.close()
    finally:
        page.close()
