"""Generate public, versioned JSON contracts from the implementation."""

import json
from pathlib import Path
from verisight.compiler import Policy
from verisight.models import AuditTask, AuditResult, Evidence, Fact, Material, RuleArtifact, CheckResult

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / "src/verisight/schemas"
    folder.mkdir(exist_ok=True)
    for model in (Policy, AuditTask, AuditResult, Evidence, Fact, Material, RuleArtifact, CheckResult):
        schema = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        version = "1.1" if model is Policy else "1.0"
        (folder / (model.__name__ + "." + version + ".json")).write_text(
            json.dumps(schema, indent=2), encoding="utf-8"
        )
    old = folder / "Policy.1.0.json"
    if old.exists():
        old.unlink()


if __name__ == "__main__":
    main()
