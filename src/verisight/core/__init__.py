"""Pure deterministic three-valued checks. No files, OCR, web, or network."""

from datetime import date
from decimal import Decimal
import re
import regex
import unicodedata

from verisight.compiler import Assertion, Policy, ordered_checks
from verisight.models import AuditTask, CheckResult, Fact
from verisight.util import ReviewError


def normalize(value: str) -> str:
    """NFKC + casefold + trim/collapse whitespace; preserve punctuation and O/0."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def lookup(key: str, task: AuditTask, facts: dict[str, Fact], fields=None):
    if key == "review_date":
        return task.review_date, "present", [], None
    if key.startswith("product."):
        value = task.product
        for part in key.split(".")[1:]:
            if not isinstance(value, dict) or part not in value:
                return None, "unknown", [], None
            value = value[part]
        return (
            value,
            "present" if value is not None else "unknown",
            [],
            (fields[key].unit if fields and key in fields else None),
        )
    fact = facts.get(key)
    return (fact.value, fact.status, fact.evidence_ids, fact.unit) if fact else (None, "unknown", [], None)


def condition(cond, task, facts, fields=None, prior=None):
    if cond is None:
        return "true", []
    if isinstance(cond, Assertion):
        return assertion(cond, task, facts, fields, prior)
    value, state, ids, _ = lookup(cond.field, task, facts, fields)
    if state != "present":
        return "unknown", ids
    equal = type(value) is type(cond.value) and value == cond.value
    return ("true" if equal == (cond.op == "eq") else "false"), ids


def assertion(spec, task, facts, fields=None, prior=None):
    if spec.op in ("all", "any", "not"):
        parts = [assertion(c, task, facts, fields, prior) for c in spec.children]
        values = [v for v, _ in parts]
        ids = sorted({eid for _, refs in parts for eid in refs})
        if spec.op == "not":
            return {"true": "false", "false": "true", "unknown": "unknown"}[values[0]], ids
        if spec.op == "all":
            return ("false" if "false" in values else "unknown" if "unknown" in values else "true"), ids
        return ("true" if "true" in values else "unknown" if "unknown" in values else "false"), ids
    if spec.op == "ref":
        if not prior or spec.check_id not in prior:
            raise ReviewError("check_dependency_unavailable")
        result = prior[spec.check_id]
        return result.truth_value, result.evidence_ids
    left, state, ids, unit = lookup(spec.fact or spec.left or "", task, facts, fields)
    if spec.op in ("exists", "required"):
        return ("true" if state == "present" else "false" if state == "missing_confirmed" else "unknown"), ids
    if state not in ("present", "missing_confirmed"):
        return "unknown", ids
    if state == "missing_confirmed":
        return "false", ids
    if spec.op == "date_valid":
        if not isinstance(left, str):
            raise ReviewError("operator_type_mismatch")
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", left):
                return "false", ids
            date.fromisoformat(left)
            return "true", ids
        except ValueError:
            return "false", ids
    right, rs, rids, runit = (
        lookup(spec.right, task, facts, fields) if spec.right else (spec.value, "present", [], spec.unit)
    )
    ids = sorted(set(ids + rids))
    if rs != "present":
        return ("unknown" if rs != "missing_confirmed" else "false"), ids
    if spec.op in ("eq", "equals", "ne"):
        matched = type(left) is type(right) and left == right
        ok = not matched if spec.op == "ne" else matched
    elif spec.op in ("eq_normalized", "contains", "regex"):
        if not isinstance(left, str) or not isinstance(right, str):
            raise ReviewError("operator_type_mismatch")
        if spec.op == "eq_normalized":
            ok = normalize(left) == normalize(right)
        elif spec.op == "contains":
            ok = right in left if spec.case_sensitive else right.casefold() in left.casefold()
        else:
            if len(left) > 100_000:
                raise ReviewError("regex_input_limit")
            try:
                ok = (
                    regex.fullmatch(
                        right,
                        left,
                        flags=regex.VERSION1 | (0 if spec.case_sensitive else regex.IGNORECASE),
                        timeout=0.025,
                    )
                    is not None
                )
            except TimeoutError:
                raise ReviewError("regex_timeout") from None
    elif spec.op in ("date_before", "date_after", "date_gte"):
        if not isinstance(left, str) or not isinstance(right, str):
            raise ReviewError("operator_type_mismatch")
        try:
            a, b = date.fromisoformat(left), date.fromisoformat(right)
        except ValueError:
            raise ReviewError("invalid_date_operand") from None
        ok = (
            a >= b
            if spec.op == "date_gte"
            else (a <= b if spec.inclusive else a < b)
            if spec.op == "date_before"
            else (a >= b if spec.inclusive else a > b)
        )
    else:
        if type(left) not in (int, float) or type(right) not in (int, float):
            raise ReviewError("operator_type_mismatch")
        if unit != spec.unit or runit != spec.unit:
            raise ReviewError("unit_mismatch")
        number_a, number_b, tol = Decimal(str(left)), Decimal(str(right)), Decimal(str(spec.tolerance))
        comp = {"number_gte": "ge", "number_lte": "le"}.get(spec.op, spec.comparison)
        ok = {
            "ge": number_a + tol >= number_b,
            "gt": number_a > number_b + tol,
            "le": number_a - tol <= number_b,
            "lt": number_a < number_b - tol,
            "eq": abs(number_a - number_b) <= tol,
            "ne": abs(number_a - number_b) > tol,
        }[comp]
    return ("true" if ok else "false"), ids


def execute(policy: Policy, task: AuditTask, facts: list[Fact]):
    mapping = {f.key: f for f in facts}
    results = []
    prior: dict[str, CheckResult] = {}
    for check in ordered_checks(policy):
        applies, aids = condition(check.applies_when, task, mapping, policy.fields, prior)
        excepted, eids = (
            condition(check.unless, task, mapping, policy.fields, prior) if check.unless else ("false", [])
        )
        ids = sorted(set(aids + eids))
        if applies == "false" or excepted == "true":
            applicability, truth, reason = "not_applicable", "true", "not_applicable"
        elif applies == "unknown" or excepted == "unknown":
            applicability, truth, reason = "unknown", "unknown", "scope_unknown"
        else:
            applicability = "applicable"
            truth, assertion_ids = assertion(check.assertion, task, mapping, policy.fields, prior)
            ids = sorted(set(ids + assertion_ids))
            reason = {"true": "satisfied", "false": "not_satisfied", "unknown": "fact_unknown"}[truth]
            if check.evidence_roles and truth != "unknown":
                sources = {e.material_id for e in task.evidence if e.evidence_id in ids}
                roles = {m.role for m in task.materials if m.material_id in sources}
                if not set(check.evidence_roles).issubset(roles):
                    truth, reason = "unknown", "evidence_role_missing"
        results.append(
            CheckResult.model_validate(
                dict(
                    check_id=check.id,
                    applicability=applicability,
                    truth_value=truth,
                    evidence_ids=ids,
                    reason_code=reason,
                    description=check.description,
                    rule_version=check.version,
                )
            )
        )
        prior[check.id] = results[-1]
    truths = [r.truth_value for r in results]
    label = "reject" if "false" in truths else "ambiguous" if "unknown" in truths else "pass"
    return label, results
