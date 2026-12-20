"""Real inference; opt in with explicit existing model directories. No model downloads."""

import copy
import json
import os
import pytest
from verisight.audit import AuditService
from verisight.compiler import build
from verisight.evaluation import evidence_quality

pytestmark = pytest.mark.ocr


@pytest.fixture(scope="module")
def real_run(tmp_path_factory):
    if not all(
        os.environ.get(k) for k in ("VERISIGHT_OCR_PYTHON", "VERISIGHT_OCR_DET_DIR", "VERISIGHT_OCR_REC_DIR")
    ):
        pytest.skip("Explicit local OCR runtime and models are required")
    from pathlib import Path

    example = Path(__file__).resolve().parents[2] / "examples/product-label-review"
    root = tmp_path_factory.mktemp("real-ocr")
    os.environ["VERISIGHT_OCR_CACHE_DIR"] = str(root / "cache")
    build((example / "rules/rules.yaml").read_bytes(), root / "artifacts")
    task = json.loads((example / "task-ocr.json").read_text())
    service = AuditService(root / "artifacts", example)
    result = service.run(task)
    assert result["execution_status"] == "completed", result
    return service, task, result, example


def test_real_text_source_bbox_page_and_business_decision(real_run):
    _, task, r, example = real_run
    assert r["label"] == "pass", r
    assert len(r["evidence"]) == 6
    assert r["execution_metrics"] == {"ocr_invocations": 4, "cache_hits": 0, "pages": 4}
    assert all(e["extraction_method"] == "paddleocr" for e in r["evidence"])
    date = next(e for e in r["evidence"] if e["fact_key"] == "document.valid_until")
    assert date["page_index"] == 1 and "2028-03-31" in date["raw_text"]
    boxes = json.loads((example / "expected/regions.json").read_text())
    by_eid = {e["evidence_id"]: boxes[e["fact_key"]] for e in r["evidence"]}
    eq = evidence_quality(r, by_eid)
    assert eq["valid_structure"] and min(eq["iou"].values()) > 0.6, eq
    assert {f["key"]: f["value"] for f in r["facts"]}["manual.voltage"] == 12.0


def test_cache_does_not_mix_pages_or_material_identity(real_run):
    service, task, r, _ = real_run
    task = copy.deepcopy(task)
    for m in task["materials"]:
        m["material_id"] += "-new"
    cached = service.run(task)
    assert cached["label"] == r["label"]
    assert cached["execution_metrics"] == {"ocr_invocations": 0, "cache_hits": 4, "pages": 4}
    assert all(e["material_id"].endswith("-new") for e in cached["evidence"])
    assert all(e["page_index"] == 1 for e in cached["evidence"] if e["fact_key"] == "document.valid_until")


def test_real_conflicting_sources_are_preserved_unknown(real_run):
    service, task, _, _ = real_run
    task = copy.deepcopy(task)
    task["materials"].append(
        {
            "material_id": "other-label",
            "role": "label_photo",
            "path": "materials/cases/label-002-violated/label.png",
        }
    )
    r = service.run(task)
    assert r["execution_status"] == "completed", r
    model = next(f for f in r["facts"] if f["key"] == "label.model")
    assert model["status"] == "unknown" and model["value"] is None
    assert {e["normalized_value"] for e in r["evidence"] if e["fact_key"] == "label.model"} == {
        "VENTA-256",
        "VENTA-864",
    }
    assert r["label"] == "ambiguous"


@pytest.mark.parametrize("name", ["blank-label.png", "blurred-label.png"])
def test_real_low_information_never_confirms_absence(real_run, name):
    service, task, _, _ = real_run
    task = copy.deepcopy(task)
    task["materials"] = [{"material_id": "low-info", "role": "label_photo", "path": "materials/" + name}]
    r = service.run(task)
    assert r["execution_status"] == "completed", r
    assert all(f["status"] != "missing_confirmed" for f in r["facts"])
    assert r["label"] == "ambiguous", r
