import json
import pytest
from verisight.audit import AuditService
from verisight.audit.report import html_report
from verisight.util import file_hash


@pytest.mark.parametrize("index", range(18))
def test_each_original_check_with_traceable_materials(example, artifact, index):
    case = json.loads((example / "expected/cases.json").read_text())[index]
    result = AuditService(artifact[0], example).run(case["task"])
    assert result["execution_status"] == "completed", result
    assert result["label"] == case["expected"], result
    target = next(c for c in result["checks"] if c["check_id"] == case["target_check"])
    assert (
        target["truth_value"]
        == {"satisfied": "true", "violated": "false", "insufficient": "unknown"}[case["variant"]]
    )
    assert target["evidence_ids"]
    assert result["rule_artifact_sha256"] == artifact[1]["artifact_sha256"]
    for material in result["materials"]:
        inp = next(m for m in case["task"]["materials"] if m["material_id"] == material["material_id"])
        assert material["sha256"] == file_hash((example / inp["path"]).read_bytes())
    for e in result["evidence"]:
        material = next(m for m in result["materials"] if m["material_id"] == e["material_id"])
        assert e["page_index"] < material["page_count"]
        assert e["extraction_method"] == "manual"
    assert result["trace_id"]


def test_structured_example_without_optional_evidence_decoding(task, artifact, tmp_path):
    r = AuditService(artifact[0], tmp_path).run(task)
    assert r["label"] == "pass", r
    assert not r["materials"] and not r["evidence"]


@pytest.mark.parametrize(
    "mutation,expected",
    [
        ("missing-artifact", "error"),
        ("disabled", "ambiguous"),
        ("bad-type", "error"),
        ("missing-model", "ambiguous"),
        ("bad-date", "error"),
        ("bad-unit", "error"),
        ("category", "pass"),
        ("exception", "pass"),
        ("tool-error", "error"),
    ],
)
def test_independent_faults_are_not_business_unknown(task, artifact, example, mutation, expected):
    if mutation == "missing-artifact":
        task["version"] = "9.0.0"
    if mutation == "disabled":
        task.update(provider="disabled", facts=[], evidence=[])
    if mutation == "bad-type":
        task["product"]["declared_model"] = 100
    if mutation == "missing-model":
        task["facts"] = [f for f in task["facts"] if f["key"] != "label.model"]
    if mutation == "bad-date":
        task["review_date"] = "2027-19-01"
    if mutation == "bad-unit":
        next(f for f in task["facts"] if f["key"] == "label.voltage")["unit"] = "W"
    if mutation == "category":
        task["product"]["category"] = "other"
    if mutation == "exception":
        task["product"]["demo_only"] = True
        next(f for f in task["facts"] if f["key"] == "document.valid_until")["value"] = "2020-01-01"
    if mutation == "tool-error":
        task["materials"] = [{"material_id": "bad", "role": "label_photo", "path": "does-not-exist.png"}]
    result = AuditService(artifact[0], example).run(task)
    if expected == "error":
        assert result["execution_status"] == "error" and result["label"] is None
    else:
        assert result["label"] == expected and result["execution_status"] == "completed", result


def test_report_escapes_untrusted_text(task, artifact, tmp_path):
    task["product"]["declared_model"] = "<script>alert(1)</script>"
    r = AuditService(artifact[0], tmp_path).run(task)
    rendered = html_report(r)
    assert "<script>" not in rendered
    assert "label-document-review" in rendered
