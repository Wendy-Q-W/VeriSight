"""Exercise an installed distribution, including actual loopback HTTP and exports."""

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
from verisight.util import stop_process_tree


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--example", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    def cli(*items):
        r = subprocess.run(
            [sys.executable, "-m", "verisight", *map(str, items)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=args.out,
        )
        if r.returncode:
            raise RuntimeError(r.stdout + r.stderr)
        return json.loads(r.stdout)

    cli("--help") if False else None
    source = args.example / "rules/rules.yaml"
    art = args.out / "artifacts"
    result = args.out / "result.json"
    cli("rules", "validate", source)
    cli("rules", "build", source, "--out", art)
    review = cli("audit", "run", "--task", args.example / "task.json", "--artifacts", art, "--out", result)
    assert review["label"] == "pass" and len(review["checks"]) == 6
    cli("audit", "explain", "--result", result, "--format", "html", "--out", args.out / "report.html")
    evaluated = cli(
        "evaluate",
        "--result",
        result,
        "--truth",
        args.example / "expected/structured-truth.json",
        "--out",
        args.out / "quality.json",
    )
    assert evaluated["quality"]["report"]["accuracy"] == 1
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, "-m", "verisight", "serve", "--port", str(port), "--data", str(args.out / "data")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=args.out,
        start_new_session=(os.name != "nt"),
    )
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    assert json.load(r)["status"] == "ok"
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("HTTP startup failed")
        for path, expected in [
            ("/", "VeriSight"),
            ("/app.js", "runAudit"),
            ("/style.css", "body"),
            ("/openapi.json", "/audits"),
        ]:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}" + path) as r:
                assert expected in r.read().decode()
    finally:
        stop_process_tree(server)
    print(
        json.dumps(
            {
                "status": "PASS",
                "checks": 6,
                "label": review["label"],
                "cli": True,
                "http": True,
                "web_assets": True,
                "evaluation": True,
            }
        )
    )


if __name__ == "__main__":
    main()
