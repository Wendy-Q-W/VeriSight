"""Inventory installed distribution metadata without publishing local environment paths."""

import argparse
from importlib.metadata import distributions
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    locked = []
    for d in sorted(distributions(), key=lambda v: v.metadata["Name"].lower()):
        name = d.metadata["Name"]
        if name.lower() == "verisight":
            continue
        license = (
            d.metadata.get("License-Expression")
            or d.metadata.get("License")
            or "; ".join(v for v in d.metadata.get_all("Classifier", []) if v.startswith("License ::"))
            or "REVIEW REQUIRED"
        )
        files = [
            str(v).replace("\\", "/").split("/")[-1]
            for v in (d.files or [])
            if "license" in str(v).lower() or "copying" in str(v).lower()
        ]
        rows.append(
            {
                "name": name,
                "version": d.version,
                "license_metadata": license[:2000],
                "license_filenames": sorted(set(files)),
            }
        )
        locked.append(name + "==" + d.version)
    (args.out / "dependencies.json").write_text(
        json.dumps(
            {
                "scope": "Installed dependency metadata; binary components retain their upstream notices. No third-party binaries or model weights are bundled in this source distribution.",
                "packages": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (args.out / "constraints.txt").write_text("\n".join(locked) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "packages": len(rows),
                "missing_license_metadata": [
                    r["name"] for r in rows if r["license_metadata"] == "REVIEW REQUIRED"
                ],
            }
        )
    )


if __name__ == "__main__":
    main()
