"""Run reproducible local acceptance; keep raw logs in the explicitly chosen output directory."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import venv
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def source_digest():
    entries = {}
    for name in ("src", "tests", "scripts", "examples"):
        for p in sorted((ROOT / name).rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or any(v.endswith(".egg-info") for v in p.parts):
                continue
            data = p.read_bytes()
            if p.suffix in (".py", ".json", ".yaml", ".html", ".css", ".js", ".md"):
                data = data.replace(b"\r\n", b"\n")
            entries[p.relative_to(ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
    for name in ("pyproject.toml", "MANIFEST.in"):
        entries[name] = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}

    def run(name, command, cwd=ROOT):
        with (out / (name + ".log")).open("w", encoding="utf-8") as log:
            r = subprocess.run(
                list(map(str, command)), cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT
            )
        if r.returncode:
            raise RuntimeError(name + " failed; inspect its local log")

    xml = out / "pytest.xml"
    run(
        "pytest",
        [
            sys.executable,
            "-m",
            "pytest",
            "tests",
            "-m",
            "not ocr",
            "-q",
            "--basetemp",
            out / "pytest-temp",
            "--junitxml",
            xml,
        ],
    )
    stats = ET.parse(xml).getroot().find("testsuite").attrib
    run("lint", [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts", "--no-cache"])
    run("types", [sys.executable, "-m", "mypy", "src", "--cache-dir", out / "mypy"])
    run("build", [sys.executable, "-m", "build", "--outdir", out / "packages"])
    installs = {}
    for package in sorted((out / "packages").iterdir()):
        mode = "wheel" if package.suffix == ".whl" else "sdist"
        target = out / ("install-" + mode)
        venv.EnvBuilder(with_pip=True).create(target)
        python = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run(mode + "-install", [python, "-m", "pip", "install", str(package) + "[web,pdf]"])
        run(mode + "-check", [python, "-m", "pip", "check"])
        run(
            mode + "-smoke",
            [
                python,
                ROOT / "scripts/smoke_test.py",
                "--example",
                ROOT / "examples/product-label-review",
                "--out",
                out / (mode + "-smoke"),
            ],
            cwd=out,
        )
        installs[mode] = {
            "filename": package.name,
            "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
            "status": "PASS",
        }
    report = {
        "status": "PASS",
        "system": platform.system(),
        "release": platform.release(),
        "python": platform.python_version(),
        "source_sha256": source_digest(),
        "tests": int(stats["tests"]),
        "passed": int(stats["tests"]) - int(stats["skipped"]),
        "skipped": int(stats["skipped"]),
        "failures": int(stats["failures"]),
        "errors": int(stats["errors"]),
        "test_seconds": float(stats["time"]),
        "packages": installs,
        "lint": "PASS",
        "types": "PASS",
    }
    (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
