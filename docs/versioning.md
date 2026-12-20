# Versioning / 版本管理

Policy versions are immutable. Source, canonical IR, dependency/engine manifest and artifact digest are recorded. Changed content at the same ID/version fails. Candidates are visible before activation; the active pointer never replaces their files.

Feedback classifications are accepted, rejected and needs_clarification with an optional bounded note. They do not edit rules or create truth labels. Authors explicitly modify the DSL, increment version, import/build and choose a regression suite.

A suite contains 1–200 {task,expected} cases. Candidate and optional baseline actually run against the same task. Reports include labels/status, fixed (baseline wrong, candidate correct), introduced_errors (baseline correct, candidate wrong), unchanged labels, suite hash and artifact hashes. Truth never enters the executor.

Activation needs a stored passing regression for the exact artifact and zero execution errors. Threshold is 0–1, default 1.0; a lower user threshold is an explicit policy choice. Rollback revalidates and activates the previous passing artifact; tests verify exact hash restoration.

For CLI, build into .local/workspace/artifacts and prepare a structured no-material suite before:

```bash
verisight version regress --data .local/workspace --ruleset label-document-review --version 1.1.0 --baseline-version 1.0.0 --suite .local/suite.json
verisight version activate --data .local/workspace --ruleset label-document-review --version 1.1.0
verisight version rollback --data .local/workspace --ruleset label-document-review
```

Those versions require authored candidates; the initial example provides only 1.0.0. Integration/browser tests create candidates. SQLite schema 1 supports restart recovery. Future unsupported schemas fail explicitly; back up the stopped directory before migrations.

中文：反馈独立保存，候选必须实际回归；失败候选被拦截。回滚恢复精确版本，不覆盖历史文件。
