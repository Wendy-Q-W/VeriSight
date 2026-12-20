# Troubleshooting / 排错

| Error / symptom | Action |
|---|---|
| ocr_local_models_required | Configure both existing model folders |
| native_decode_or_ocr_error | Check optional runtime, valid sources and models |
| immutable_version_conflict | Increment version; do not replace artifacts |
| input_or_policy_validation_error | Validate exact types, dates, units and references |
| passing_regression_required | Run passing proof for this exact candidate |
| ambiguous | Inspect unknown scope/facts, unreadable/conflicting sources and roles |
| execution_status=error | Repair input/tool/artifact fault; do not relabel unknown |
| local_mutation_header_required | Send X-VeriSight: local to loopback |
| material_hash_mismatch | Restore original bytes or upload a new source |
| interrupted | Explicitly retry or delete interrupted work |
| Windows hard-link permission error | Use a writable NTFS location with local hard links permitted |

VERISIGHT_DEBUG_ERRORS=1 prints native exception detail to stderr for local diagnosis and may reveal paths. Keep disabled normally and do not publish raw logs. Default access logging is off; errors are codes. Manage text-cache retention separately.

中文：先区分证据不足与工具故障。开发调试日志可能包含路径，不应直接复制到公开报告。
