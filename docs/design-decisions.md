# Design decisions / 设计决策

Typed rules make changes inspectable and bounded. Models do not decide outcomes. Unsupported logic fails validation; extending the closed registry requires implementation, version/schema updates and tests. This trades natural-language convenience for auditability.

Three-valued logic distinguishes uncertainty from proven violations. Execution faults are separate. User assertions/manual annotations remain useful without claiming image recognition. Immutable candidates and regression gates bind activation to exact bytes; rollback restores a known artifact.

SQLite and one local worker simplify operations. Timed native subprocesses avoid PDFium thread hazards. Optional OCR preserves a useful small core. Cache keys prevent document/page/version collisions while adding a private retention responsibility. Plugins are reliability-isolated, not hostile-code sandboxed.

Native browser JavaScript avoids a second package ecosystem. All visible decisions use the actual API. Rendering generations prevent a late old image from misleading the user beside newer evidence text.

中文：规则决定结果、OCR 提供观察、反馈独立保存。首版不承诺多租户、云托管或任意文档语义理解。
