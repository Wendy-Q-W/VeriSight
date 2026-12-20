"""Explicit providers with bounded native parsing and real local OCR."""

import json
import re
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Protocol

from verisight.compiler import Policy
from verisight.models import AuditTask, Evidence, Fact, Material
from verisight.util import ReviewError, file_hash, safe_path, no_links, run_bounded

MAX_BYTES = 10_000_000
MAX_TOTAL = 25_000_000


class EvidenceProvider(Protocol):
    def extract(self, task: AuditTask, policy: Policy, root: Path): ...


def validate_file(path: Path):
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ReviewError("material_missing_or_too_large")
    raw = path.read_bytes()
    extension = path.suffix.lower()
    if extension == ".png" and raw.startswith(b"\x89PNG\r\n\x1a\n"):
        media = "image/png"
    elif extension in (".jpg", ".jpeg") and raw.startswith(b"\xff\xd8\xff"):
        media = "image/jpeg"
    elif extension == ".pdf" and raw.startswith(b"%PDF-"):
        media = "application/pdf"
    else:
        raise ReviewError("unsupported_or_mismatched_material_type")
    return media, file_hash(raw)


def native_extract(task: AuditTask, root: Path, ocr: bool, metrics=None):
    if not task.materials:
        return [], []
    requests = []
    total = 0
    for item in task.materials:
        path = safe_path(root, item.path)
        media, sha = validate_file(path)
        total += path.stat().st_size
        if total > MAX_TOTAL:
            raise ReviewError("total_material_size_limit")
        requests.append(
            {
                "path": str(path),
                "material_id": item.material_id,
                "role": item.role,
                "media_type": media,
                "sha256": sha,
                "original_name": path.name,
            }
        )
    python = os.environ.get("VERISIGHT_OCR_PYTHON", sys.executable) if ocr else sys.executable
    config = {
        "ocr": ocr,
        "cache_dir": os.environ.get("VERISIGHT_OCR_CACHE_DIR") if ocr else None,
        "materials": requests,
        "det_dir": os.environ.get("VERISIGHT_OCR_DET_DIR"),
        "rec_dir": os.environ.get("VERISIGHT_OCR_REC_DIR"),
    }
    if ocr and not all(config[k] and Path(str(config[k])).is_dir() for k in ("det_dir", "rec_dir")):
        raise ReviewError("ocr_local_models_required")
    if config["cache_dir"]:
        no_links(Path(str(config["cache_dir"]))).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="verisight-") as temp:
        output = Path(temp) / "response.json"
        config["output"] = str(output)
        env = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
            "HF_HUB_OFFLINE": "1",
            "MODELSCOPE_OFFLINE": "1",
            "OMP_NUM_THREADS": "4",
            "USERPROFILE": temp,
            "PADDLE_PDX_CACHE_HOME": temp,
            "PADDLE_HOME": temp,
            "XDG_CACHE_HOME": temp,
        }
        try:
            process = run_bounded(
                [python, str(Path(__file__).with_name("worker.py"))],
                input=json.dumps(config),
                encoding="utf-8",
                stdout=subprocess.DEVNULL,
                stderr=(
                    sys.stderr if os.environ.get("VERISIGHT_DEBUG_ERRORS") == "1" else subprocess.DEVNULL
                ),
                timeout=90 if ocr else 20,
                env=env,
            )
        except subprocess.TimeoutExpired:
            raise ReviewError("evidence_provider_timeout") from None
        if process.returncode or not output.exists():
            raise ReviewError("evidence_provider_crash")
        result = json.loads(output.read_text(encoding="utf-8"))
        if "error" in result:
            raise ReviewError(result["error"])
    if metrics is not None:
        metrics.update(result["metrics"])
    return [Material.model_validate(x) for x in result["materials"]], result["lines"]


def validate_references(task: AuditTask, materials: list[Material]):
    emap = {e.evidence_id: e for e in task.evidence}
    mmap = {m.material_id: m for m in materials}
    for e in task.evidence:
        m = mmap.get(e.material_id)
        if m is None or e.page_index >= m.page_count:
            raise ReviewError("evidence_source_missing_or_page_invalid")
    for f in task.facts:
        for eid in f.evidence_ids:
            if eid not in emap or emap[eid].fact_key != f.key:
                raise ReviewError("invalid_fact_evidence_reference")
        if f.status == "missing_confirmed":
            if not f.evidence_ids or any(
                not emap[i].coverage_confirmed or emap[i].status != "missing_confirmed"
                for i in f.evidence_ids
            ):
                raise ReviewError("missing_requires_confirmed_coverage")
        if f.status == "present" and f.evidence_ids:
            if any(
                emap[i].normalized_value != f.value or emap[i].status != "present" for i in f.evidence_ids
            ):
                raise ReviewError("fact_evidence_value_conflict")


class StructuredInputProvider:
    def extract(self, task, policy, root):
        materials, _ = native_extract(task, root, False)
        validate_references(task, materials)
        return task.facts, task.evidence, materials


class DisabledProvider:
    def extract(self, task, policy, root):
        materials, _ = native_extract(task, root, False)
        return [], [], materials


class PaddleOCRProvider:
    def extract(self, task, policy, root):
        self.metrics: dict[str, int] = {}
        materials, lines = native_extract(task, root, True, self.metrics)
        facts, evidence = [], []
        for spec in policy.extractors:
            values = []
            ids = []
            for line in lines:
                if line["role"] != spec.role:
                    continue
                raw = line["text"]
                if not raw.casefold().startswith(spec.prefix.casefold()):
                    continue
                value = raw[len(spec.prefix) :].strip()
                status = "present" if line["confidence"] >= 0.75 and value else "unreadable"
                if spec.value_type == "date" and status == "present":
                    from datetime import date

                    try:
                        date.fromisoformat(value)
                    except ValueError:
                        status = "unreadable"
                if spec.value_type == "number" and status == "present":
                    match = re.fullmatch(
                        r"([+-]?(?:[0-9]+(?:\.[0-9]+)?))\s*" + re.escape(spec.unit or ""), value
                    )
                    if match:
                        value = float(match.group(1))
                    else:
                        status = "unreadable"
                eid = "ev-" + file_hash(json.dumps([spec.key, line], sort_keys=True).encode())[:32]
                evidence.append(
                    Evidence.model_validate(
                        dict(
                            evidence_id=eid,
                            material_id=line["material_id"],
                            page_index=line["page_index"],
                            bbox_xyxy_normalized=line["bbox"],
                            raw_text=raw,
                            normalized_value=value if status == "present" else None,
                            fact_key=spec.key,
                            extraction_method="paddleocr",
                            status=status,
                        )
                    )
                )
                ids.append(eid)
                values.append((value, status))
            distinct = {v for v, s in values if s == "present"}
            present = len(distinct) == 1 and all(s == "present" for _, s in values)
            state = "present" if present else "unreadable" if values and not distinct else "unknown"
            facts.append(
                Fact.model_validate(
                    dict(
                        key=spec.key,
                        value=next(iter(distinct)) if present else None,
                        value_type=spec.value_type,
                        status=state,
                        evidence_ids=ids,
                        unit=spec.unit,
                    )
                )
            )
        return facts, evidence, materials


def render_page(path: Path, page: int) -> bytes:
    with tempfile.TemporaryDirectory(prefix="verisight-page-") as temp:
        output = Path(temp) / "page.png"
        try:
            result = run_bounded(
                [sys.executable, str(Path(__file__).with_name("pageworker.py"))],
                input=json.dumps({"path": str(path), "page": page, "output": str(output)}),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired:
            raise ReviewError("page_render_timeout") from None
        if result.returncode or not output.is_file() or output.stat().st_size > 20_000_000:
            raise ReviewError("page_render_error")
        return output.read_bytes()
