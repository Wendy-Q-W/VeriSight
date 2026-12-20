"""Validated business rules, canonical artifacts and bounded expressions."""

from datetime import datetime, timezone, date
from importlib.metadata import version as distribution_version
import re
from pathlib import Path
from typing import Literal
import regex
import yaml
from pydantic import AliasChoices, Field, model_validator
from verisight import __version__
from verisight.models import Contract
from verisight.util import ReviewError, digest, file_hash, no_links, read_json, safe_path, immutable_json


class Assertion(Contract):
    op: Literal[
        "all",
        "any",
        "not",
        "equals",
        "contains",
        "regex",
        "required",
        "date_before",
        "date_after",
        "date_valid",
        "numeric_compare",
        "ref",
        "exists",
        "eq",
        "ne",
        "eq_normalized",
        "date_gte",
        "number_gte",
        "number_lte",
    ]
    fact: str | None = None
    left: str | None = None
    right: str | None = None
    value: str | int | float | bool | None = None
    children: list["Assertion"] = Field(default_factory=list, max_length=32)
    check_id: str | None = None
    unit: str | None = None
    tolerance: float | None = None
    comparison: Literal["eq", "ne", "lt", "le", "gt", "ge"] | None = None
    inclusive: bool = False
    case_sensitive: bool = True

    @model_validator(mode="after")
    def operands(self):
        if self.op in ("all", "any", "not"):
            if not self.children or (self.op == "not" and len(self.children) != 1):
                raise ValueError("logical_arity")
            if any(
                v is not None
                for v in (
                    self.fact,
                    self.left,
                    self.right,
                    self.value,
                    self.check_id,
                    self.unit,
                    self.tolerance,
                    self.comparison,
                )
            ):
                raise ValueError("logical_operand_conflict")
        elif self.children:
            raise ValueError("children_on_atom")
        elif self.op == "ref":
            if not self.check_id or any(
                v is not None
                for v in (
                    self.fact,
                    self.left,
                    self.right,
                    self.value,
                    self.unit,
                    self.tolerance,
                    self.comparison,
                )
            ):
                raise ValueError("invalid_check_reference")
        elif self.check_id is not None:
            raise ValueError("reference_on_atom")
        elif self.op in ("exists", "required"):
            if not self.fact or any(v is not None for v in (self.left, self.right, self.value)):
                raise ValueError("required_needs_fact")
        elif self.op == "date_valid":
            if not self.left or any(v is not None for v in (self.fact, self.right, self.value)):
                raise ValueError("date_valid_needs_left")
        elif self.fact or not self.left or (self.right is None and self.value is None):
            raise ValueError("comparison_operands_required")
        if self.right is not None and self.value is not None:
            raise ValueError("ambiguous_operand")
        numeric = self.op in ("numeric_compare", "number_gte", "number_lte")
        if numeric:
            if not self.unit or self.tolerance is None or self.tolerance < 0:
                raise ValueError("explicit_numeric_unit_tolerance_required")
            if self.op == "numeric_compare" and self.comparison is None:
                raise ValueError("numeric_comparison_required")
            if self.value is not None and type(self.value) not in (int, float):
                raise ValueError("numeric_literal_type")
        elif self.unit is not None or self.tolerance is not None or self.comparison is not None:
            raise ValueError("numeric_options_on_other_operator")
        if (
            self.op in ("eq_normalized", "contains", "regex", "date_before", "date_after", "date_gte")
            and self.value is not None
            and not isinstance(self.value, str)
        ):
            raise ValueError("string_literal_required")
        if self.op in ("date_before", "date_after", "date_gte") and self.value is not None:
            date.fromisoformat(str(self.value))
        if self.op == "regex":
            if self.right or not isinstance(self.value, str) or len(self.value) > 256:
                raise ValueError("regex_literal_required")
            try:
                regex.compile(self.value)
            except regex.error:
                raise ValueError("invalid_pattern") from None
        for field in (self.fact, self.left, self.right):
            if field and not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*", field):
                raise ValueError("invalid_field_reference")
        return self

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


class Condition(Contract):
    field: str
    op: Literal["eq", "ne"]
    value: str | int | float | bool


class Check(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9-]{0,79}$")
    version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$")
    description: str = Field(min_length=1, max_length=500)
    applies_when: Condition | Assertion | None = Field(
        default=None, validation_alias=AliasChoices("applicability", "applies_when")
    )
    unless: Condition | Assertion | None = None
    assertion: Assertion = Field(validation_alias=AliasChoices("requirements", "assertion"))
    depends_on: list[str] = Field(default_factory=list, max_length=100)
    evidence_roles: list[str] = Field(default_factory=list, max_length=12)
    on_unknown: Literal["ambiguous"] = "ambiguous"
    priority: int = Field(default=0, ge=0, le=1000)


class FieldSpec(Contract):
    value_type: Literal["string", "date", "number", "boolean"]
    unit: str | None = None

    @model_validator(mode="after")
    def typed_unit(self):
        if (self.value_type == "number") != (self.unit is not None):
            raise ValueError("number_requires_unit_only")
        return self


class Extraction(Contract):
    key: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,100}$")
    role: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    prefix: str = Field(min_length=1, max_length=80)
    value_type: Literal["string", "date", "number"] = "string"
    unit: str | None = None

    @model_validator(mode="after")
    def numeric_unit(self):
        if (self.value_type == "number") != (self.unit is not None):
            raise ValueError("extraction_number_unit")
        return self


class Policy(Contract):
    schema_version: Literal["1.0", "1.1"]
    rule_set_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    description: str = Field(default="", max_length=1000)
    fields: dict[str, FieldSpec] = Field(default_factory=dict, max_length=500)
    extractors: list[Extraction] = Field(default_factory=list, max_length=100)
    checks: list[Check] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_graph_and_types(self):
        if len({c.id for c in self.checks}) != len(self.checks):
            raise ValueError("duplicate_check_id")
        if len({e.key for e in self.extractors}) != len(self.extractors):
            raise ValueError("duplicate_extraction_key")
        if self.schema_version == "1.1" and not self.fields:
            raise ValueError("field_declarations_required")
        ids = {c.id for c in self.checks}
        if any(not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*", n) for n in self.fields):
            raise ValueError("invalid_field_declaration")
        total_nodes = 0
        graph = {}
        for check in self.checks:
            refs = set(check.depends_on)
            expressions = [
                check.assertion,
                *[x for x in (check.applies_when, check.unless) if isinstance(x, Assertion)],
            ]
            for expr in expressions:
                nodes = list(expr.walk())
                total_nodes += len(nodes)
                if total_nodes > 512:
                    raise ValueError("policy_expression_limit")
                if len(nodes) > 128:
                    raise ValueError("expression_size_limit")
                for node in nodes:
                    if node.op == "ref":
                        assert node.check_id is not None
                        refs.add(node.check_id)
                    names = [n for n in (node.fact, node.left, node.right) if n]
                    if self.schema_version == "1.1":
                        for name in names:
                            if name != "review_date" and name not in self.fields:
                                raise ValueError("undeclared_field")
                        spec = self.fields.get(node.left or node.fact or "")
                        other = self.fields.get(node.right or "")
                        left_type = (
                            "date" if node.left == "review_date" else spec.value_type if spec else None
                        )
                        right_type = (
                            "date" if node.right == "review_date" else other.value_type if other else None
                        )
                        if node.op in ("date_before", "date_after", "date_gte"):
                            if left_type != "date" or (node.right and right_type != "date"):
                                raise ValueError("date_field_required")
                        if node.op in ("equals", "eq", "ne") and spec and node.value is not None:
                            expected_type = {"string": str, "date": str, "boolean": bool}.get(spec.value_type)
                            if expected_type and type(node.value) is not expected_type:
                                raise ValueError("literal_type_mismatch")
                        if (
                            node.op in ("regex", "contains", "eq_normalized", "date_valid")
                            and spec
                            and spec.value_type != "string"
                        ):
                            raise ValueError("operator_field_type")
                        if node.op in ("numeric_compare", "number_gte", "number_lte"):
                            if not spec or spec.value_type != "number" or spec.unit != node.unit:
                                raise ValueError("numeric_field_unit")
                            if other and (other.value_type != "number" or other.unit != node.unit):
                                raise ValueError("numeric_field_unit")
                        elif spec and spec.value_type == "number" and node.op not in ("required", "exists"):
                            raise ValueError("numeric_operator_required")
                        if (
                            node.op in ("equals", "eq", "ne", "eq_normalized")
                            and spec
                            and other
                            and spec.value_type != other.value_type
                        ):
                            raise ValueError("field_type_mismatch")
            for cond in (check.applies_when, check.unless):
                if (
                    isinstance(cond, Condition)
                    and self.schema_version == "1.1"
                    and cond.field not in self.fields
                ):
                    raise ValueError("undeclared_condition_field")
            if not refs.issubset(ids):
                raise ValueError("unknown_check_dependency")
            graph[check.id] = refs
        remaining = dict(graph)
        completed: set[str] = set()
        while remaining:
            ready = {key for key, refs in remaining.items() if refs.issubset(completed)}
            if not ready:
                raise ValueError("cyclic_check_dependencies")
            completed.update(ready)
            remaining = {k: v for k, v in remaining.items() if k not in ready}
        for extraction in self.extractors:
            if self.schema_version == "1.1":
                field = self.fields.get(extraction.key)
                if not field or field.value_type != extraction.value_type or field.unit != extraction.unit:
                    raise ValueError("extractor_field_type_mismatch")
        return self


def ordered_checks(policy):
    pending = {c.id: c for c in policy.checks}
    completed: set[str] = set()
    while pending:
        ready = []
        for c in pending.values():
            refs = set(c.depends_on)
            for expr in (c.assertion, c.applies_when, c.unless):
                if isinstance(expr, Assertion):
                    refs.update(n.check_id for n in expr.walk() if n.op == "ref")
            if refs.issubset(completed):
                ready.append(c)
        if not ready:
            raise ReviewError("cyclic_check_dependencies")
        c = sorted(ready, key=lambda x: (-x.priority, x.id))[0]
        yield c
        completed.add(c.id)
        del pending[c.id]


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ReviewError("duplicate_or_nonstring_yaml_key")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def parse(source: str | bytes) -> Policy:
    if len(source) > 128_000:
        raise ReviewError("policy_too_large")
    # Aliases and complex nesting can consume unbounded memory before validation.
    depth = 0
    for event in yaml.parse(source, Loader=UniqueLoader):
        if isinstance(event, yaml.events.AliasEvent):
            raise ReviewError("yaml_alias_forbidden")
        if isinstance(event, (yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
            depth += 1
        if isinstance(event, (yaml.events.MappingEndEvent, yaml.events.SequenceEndEvent)):
            depth -= 1
        if depth > 12:
            raise ReviewError("yaml_depth_limit")
    return Policy.model_validate(yaml.load(source, Loader=UniqueLoader))


def build(source: str | bytes, root: Path) -> dict:
    policy = parse(source)
    ir = policy.model_dump(mode="json")
    source_hash = file_hash(source.encode() if isinstance(source, str) else source)
    dest = safe_path(root, f"{policy.rule_set_id}/{policy.version}.json")
    body = {
        "rule_set_id": policy.rule_set_id,
        "version": policy.version,
        "source_sha256": source_hash,
        "ir_sha256": digest(ir),
        "engine_version": __version__,
        "dependency_manifest": {
            "dsl": policy.schema_version,
            "ir_schema": "2.0",
            "operators": "2.0",
            **{name: distribution_version(name) for name in ("pydantic", "PyYAML", "regex")},
        },
        "ir": ir,
    }
    if dest.exists():
        existing = load(root, policy.rule_set_id, policy.version)
        if any(existing[k] != v for k, v in body.items()):
            raise ReviewError("immutable_version_conflict")
        return existing
    body["built_at"] = datetime.now(timezone.utc).isoformat()
    body["artifact_sha256"] = digest(body)
    immutable_json(dest, body)
    return body


def load(root: Path, ruleset: str, version: str) -> dict:
    body = read_json(safe_path(root, f"{ruleset}/{version}.json"))
    if set(body) != {
        "rule_set_id",
        "version",
        "source_sha256",
        "ir_sha256",
        "engine_version",
        "dependency_manifest",
        "ir",
        "built_at",
        "artifact_sha256",
    }:
        raise ReviewError("invalid_artifact_manifest")
    if (body["rule_set_id"], body["version"]) != (ruleset, version):
        raise ReviewError("artifact_version_mismatch")
    if body["engine_version"] != __version__:
        raise ReviewError("engine_version_mismatch")
    if digest({k: v for k, v in body.items() if k != "artifact_sha256"}) != body["artifact_sha256"]:
        raise ReviewError("artifact_hash_mismatch")
    if digest(body["ir"]) != body["ir_sha256"]:
        raise ReviewError("ir_hash_mismatch")
    policy = Policy.model_validate(body["ir"])
    if (policy.rule_set_id, policy.version) != (ruleset, version):
        raise ReviewError("ir_version_mismatch")
    return body


def versions(root: Path, ruleset: str) -> list[dict]:
    directory = safe_path(root, ruleset)
    no_links(directory)
    return [load(root, ruleset, p.stem) for p in sorted(directory.glob("*.json"))]
