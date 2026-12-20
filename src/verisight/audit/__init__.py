"""One audit service shared by CLI and HTTP adapters."""

from pathlib import Path
import time
import uuid

from pydantic import ValidationError

from verisight.compiler import Policy, load
from verisight.core import execute
from verisight.evidence import EvidenceProvider, DisabledProvider, PaddleOCRProvider, StructuredInputProvider
from verisight.models import AuditResult, AuditTask
from verisight.util import ReviewError


class AuditService:
    def __init__(self, artifacts: Path, material_root: Path):
        self.artifacts, self.material_root = artifacts, material_root

    def run(self, value: dict) -> dict:
        start = time.perf_counter()
        task_id = value.get("task_id", "invalid")
        ruleset, version = value.get("rule_set_id", "invalid"), value.get("version", "invalid")
        artifact_hash = None
        checks, facts, evidence, materials = [], [], [], []
        metrics: dict[str, int] = {}
        error = None
        label = None
        try:
            task = AuditTask.model_validate(value)
            artifact = load(self.artifacts, task.rule_set_id, task.version)
            artifact_hash = artifact["artifact_sha256"]
            policy = Policy.model_validate(artifact["ir"])
            providers: dict[str, type[EvidenceProvider]] = {
                "structured": StructuredInputProvider,
                "paddleocr": PaddleOCRProvider,
                "disabled": DisabledProvider,
            }
            if policy.fields:
                from verisight.core import lookup
                from datetime import date

                facts_by_key = {f.key: f for f in task.facts}
                for name, declaration in policy.fields.items():
                    value, status, _, unit = lookup(name, task, facts_by_key, policy.fields)
                    if status != "present":
                        continue
                    expected = declaration.value_type
                    if name in facts_by_key and facts_by_key[name].value_type != expected:
                        raise ReviewError("declared_field_type_mismatch")
                    if expected in ("string", "date") and not isinstance(value, str):
                        raise ReviewError("declared_field_type_mismatch")
                    if expected == "date":
                        date.fromisoformat(value)
                    if expected == "number" and (type(value) not in (int, float) or unit != declaration.unit):
                        raise ReviewError("declared_numeric_type_or_unit")
                    if expected == "boolean" and type(value) is not bool:
                        raise ReviewError("declared_field_type_mismatch")
            provider = providers[task.provider]()
            facts, evidence, materials = provider.extract(task, policy, self.material_root)
            metrics = getattr(provider, "metrics", {})
            # Conditions and assertions resolve references against the actual extraction output.
            task = task.model_copy(update={"facts": facts, "evidence": evidence})
            label, checks = execute(policy, task, facts)
        except ReviewError as exc:
            error = str(exc)
        except FileNotFoundError:
            error = "required_file_not_found"
        except ValidationError:
            error = "input_or_policy_validation_error"
        except Exception:
            error = "unexpected_execution_error"
        return AuditResult(
            task_id=str(task_id),
            rule_set_id=str(ruleset),
            version=str(version),
            execution_status="error" if error else "completed",
            label=None if error else label,
            checks=checks,
            rule_artifact_sha256=artifact_hash,
            trace_id=uuid.uuid4().hex,
            execution_metrics=metrics,
            duration_ms=round((time.perf_counter() - start) * 1000, 3),
            error_code=error,
            materials=materials,
            evidence=evidence,
            facts=facts,
        ).model_dump(mode="json")
