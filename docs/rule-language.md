# Rule language / 规则语言

Use schema 1.1 with fields, extractors, checks, rule_set_id and major.minor.patch version. See [JSON schema](../src/verisight/schemas/Policy.1.1.json) and [original policy](../examples/product-label-review/rules/rules.yaml). Schema 1.0 remains available for untyped policies.

```yaml
schema_version: "1.1"
rule_set_id: custom-label
version: "1.0.0"
fields:
  label.model: {value_type: string}
checks:
  - id: LABEL-CUSTOM
    version: "1.0.0"
    description: Model matches a configured pattern
    applicability: null
    requirements: {op: regex, left: label.model, value: 'VENTA-[0-9]{3}'}
    evidence_roles: []
    priority: 10
```

applicability/requirements are input aliases for canonical IR applies_when/assertion. unless is an exception. depends_on adds ordering; ref reuses a dependency's truth/evidence. Higher priority runs first among ready checks. Unknown operators, undeclared fields, duplicate IDs, cycles, illegal references, bad versions and type/unit mismatches fail validation. Extra keys are rejected.

| Operator | Contract |
|---|---|
| all / any / not | children; not has one child; Kleene three-valued logic |
| required | fact; present=true, confirmed missing=false, otherwise unknown |
| equals | left and right field or literal value; strict scalar equality |
| contains | String operands; case_sensitive defaults true |
| regex | String left and literal value <=256 chars; fullmatch, 25 ms, <=100000 input chars |
| date_before / date_after | Date fields or ISO literal; inclusive defaults false |
| numeric_compare | Number fields; comparison eq/ne/lt/le/gt/ge; explicit unit/tolerance |
| date_valid | String left; YYYY-MM-DD and calendar validity |
| eq_normalized | NFKC/casefold/whitespace; preserves punctuation and O/0 |
| ref | check_id, adds dependency automatically |

Compact aliases exists/eq/ne/date_gte/number_gte/number_lte are also supported. Numeric operations use Decimal conversion with no implicit unit conversion or booleans. Equality uses absolute tolerance; gt/lt require a difference beyond it; ge/le allow it. Invalid declared dates are input errors; use a string plus date_valid to represent malformed text as a business violation.

Limits: 100 checks, 128 nodes/expression, 512 nodes/policy; YAML <=128000 bytes and depth <=12. Aliases, duplicate/non-string keys and executable tags fail. The registry is closed: no eval, arbitrary code, runtime registration or model interpretation. To extend it, add the typed operator validator and executor explicitly, update schema/engine/operator versions and behavioral/security tests.

False applicability or true exception gives not_applicable with true truth. Unknown scope gives unknown. Missing required source roles downgrade a determinate check to unknown. Reject dominates ambiguous; all true (including all not applicable) yields pass. Tool faults give execution_status=error and label=null.

中文：字段类型、单位、容差和未知语义必须明确。规则不能执行代码；修改规则并构建新版本会改变实际审核行为，不按示例编号匹配结果。
