# Contributing

Use Python 3.11/3.13 and python -m pip install -e ".[web,pdf,dev]". Run tests, ruff and mypy from docs/testing.md. Configure existing models for actual OCR; skips never become claimed inference success.

Describe a concrete problem, resulting behavior and actual validation. New operators need exact types, unknown/error semantics, resource limits and original positive/negative/insufficient cases. Update schemas/engine versions and increment immutable policy versions. Never commit runtime databases, caches, weights, private documents, credentials or machine paths. Inspect full Git history and run scripts/verify_public_tree.py before publication.

Contributions must be your own or license-compatible, with attribution. Expected labels belong only in evaluation/tests. Follow CODE_OF_CONDUCT.md. Maintainers review path/native parser/dependency/migration changes carefully.
