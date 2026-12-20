import json
import sys

from verisight.evaluation import evidence_quality, quality

if __name__ == "__main__":
    payload = json.load(sys.stdin)
    report = (
        quality(payload["results"], payload.get("truth"))
        if sys.argv[1] == "quality"
        else evidence_quality(payload["result"], payload.get("boxes"))
    )
    print(json.dumps(report, allow_nan=False))
