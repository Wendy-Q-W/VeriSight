import copy
import json
import subprocess
import sys
import time
import pytest
from fastapi.testclient import TestClient
from verisight.api import create_app
from verisight.audit import AuditService
from verisight.compiler import build, load
from verisight.evaluation import quality, run_plugin
from verisight.util import ReviewError
from verisight.versioning import Store


def test_version_gates_differences_and_exact_rollback(tmp_path, policy, task):
    store = Store(tmp_path / "data")
    rid = policy["rule_set_id"]
    baseline = build(json.dumps(policy), store.artifacts)
    with pytest.raises(ReviewError, match="regression"):
        store.activate(rid, "1.0.0")
    suite = [{"task": task, "expected": "pass"}]
    assert store.regression(rid, "1.0.0", suite, 1.0)["passed"]
    store.activate(rid, "1.0.0")
    policy["version"] = "1.1.0"
    policy["checks"][4]["assertion"] = {"op": "contains", "left": "label.warning", "value": "Outdoor use"}
    candidate = build(json.dumps(policy), store.artifacts)
    diff = store.regression(rid, "1.1.0", suite, 1.0, "1.0.0")
    assert not diff["passed"] and diff["differences"] == {"fixed": 0, "introduced_errors": 1, "unchanged": 0}
    with pytest.raises(ReviewError):
        store.activate(rid, "1.1.0")
    changed = [{"task": task, "expected": "reject"}]
    diff = store.regression(rid, "1.1.0", changed, 1.0, "1.0.0")
    assert diff["passed"] and diff["differences"]["fixed"] == 1
    store.activate(rid, "1.1.0")
    assert store.active(rid) == "1.1.0"
    assert store.rollback(rid)["active"] == "1.0.0"
    assert load(store.artifacts, rid, "1.0.0")["artifact_sha256"] == baseline["artifact_sha256"]
    assert load(store.artifacts, rid, "1.1.0")["artifact_sha256"] == candidate["artifact_sha256"]


def test_task_restart_cancel_retry_idempotency_and_feedback(tmp_path, task):
    root = tmp_path / "data"
    s = Store(root)
    assert s.reserve(task)
    assert not s.reserve(task)
    changed = copy.deepcopy(task)
    changed["review_date"] = "2027-04-16"
    with pytest.raises(ReviewError, match="idempotency"):
        s.reserve(changed)
    tid = task["task_id"]
    old = s.generation(tid)
    assert s.transition(tid, "running", expected=["queued"], generation=old)
    restarted = Store(root)
    assert restarted.task(tid)["status"] == "interrupted"
    assert restarted.transition(tid, "queued", expected=["interrupted"])
    new = restarted.generation(tid)
    assert new != old
    assert not restarted.transition(tid, "completed", expected=["running"], generation=old)
    assert restarted.transition(tid, "cancelled", expected=["queued"])
    for category in ("accepted", "rejected", "needs_clarification"):
        restarted.add_feedback(tid, category, "A user review")
    assert len(restarted.feedback(tid)) == 3
    with pytest.raises(ReviewError):
        restarted.add_feedback(tid, "other")
    restarted.delete(tid)
    with pytest.raises(ReviewError):
        restarted.task(tid)


def test_queue_bound_and_retention(tmp_path, task):
    s = Store(tmp_path / "data")
    for i in range(4):
        s.reserve({**task, "task_id": f"task-{i}"})
    with pytest.raises(ReviewError, match="queue_full"):
        s.reserve({**task, "task_id": "task-extra"})
    with pytest.raises(ReviewError):
        s.delete("task-0")
    assert s.prune(0) == 0
    s.transition("task-0", "cancelled")
    assert s.prune(0) == 1


def wait(client, tid):
    for _ in range(200):
        row = client.get("/audits/" + tid).json()
        if row["status"] in ("completed", "error"):
            return row
        time.sleep(0.05)
    pytest.fail("audit did not finish")


def test_api_upload_review_evidence_export_feedback_versions(tmp_path, example):
    with TestClient(
        create_app(tmp_path / "data"), base_url="http://127.0.0.1", headers={"X-VeriSight": "local"}
    ) as c:
        assert c.get("/health").json()["status"] == "ok"
        schema = c.get("/openapi.json").json()
        assert "/audits/{tid}/feedback" in schema["paths"]
        assert "No records" not in c.get("/").text
        raw = (example / "rules/rules.yaml").read_bytes()
        a = c.post("/rulesets", content=raw)
        assert a.status_code == 200, a.text
        task = json.loads((example / "task-evidence.json").read_text())
        for material in task["materials"]:
            p = example / material["path"]
            u = c.post("/materials", params={"name": p.name}, content=p.read_bytes())
            assert u.status_code == 200, u.text
            material["path"] = u.json()["path"]
        assert c.post("/audits", json=task).status_code == 200
        row = wait(c, task["task_id"])
        assert row["result"]["label"] == "pass", row
        result = row["result"]
        tid = task["task_id"]
        assert c.get(f"/audits/{tid}/report?format=json").json() == result
        assert "<html" in c.get(f"/audits/{tid}/report").text.lower()
        e = next(e for e in result["evidence"] if e["fact_key"] == "document.valid_until")
        assert e["page_index"] == 1
        detail = c.get("/evidence/" + e["evidence_id"], params={"task_id": tid}).json()
        assert c.get(detail["source_url"]).headers["content-type"] == "application/pdf"
        assert c.get(detail["page_url"]).content.startswith(bytes([137, 80, 78, 71]))
        assert c.get(f"/audits/{tid}/materials/" + e["material_id"] + "/pages/12").status_code == 404
        assert (
            c.post(f"/audits/{tid}/feedback", json={"classification": "accepted"}).json()[0]["classification"]
            == "accepted"
        )
        evaluation = c.post(f"/audits/{tid}/evaluate", json={"expected": "pass"}).json()
        assert evaluation["quality"]["report"]["accuracy"] == 1
        assert evaluation["evidence"]["report"]["valid_structure"]
        rid = task["rule_set_id"]
        v = task["version"]
        regression = c.post(
            f"/rulesets/{rid}/versions/{v}/regress", json={"cases": [{"task": task, "expected": "pass"}]}
        ).json()
        assert regression["passed"]
        assert c.post(f"/rulesets/{rid}/versions/{v}/activate", json={}).json()["active"] == v
        assert len(c.get(f"/audits/{tid}/events").json()) >= 3
        assert c.delete("/audits/" + tid).json()["deleted"] == tid


def test_cli_roundtrip_and_result_exit_codes(example, tmp_path):
    def command(*args):
        p = subprocess.run(
            [sys.executable, "-m", "verisight", *map(str, args)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return p.returncode, json.loads(p.stdout)

    root = tmp_path / "artifacts"
    out = tmp_path / "result.json"
    assert command("rules", "validate", example / "rules/rules.yaml")[0] == 0
    assert command("rules", "build", example / "rules/rules.yaml", "--out", root)[0] == 0
    code, result = command("audit", "run", "--task", example / "task.json", "--artifacts", root, "--out", out)
    assert code == 0 and result["label"] == "pass"
    assert (
        command("audit", "explain", "--result", out, "--format", "html", "--out", tmp_path / "report.html")[0]
        == 0
    )
    assert (
        command(
            "evaluate",
            "--result",
            out,
            "--truth",
            example / "expected/structured-truth.json",
            "--out",
            tmp_path / "quality.json",
        )[0]
        == 0
    )
    for name, label, code in [("model", "reject", 1), ("unknown", "ambiguous", 2), ("fault", None, 3)]:
        t = json.loads((example / "task.json").read_text())
        if name == "model":
            t["product"]["declared_model"] = "VENTA-864"
        if name == "unknown":
            t["facts"] = []
        if name == "fault":
            t["version"] = "9.0.0"
        source = tmp_path / (name + ".json")
        source.write_text(json.dumps(t))
        rc, res = command("audit", "run", "--task", source, "--artifacts", root, "--out", out)
        assert rc == code and res["label"] == label


def test_plugins_readonly_truth_is_explicit_and_failures_isolated(task, artifact, tmp_path):
    r = AuditService(artifact[0], tmp_path).run(task)
    snapshot = copy.deepcopy(r)
    q = run_plugin("quality", {"results": [r]})
    assert q["report"]["accuracy"] is None and q["report"]["correct_determinate_coverage"] is None
    q = quality([r], {r["task_id"]: "pass"})
    assert q["accuracy"] == q["correct_determinate_coverage"] == 1
    assert q["label_distribution"] == {"pass": 1, "reject": 0, "ambiguous": 0}
    with pytest.raises(ReviewError):
        quality([r], {"wrong-id": "pass"})
    with pytest.raises(ReviewError):
        quality([r, r])
    cases = [
        ("raise RuntimeError()", "plugin_crash"),
        ("import time;time.sleep(5)", "plugin_timeout"),
        ("print('not-json')", "plugin_invalid_output"),
        ("print('x'*2100000)", "plugin_output_limit"),
    ]
    for code, error in cases:
        failed = run_plugin(
            "quality",
            {"results": [r]},
            timeout=0.4 if "time.sleep" in code else 10,
            command=[sys.executable, "-c", code],
        )
        assert failed["status"] == "error" and failed["error_code"] == error
        assert run_plugin("evidence", {"result": r})["status"] == "completed"
        assert r == snapshot


def test_plugin_large_input_is_bounded_and_crash_closes_pipes():
    excessive = run_plugin("quality", {"padding": "x" * 2_000_000})
    assert excessive == {"status": "error", "error_code": "plugin_input_limit"}
    failed = run_plugin(
        "quality", {"padding": "x" * 1_000_000}, command=[sys.executable, "-c", "raise RuntimeError()"]
    )
    assert failed == {"status": "error", "error_code": "plugin_crash"}


def test_plugin_timeout_terminates_real_descendant(tmp_path):
    import psutil

    marker = tmp_path / "descendant.pid"
    grandchild = (
        "import os,time;from pathlib import Path;Path("
        + repr(str(marker))
        + ").write_text(str(os.getpid()));time.sleep(30)"
    )
    command = (
        "import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',"
        + repr(grandchild)
        + "]);time.sleep(30)"
    )
    result = run_plugin("quality", {}, timeout=3, command=[sys.executable, "-c", command])
    assert result == {"status": "error", "error_code": "plugin_timeout"}
    assert marker.exists(), "The descendant must actually start before timeout"
    pid = int(marker.read_text())
    try:
        assert psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        pass
