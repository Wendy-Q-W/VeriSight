"""Versioned input and output contracts. Unknown fields are rejected."""

from datetime import date
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Material(Contract):
    material_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    role: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    media_type: Literal["image/png", "image/jpeg", "application/pdf"]
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    original_name: str = Field(max_length=120)
    page_count: int = Field(ge=1, le=12)


class Evidence(Contract):
    evidence_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    material_id: str
    page_index: int = Field(ge=0, le=11)
    bbox_xyxy_normalized: list[float] = Field(min_length=4, max_length=4)
    raw_text: str = Field(max_length=5000)
    normalized_value: Any = None
    fact_key: str
    extraction_method: Literal["structured", "paddleocr", "pdf_text", "manual"]
    status: Literal["present", "missing_confirmed", "unreadable", "unknown"] = "present"
    coverage_confirmed: bool = False

    @model_validator(mode="after")
    def box(self):
        x1, y1, x2, y2 = self.bbox_xyxy_normalized
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError("invalid_bbox")
        return self


class Fact(Contract):
    key: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,100}$")
    value: Any = None
    value_type: Literal["string", "number", "date", "boolean"] = "string"
    status: Literal["present", "missing_confirmed", "unreadable", "unknown"] = "unknown"
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    unit: str | None = None

    @model_validator(mode="after")
    def typed(self):
        if self.status == "present":
            if self.value_type in ("string", "date") and not isinstance(self.value, str):
                raise ValueError("fact_type_mismatch")
            if self.value_type == "number" and (type(self.value) not in (float, int)):
                raise ValueError("fact_type_mismatch")
            if self.value_type == "boolean" and type(self.value) is not bool:
                raise ValueError("fact_type_mismatch")
            if self.value_type == "date":
                date.fromisoformat(self.value)
        if self.value_type == "number" and self.status == "present" and not math.isfinite(self.value):
            raise ValueError("nonfinite_fact")
        elif self.status != "present" and self.value is not None:
            raise ValueError("nonpresent_fact_must_have_null_value")
        return self


class MaterialInput(Contract):
    material_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    role: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    path: str


class AuditTask(Contract):
    schema_version: Literal["1.0"] = "1.0"
    task_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    rule_set_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    product: dict[str, Any]
    review_date: str
    facts: list[Fact] = Field(default_factory=list, max_length=500)
    evidence: list[Evidence] = Field(default_factory=list, max_length=2000)
    materials: list[MaterialInput] = Field(default_factory=list, max_length=12)
    provider: Literal["structured", "paddleocr", "disabled"] = "structured"

    @model_validator(mode="after")
    def valid(self):
        date.fromisoformat(self.review_date)
        from verisight.util import canonical

        if len(canonical(self.product)) > 100_000:
            raise ValueError("product_size_limit")
        for seq, key in (
            (self.facts, "key"),
            (self.evidence, "evidence_id"),
            (self.materials, "material_id"),
        ):
            ids = [getattr(v, key) for v in seq]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate_input_identity")
        if self.provider != "structured" and (self.facts or self.evidence):
            raise ValueError("image_provider_cannot_accept_prefilled_facts")
        return self


class CheckResult(Contract):
    description: str = ""
    rule_version: str = "1.0.0"
    check_id: str
    applicability: Literal["applicable", "not_applicable", "unknown"]
    truth_value: Literal["true", "false", "unknown"]
    evidence_ids: list[str]
    reason_code: str


class AuditResult(Contract):
    schema_version: Literal["1.0"] = "1.0"
    task_id: str
    execution_status: Literal["completed", "error"]
    label: Literal["pass", "reject", "ambiguous"] | None
    checks: list[CheckResult]
    rule_artifact_sha256: str | None
    rule_set_id: str
    version: str
    trace_id: str
    execution_metrics: dict[str, int] = Field(default_factory=dict)
    duration_ms: float
    error_code: str | None = None
    materials: list[Material] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)


class RuleArtifact(Contract):
    rule_set_id: str
    version: str
    source_sha256: str
    ir_sha256: str
    artifact_sha256: str
    engine_version: str
    dependency_manifest: dict[str, str]
    built_at: str
    ir: dict[str, Any]
