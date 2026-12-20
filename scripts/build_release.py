"""Build local wheel/sdist; no remote services or upload steps."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("dist"))
    args = p.parse_args()
    subprocess.run([sys.executable, "-m", "build", "--outdir", str(args.out)], check=True)
    print(
        json.dumps(
            {
                f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                for f in sorted(args.out.iterdir())
                if f.suffix in (".whl", ".gz")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
