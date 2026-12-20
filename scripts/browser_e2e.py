"""Real browser workflow against a fresh local server; no preset decisions."""

import argparse
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright, expect
from verisight.util import stop_process_tree

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--executable")
    p.add_argument("--ocr", action="store_true")
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    example = ROOT / "examples/product-label-review"
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "VERISIGHT_OCR_CACHE_DIR": str(out / "ocr-cache")}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    log = (out / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "verisight", "serve", "--data", str(out / "data"), "--port", str(port)],
        env=env,
        stdout=log,
        stderr=log,
        start_new_session=(os.name != "nt"),
    )
    started = time.perf_counter()
    try:
        import urllib.request

        for _ in range(100):
            try:
                urllib.request.urlopen(base + "/health", timeout=2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("server did not start")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True, **({"executable_path": args.executable} if args.executable else {})
            )
            page = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base)
            expect(page.locator("#recent")).to_contain_text("No records yet")
            page.screenshot(path=str(out / "overview.png"), full_page=True)
            page.locator("[data-view=rules]").click()
            page.locator("#policyFile").set_input_files(example / "rules/rules.yaml")
            expect(page.locator("#policySource")).to_have_value(re.compile("label-document-review"))
            page.locator("#importRules").click()
            expect(page.locator("#ruleOutput")).to_contain_text("artifact_sha256")
            page.screenshot(path=str(out / "rules.png"), full_page=True)
            page.locator("[data-view=audits]").click()
            task = json.loads((example / ("task-ocr.json" if args.ocr else "task-evidence.json")).read_text())
            task["task_id"] = "browser-review"
            uploaded = []
            for material in task["materials"]:
                page.locator("#uploadRole").select_option(material["role"])
                page.locator("#materialFiles").set_input_files(example / material["path"])
                page.locator("#upload").click()
                expect(page.locator("#uploads")).to_contain_text(Path(material["path"]).name)
                uploaded.append(material)
            if not args.ocr:
                for e in task["evidence"]:
                    idx = next(
                        i for i, m in enumerate(task["materials"]) if m["material_id"] == e["material_id"]
                    )
                    e["material_id"] = "material-" + str(idx)
            page.locator("#taskSource").fill(json.dumps(task))
            page.locator("#provider").select_option("paddleocr" if args.ocr else "structured")
            page.screenshot(path=str(out / "materials.png"), full_page=True)
            page.locator("#runAudit").click()
            expect(page.locator("#decision")).to_have_text("PASS", timeout=120000)
            expect(page.locator("#checks .check")).to_have_count(6)
            result = json.loads(page.locator("#resultDetails").inner_text())
            assert len(result["evidence"]) == 6
            with page.expect_download() as dl:
                page.locator("#jsonExport").click()
            dl.value.save_as(str(out / "download.json"))
            assert json.loads((out / "download.json").read_text()) == result
            page.screenshot(path=str(out / "decision.png"), full_page=True)
            page.locator("[data-view=evidence]").click()
            e = next(e for e in result["evidence"] if e["fact_key"] == "document.valid_until")
            assert e["page_index"] == 1
            page.locator("#evidenceSelect").select_option(e["evidence_id"])
            expect(page.locator("#evidenceText")).to_contain_text("2028-03-31")
            page.wait_for_function(
                "id=>document.querySelector('#evidenceCanvas').dataset.evidenceId===id", arg=e["evidence_id"]
            )
            detail = json.loads(page.locator("#evidenceDetails").inner_text())
            assert detail["page_index"] == 1
            page.screenshot(path=str(out / "evidence.png"), full_page=True)
            page.locator("[data-view=versions]").click()
            page.locator("#regress").click()
            expect(page.locator("#versionOutput")).to_contain_text('"passed": true', timeout=120000)
            page.locator("#activate").click()
            expect(page.locator("#versionOutput")).to_contain_text('"active": "1.0.0"')
            for classification in ("accepted", "rejected", "needs_clarification"):
                page.locator("#feedbackClass").select_option(classification)
                page.locator("#saveFeedback").click()
                expect(page.locator("#feedbackOutput")).to_contain_text(classification)
            page.locator("#evaluate").click()
            expect(page.locator("#qualityOutput")).to_contain_text('"accuracy": 1', timeout=15000)
            page.screenshot(path=str(out / "quality.png"), full_page=True)
            from verisight.compiler import parse

            policy = parse((example / "rules/rules.yaml").read_bytes()).model_dump(mode="json")
            policy["version"] = "1.1.0"
            policy["description"] = "Reviewed wording, identical requirements"
            page.locator("[data-view=rules]").click()
            page.locator("#policySource").fill(json.dumps(policy))
            page.locator("#importRules").click()
            expect(page.locator("#ruleOutput")).to_contain_text("1.1.0")
            page.locator("[data-view=versions]").click()
            page.locator("#candidateVersion").select_option("1.1.0")
            page.locator("#baselineVersion").select_option("1.0.0")
            page.locator("#regress").click()
            expect(page.locator("#versionOutput")).to_contain_text('"unchanged": 1', timeout=120000)
            page.locator("#activate").click()
            expect(page.locator("#versionOutput")).to_contain_text('"active": "1.1.0"')
            page.locator("#rollback").click()
            expect(page.locator("#versionOutput")).to_contain_text('"active": "1.0.0"')
            policy["version"] = "1.2.0"
            policy["checks"][4]["assertion"] = {
                "op": "contains",
                "left": "label.warning",
                "value": "Outdoor use",
            }
            page.locator("[data-view=rules]").click()
            page.locator("#policySource").fill(json.dumps(policy))
            page.locator("#importRules").click()
            expect(page.locator("#ruleOutput")).to_contain_text("1.2.0")
            page.locator("[data-view=versions]").click()
            page.locator("#candidateVersion").select_option("1.2.0")
            page.locator("#baselineVersion").select_option("1.0.0")
            page.locator("#regress").click()
            expect(page.locator("#versionOutput")).to_contain_text('"introduced_errors": 1', timeout=120000)
            regression = json.loads(page.locator("#versionOutput").inner_text())
            assert not regression["passed"]
            page.screenshot(path=str(out / "regression.png"), full_page=True)
            page.locator("#activate").click()
            expect(page.locator("#notice")).to_contain_text("passing_regression_required")
            page.locator("#diffVersions").click()
            expect(page.locator("#versionOutput")).to_contain_text("Outdoor use")
            assert not errors, errors
            report = {
                "status": "PASS",
                "browser": browser.version,
                "provider": result["evidence"][0]["extraction_method"],
                "decision": result["label"],
                "evidence_count": len(result["evidence"]),
                "pdf_page_index": 1,
                "version_gate": True,
                "rollback": True,
                "feedback_classes": 3,
                "introduced_errors": regression["differences"]["introduced_errors"],
                "javascript_errors": errors,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }
            (out / "summary.json").write_text(json.dumps(report, indent=2))
            print(json.dumps(report))
            browser.close()
    finally:
        stop_process_tree(process)
        log.close()


if __name__ == "__main__":
    main()
