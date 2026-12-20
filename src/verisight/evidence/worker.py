"""Native decoder subprocess. No third-party service calls or downloaded models."""

import ctypes
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import socket
import sys
import warnings


def blocked(*args, **kwargs):
    raise OSError("network_disabled")


def native_path(value):
    if sys.platform != "win32":
        return value
    buffer = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetShortPathNameW(str(value), buffer, len(buffer)):
        raise ValueError("model_short_path_unavailable")
    return buffer.value


def run(request):
    setattr(socket.socket, "connect", blocked)
    setattr(socket.socket, "connect_ex", blocked)
    socket.getaddrinfo = blocked
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = 16_000_000
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    engine = None

    def get_engine():
        nonlocal engine
        if engine is not None:
            return engine
        from paddleocr import PaddleOCR

        engine = PaddleOCR(
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_detection_model_dir=native_path(request["det_dir"]),
            text_recognition_model_name="PP-OCRv5_mobile_rec",
            text_recognition_model_dir=native_path(request["rec_dir"]),
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            device="cpu",
            cpu_threads=4,
            enable_mkldnn=False,
        )
        return engine

    model_hashes = []
    cache = request.get("cache_dir")
    if cache:
        for folder in (request["det_dir"], request["rec_dir"]):
            for file in sorted(Path(folder).iterdir()):
                if file.is_file():
                    model_hashes.append([file.name, hashlib.sha256(file.read_bytes()).hexdigest()])
    metrics = {"ocr_invocations": 0, "cache_hits": 0, "pages": 0}
    materials, lines = [], []
    decoded_pixels = 0
    for item in request["materials"]:
        path = Path(item["path"])
        pages = []
        if item["media_type"] == "application/pdf":
            import pypdfium2 as pdfium

            with pdfium.PdfDocument(path.read_bytes()) as doc:
                if not 1 <= len(doc) <= 12:
                    raise ValueError("pdf_page_limit")
                for index in range(len(doc)):
                    page = doc[index]
                    try:
                        width, height = page.get_size()
                        if width * height * 4 > 16_000_000:
                            raise ValueError("pdf_pixel_limit")
                        decoded_pixels += width * height * 4
                        if decoded_pixels > 32_000_000:
                            raise ValueError("total_pixel_limit")
                        bitmap = page.render(scale=2)
                        pages.append(bitmap.to_pil().convert("RGB").copy())
                        bitmap.close()
                    finally:
                        page.close()
        else:
            with Image.open(path) as image:
                if image.format not in ("PNG", "JPEG") or getattr(image, "n_frames", 1) != 1:
                    raise ValueError("unsupported_image")
                if image.width * image.height > 16_000_000:
                    raise ValueError("image_pixel_limit")
                decoded_pixels += image.width * image.height
                if decoded_pixels > 32_000_000:
                    raise ValueError("total_pixel_limit")
                pages.append(image.convert("RGB"))
        materials.append(
            {k: item[k] for k in ("material_id", "role", "media_type", "sha256", "original_name")}
            | {"page_count": len(pages)}
        )
        metrics["pages"] += len(pages)
        if request["ocr"]:
            import numpy as np

            for index, image in enumerate(pages):
                width, height = image.size
                key = hashlib.sha256(
                    json.dumps(
                        [
                            item["sha256"],
                            index,
                            model_hashes,
                            version("paddleocr"),
                            version("paddlepaddle"),
                            "rgb-bgr/scale2/threads4/mkldnn-off/v1",
                        ],
                        sort_keys=True,
                    ).encode()
                ).hexdigest()
                cached = Path(cache) / (key + ".json") if cache else None
                from verisight.util import no_links, read_json, write_json

                if cached and no_links(cached).is_file():
                    saved = read_json(cached)
                    if (
                        saved["key"] != key
                        or hashlib.sha256(json.dumps(saved["lines"], sort_keys=True).encode()).hexdigest()
                        != saved["sha256"]
                    ):
                        raise ValueError("ocr_cache_integrity")
                    for line in saved["lines"]:
                        lines.append({**line, "material_id": item["material_id"], "role": item["role"]})
                    metrics["cache_hits"] += 1
                    continue
                offset = len(lines)
                result = list(get_engine().predict(np.array(image)[:, :, ::-1].copy()))[0]
                metrics["ocr_invocations"] += 1
                for text, score, polygon in zip(
                    result["rec_texts"], result["rec_scores"], result["rec_polys"]
                ):
                    points = np.asarray(polygon)
                    box = [
                        max(0.0, float(points[:, 0].min() / width)),
                        max(0.0, float(points[:, 1].min() / height)),
                        min(1.0, float(points[:, 0].max() / width)),
                        min(1.0, float(points[:, 1].max() / height)),
                    ]
                    if box[0] < box[2] and box[1] < box[3]:
                        lines.append(
                            {
                                "material_id": item["material_id"],
                                "role": item["role"],
                                "page_index": index,
                                "bbox": box,
                                "text": str(text),
                                "confidence": float(score),
                            }
                        )
                if cached:
                    extracted = lines[offset:]
                    write_json(
                        cached,
                        {
                            "key": key,
                            "lines": extracted,
                            "sha256": hashlib.sha256(
                                json.dumps(extracted, sort_keys=True).encode()
                            ).hexdigest(),
                        },
                    )
        for image in pages:
            image.close()
    return {"materials": materials, "lines": lines, "metrics": metrics}


if __name__ == "__main__":
    req = json.load(sys.stdin)
    try:
        result = run(req)
    except Exception as exc:
        if os.environ.get("VERISIGHT_DEBUG_ERRORS") == "1":
            import traceback

            traceback.print_exc()
        safe = {
            "pdf_page_limit",
            "total_pixel_limit",
            "pdf_pixel_limit",
            "image_pixel_limit",
            "unsupported_image",
            "ocr_cache_integrity",
            "model_short_path_unavailable",
        }
        result = {"error": str(exc) if str(exc) in safe else "native_decode_or_ocr_error"}
    Path(req["output"]).write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
