# Evaluation / 评估

Decision Quality and Evidence Quality are independent subprocess plugins with serialized input copies, 2 MB input/output limits and default 10-second timeout. Failures return plugin errors without changing audit results. Custom commands are trusted local Python extensions only, never HTTP/DSL options; this is not a hostile-code sandbox.

Decision metrics: count, error_rate, determinate coverage (completed pass/reject divided by all results), label_distribution, accuracy, correct_determinate_coverage and per-class precision/recall. Accuracy/correct coverage are null without explicit truth. Correct determinate coverage counts completed correct pass/reject divided by all results. Errors are incorrect; ambiguous can be correct for accuracy but is not determinate. Truth IDs must match unique result IDs exactly. Undefined precision/recall is null.

Evidence metrics check references, source existence, page ranges and boxes. Original annotation truth keyed by evidence_id optionally yields IoU. Without boxes IoU is empty. semantic_support always remains unverified; geometry never establishes semantic or legal correctness.

```python
from verisight.evaluation import run_plugin
quality = run_plugin('quality', {'results': results, 'truth': truth_by_task_id})
evidence = run_plugin('evidence', {'result': results[0], 'boxes': boxes_by_evidence_id})
```

The original example has 18 cases, six checks × satisfied/violated/insufficient. Manual traces and actual OCR tests are separate. Evaluate new domains with your own independently annotated set; this example does not establish production accuracy.

中文：无真值不输出假准确率；覆盖与正确确定性覆盖不同。插件故障不会覆盖审核结果，证据结构有效不代表语义有效。
