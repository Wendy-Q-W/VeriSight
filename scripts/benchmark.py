"""Measure actual wall time and sampled process-tree RSS; no inference estimates."""

import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import threading
import time
import psutil
from verisight.audit import AuditService
from verisight.compiler import build


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--ocr", action="store_true")
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    example = Path(__file__).resolve().parents[1] / "examples/product-label-review"
    build((example / "rules/rules.yaml").read_bytes(), out / "artifacts")
    service = AuditService(out / "artifacts", example)
    task = json.loads((example / "task.json").read_text())
    times = []
    for _ in range(100):
        start = time.perf_counter()
        r = service.run(task)
        times.append((time.perf_counter() - start) * 1000)
        assert r["label"] == "pass"
    peak = 0
    stop = threading.Event()
    parent = psutil.Process()

    def sample():
        nonlocal peak
        while not stop.is_set():
            rss = 0
            for proc in [parent, *parent.children(recursive=True)]:
                try:
                    rss += proc.memory_info().rss
                except psutil.Error:
                    pass
            peak = max(peak, rss)
            stop.wait(0.05)

    rows = []
    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        if args.ocr:
            os.environ["VERISIGHT_OCR_CACHE_DIR"] = str(out / "cache")
            task = json.loads((example / "task-ocr.json").read_text())
            for mode in ("cold", "cached"):
                start = time.perf_counter()
                r = service.run(task)
                elapsed = time.perf_counter() - start
                assert r["label"] == "pass", r
                rows.append(
                    {
                        "mode": mode,
                        "wall_seconds": round(elapsed, 3),
                        "label": r["label"],
                        **r["execution_metrics"],
                    }
                )
    finally:
        stop.set()
        thread.join(timeout=3)
    report = {
        "python": platform.python_version(),
        "system": platform.system(),
        "structured_runs": 100,
        "structured_median_ms": round(statistics.median(times), 3),
        "structured_p95_ms": round(sorted(times)[94], 3),
        "ocr_runs": rows,
        "sampled_process_tree_peak_rss_bytes": peak,
        "memory_method": "Sum of RSS for this Python process and descendants every 50 ms; shared pages can be counted more than once; not an exact maximum or isolated CPU benchmark.",
    }
    (out / "performance.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
