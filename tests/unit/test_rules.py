import json
import pytest
from pydantic import ValidationError
from verisight.compiler import Policy, build, load, parse, ordered_checks
from verisight.core import execute, normalize
from verisight.models import AuditTask, Fact
from verisight.util import ReviewError


def run(policy, task, expression, facts=None):
    policy["checks"] = [
        {"id": "CUSTOM-1", "description": "An explicit custom rule", "requirements": expression}
    ]
    return execute(
        Policy.model_validate(policy),
        AuditTask.model_validate(task),
        [Fact.model_validate(f) for f in (facts if facts is not None else task["facts"])],
    )


@pytest.mark.parametrize(
    "expression,truth",
    [
        ({"op": "equals", "left": "label.model", "value": "VENTA-256"}, "true"),
        ({"op": "contains", "left": "label.warning", "value": "keep DRY", "case_sensitive": False}, "true"),
        ({"op": "regex", "left": "label.model", "value": "VENTA-[0-9]{3}"}, "true"),
        ({"op": "required", "fact": "label.model"}, "true"),
        ({"op": "date_before", "left": "review_date", "right": "document.valid_until"}, "true"),
        ({"op": "date_after", "left": "document.valid_until", "right": "review_date"}, "true"),
        (
            {
                "op": "numeric_compare",
                "left": "label.voltage",
                "right": "manual.voltage",
                "unit": "V",
                "tolerance": 0.0,
                "comparison": "eq",
            },
            "true",
        ),
        ({"op": "not", "children": [{"op": "equals", "left": "label.model", "value": "VENTA-864"}]}, "true"),
        (
            {
                "op": "any",
                "children": [
                    {"op": "equals", "left": "label.model", "value": "VENTA-864"},
                    {"op": "required", "fact": "label.model"},
                ],
            },
            "true",
        ),
        (
            {
                "op": "all",
                "children": [
                    {"op": "equals", "left": "label.model", "value": "VENTA-864"},
                    {"op": "required", "fact": "label.model"},
                ],
            },
            "false",
        ),
    ],
)
def test_custom_operators(policy, task, expression, truth):
    label, checks = run(policy, task, expression)
    assert checks[0].truth_value == truth
    assert label == ("pass" if truth == "true" else "reject")


@pytest.mark.parametrize(
    "op,states,expected",
    [
        ("all", ["false", "unknown"], "false"),
        ("all", ["true", "unknown"], "unknown"),
        ("any", ["true", "unknown"], "true"),
        ("any", ["false", "unknown"], "unknown"),
        ("not", ["unknown"], "unknown"),
        ("not", ["false"], "true"),
        ("all", ["true", "true"], "true"),
    ],
)
def test_three_values(policy, task, op, states, expected):
    facts = []
    children = []
    for i, state in enumerate(states):
        key = "field" + str(i)
        policy["fields"][key] = {"value_type": "string"}
        facts.append(
            {
                "key": key,
                "status": {"true": "present", "false": "missing_confirmed", "unknown": "unknown"}[state],
                "value": "yes" if state == "true" else None,
            }
        )
        children.append({"op": "required", "fact": key})
    _, checks = run(policy, task, {"op": op, "children": children}, facts)
    assert checks[0].truth_value == expected


@pytest.mark.parametrize(
    "bad",
    [
        "unknown-op",
        "bad-version",
        "missing-field",
        "cycle",
        "missing-check",
        "wrong-unit",
        "wrong-type",
        "duplicate",
        "literal-type",
        "date-type",
        "invalid-pattern",
        "empty-all",
    ],
)
def test_static_rejection(policy, bad):
    c = policy["checks"][0]
    if bad == "unknown-op":
        c["assertion"] = {"op": "execute", "left": "label.model", "value": "x"}
    if bad == "bad-version":
        policy["version"] = "latest"
    if bad == "missing-field":
        c["assertion"]["fact"] = "unregistered"
    if bad == "cycle":
        c["depends_on"] = [c["id"]]
    if bad == "missing-check":
        c["assertion"] = {"op": "ref", "check_id": "GONE"}
    if bad == "wrong-unit":
        policy["checks"][-1]["assertion"]["unit"] = "W"
    if bad == "wrong-type":
        policy["fields"]["label.model"]["value_type"] = "boolean"
    if bad == "duplicate":
        policy["checks"].append(c.copy())
    if bad == "literal-type":
        c["assertion"] = {"op": "equals", "left": "label.model", "value": True}
    if bad == "date-type":
        c["assertion"] = {"op": "date_before", "left": "label.model", "right": "review_date"}
    if bad == "invalid-pattern":
        c["assertion"] = {"op": "regex", "left": "label.model", "value": "["}
    if bad == "empty-all":
        c["assertion"] = {"op": "all", "children": []}
    with pytest.raises((ValidationError, ValueError)):
        Policy.model_validate(policy)


@pytest.mark.parametrize(
    "source", [b"a: 1\na: 2", b"a: &anchor 1\nb: *anchor", b"!!python/object/apply:os.system []"]
)
def test_yaml_safety(source):
    with pytest.raises(Exception):
        parse(source)


def test_artifacts_are_immutable_observable_and_verified(tmp_path, policy, task):
    root = tmp_path / "ir"
    one = build(json.dumps(policy), root)
    assert build(json.dumps(policy), root) == one
    assert one["dependency_manifest"]["ir_schema"] == "2.0"
    policy["checks"][0]["description"] = "Changed description"
    with pytest.raises(ReviewError, match="immutable"):
        build(json.dumps(policy), root)
    policy["version"] = "1.1.0"
    two = build(json.dumps(policy), root)
    assert one["artifact_sha256"] != two["artifact_sha256"]
    dest = root / policy["rule_set_id"] / "1.0.0.json"
    content = json.loads(dest.read_text())
    content["ir"]["checks"][0]["description"] = "altered"
    dest.write_text(json.dumps(content))
    with pytest.raises(ReviewError):
        load(root, policy["rule_set_id"], "1.0.0")
    with pytest.raises(FileNotFoundError):
        load(root, policy["rule_set_id"], "2.0.0")


def test_dependencies_priorities_applicability_exceptions(policy, task):
    policy["checks"] = [
        {
            "id": "SECOND",
            "priority": 999,
            "description": "Depends on first",
            "requirements": {"op": "ref", "check_id": "FIRST"},
        },
        {
            "id": "FIRST",
            "priority": 0,
            "description": "Required",
            "requirements": {"op": "required", "fact": "label.model"},
        },
    ]
    p = Policy.model_validate(policy)
    assert [c.id for c in ordered_checks(p)] == ["FIRST", "SECOND"]
    assert (
        execute(p, AuditTask.model_validate(task), [Fact.model_validate(f) for f in task["facts"]])[0]
        == "pass"
    )
    policy["checks"][0]["unless"] = {"op": "equals", "left": "product.demo_only", "value": True}
    task["product"]["demo_only"] = True
    checks = execute(Policy.model_validate(policy), AuditTask.model_validate(task), [])[1]
    assert checks[1].applicability == "not_applicable"
    task["product"]["category"] = "other"


def test_normalization_preserves_meaningful_characters():
    assert normalize("  Ｖｅｎｔａ  256 ") == normalize("venta 256")
    assert normalize("VENTA-256") != normalize("VENTA256")
    assert normalize("CODE-O") != normalize("CODE-0")


@pytest.mark.parametrize(
    "comparison,left,right,tolerance,truth",
    [
        ("eq", 12, 12.1, 0.1, "true"),
        ("eq", 12, 12.2, 0.1, "false"),
        ("ne", 12, 12.2, 0.1, "true"),
        ("lt", 12, 13, 0, "true"),
        ("le", 12, 12, 0, "true"),
        ("gt", 13, 12, 0, "true"),
        ("ge", 12, 12.1, 0.1, "true"),
    ],
)
def test_numeric_tolerance(policy, task, comparison, left, right, tolerance, truth):
    facts = [
        {"key": "label.voltage", "value": left, "value_type": "number", "status": "present", "unit": "V"}
    ]
    _, checks = run(
        policy,
        task,
        {
            "op": "numeric_compare",
            "left": "label.voltage",
            "value": right,
            "unit": "V",
            "tolerance": float(tolerance),
            "comparison": comparison,
        },
        facts,
    )
    assert checks[0].truth_value == truth
