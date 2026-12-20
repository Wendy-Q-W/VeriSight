"""Metrics require explicit truth; semantic evidence support is never fabricated."""

import json
import os
import subprocess
import sys
import tempfile
import threading

from verisight.util import ReviewError, stop_process_tree

LABELS = ("pass", "reject", "ambiguous")


def quality(results: list[dict], truth: dict | None = None):
    ids = [r["task_id"] for r in results]
    if len(ids) != len(set(ids)):
        raise ReviewError("duplicate_evaluation_result")
    if truth is not None and (set(truth) != set(ids) or any(v not in LABELS for v in truth.values())):
        raise ReviewError("truth_result_identity_mismatch")
    n = len(results)
    errors = sum(r["execution_status"] != "completed" for r in results)
    out = {
        "count": n,
        "error_rate": errors / n if n else 0.0,
        "coverage": sum(
            r["execution_status"] == "completed" and r["label"] in ("pass", "reject") for r in results
        )
        / n
        if n
        else 0.0,
        "accuracy": None,
        "per_class": None,
        "truth_supplied": truth is not None,
    }
    out["label_distribution"] = {
        label: sum(r["label"] == label and r["execution_status"] == "completed" for r in results)
        for label in LABELS
    }
    out["correct_determinate_coverage"] = None
    if truth is not None:
        out["correct_determinate_coverage"] = (
            sum(
                r["execution_status"] == "completed"
                and r["label"] in ("pass", "reject")
                and r["label"] == truth[r["task_id"]]
                for r in results
            )
            / n
            if n
            else 0.0
        )
        out["accuracy"] = (
            sum(r["execution_status"] == "completed" and r["label"] == truth[r["task_id"]] for r in results)
            / n
            if n
            else 0.0
        )
        classes = {}
        for label in LABELS:
            tp = sum(
                r["execution_status"] == "completed" and r["label"] == label and truth[r["task_id"]] == label
                for r in results
            )
            predicted = sum(r["label"] == label and r["execution_status"] == "completed" for r in results)
            actual = sum(v == label for v in truth.values())
            classes[label] = {
                "precision": tp / predicted if predicted else None,
                "recall": tp / actual if actual else None,
                "support": actual,
            }
        out["per_class"] = classes
    return out


def evidence_quality(result: dict, boxes: dict | None = None):
    evidence = {e["evidence_id"]: e for e in result.get("evidence", [])}
    materials = {m["material_id"]: m for m in result.get("materials", [])}
    issues, ious = [], {}
    for check in result["checks"]:
        for eid in check["evidence_ids"]:
            if eid not in evidence:
                issues.append("missing_reference:" + eid)
    for eid, item in evidence.items():
        source = materials.get(item["material_id"])
        if not source or not 0 <= item["page_index"] < source["page_count"]:
            issues.append("invalid_source:" + eid)
        x1, y1, x2, y2 = item["bbox_xyxy_normalized"]
        if not 0 <= x1 < x2 <= 1 or not 0 <= y1 < y2 <= 1:
            issues.append("invalid_bbox:" + eid)
        if boxes and eid in boxes:
            a, b, c, d = boxes[eid]
            inter = max(0, min(x2, c) - max(x1, a)) * max(0, min(y2, d) - max(y1, b))
            union = (x2 - x1) * (y2 - y1) + (c - a) * (d - b) - inter
            ious[eid] = inter / union if union > 0 else 0.0
    return {"valid_structure": not issues, "issues": issues, "semantic_support": "unverified", "iou": ious}


def run_plugin(kind: str, payload: dict, timeout: float = 10, command: list[str] | None = None):
    if kind not in ("quality", "evidence"):
        raise ReviewError("unknown_plugin")
    # Custom commands are trusted local Python extensions, never HTTP or DSL inputs.
    data = json.dumps(payload, allow_nan=False).encode("utf-8")
    if len(data) > 2_000_000:
        return {"status": "error", "error_code": "plugin_input_limit"}
    with tempfile.TemporaryDirectory(prefix="verisight-eval-") as tmp:
        output = bytearray()
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        try:
            process = subprocess.Popen(
                command or [sys.executable, "-m", "verisight.evaluation.worker", kind],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=tmp,
                env=env,
                start_new_session=(os.name != "nt"),
            )
        except OSError:
            return {"status": "error", "error_code": "plugin_start_failed"}

        def supply():
            assert process.stdin is not None
            try:
                process.stdin.write(data)
                process.stdin.close()
            except OSError:
                pass

        def collect():
            assert process.stdout is not None
            while True:
                chunk = process.stdout.read(65536)
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > 2_000_000:
                    stop_process_tree(process)
                    break

        writer = threading.Thread(target=supply, daemon=True)
        reader = threading.Thread(target=collect, daemon=True)
        writer.start()
        reader.start()
        timed_out = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            stop_process_tree(process)
            process.wait()
        writer.join(timeout=2)
        reader.join(timeout=2)
        assert process.stdout is not None and process.stdin is not None
        process.stdout.close()
        try:
            process.stdin.close()
        except OSError:
            pass
        if len(output) > 2_000_000:
            return {"status": "error", "error_code": "plugin_output_limit"}
        if timed_out:
            return {"status": "error", "error_code": "plugin_timeout"}
        if process.returncode:
            return {"status": "error", "error_code": "plugin_crash"}
        try:
            return {"status": "completed", "report": json.loads(output)}
        except (ValueError, TypeError):
            return {"status": "error", "error_code": "plugin_invalid_output"}
