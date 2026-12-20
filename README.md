# VeriSight

**Evidence-Driven Review, Built for Trust.**

**Author & maintainer: Wendy-Q-W** · Apache-2.0 · Python 3.11–3.13 · [Upload to GitHub](GITHUB_UPLOAD_READY.md)

VeriSight is a local-first platform that turns explicit business rules and supporting documents into auditable product review decisions. Define rules, run them through CLI or HTTP, and inspect source evidence in a lightweight web workspace.

[中文说明](README.zh-CN.md) · [Getting started](docs/getting-started.md) · [Local acceptance](DELIVERY_REPORT.md)

![Original example: PDF page and evidence coordinates](docs/images/evidence.png)

30-second preview: import a policy, upload the three original materials, run the review, inspect source evidence, and compare a candidate before activation. Screenshots show actual local execution. Follow the [original demo script](docs/demo-script.md) to reproduce it.

## Features

- Typed YAML/JSON DSL: logic, required fields, exact/normalized text, bounded regex, dates, numeric units and tolerance.
- Immutable artifacts, source/IR SHA256, three-valued checks, explicit execution errors, trace IDs and rule versions.
- Optional offline PaddleOCR, PNG/JPEG and multi-page PDF, source hashes, normalized boxes, conflicting observations and per-page cache.
- CLI, loopback FastAPI/OpenAPI, five connected workspace views, JSON/HTML exports and human feedback.
- Candidate/baseline regression, gated activation, exact rollback and independent quality/evidence plugins.

No hosted model or account is required. A core installation runs structured examples without OCR/model weights. Rules express your business policy; the example makes no legal certification claim.

```mermaid
flowchart LR
  A[Explicit policy] --> B[Validated immutable IR]
  C[Product facts and materials] --> D[Local evidence providers]
  B --> E[Three-valued executor]
  D --> E
  E --> F[Decision and evidence trace]
  F --> G[CLI / API / Web]
  F --> H[Independent evaluation]
```

## Quick start

Use Python 3.11 or 3.13. From this local repository:

```bash
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell, or `source .venv/bin/activate` on Ubuntu. Then:

```bash
python -m pip install ".[web,pdf]"
verisight --help
verisight rules validate examples/product-label-review/rules/rules.yaml
verisight rules build examples/product-label-review/rules/rules.yaml --out .local/artifacts
verisight audit run --task examples/product-label-review/task.json --artifacts .local/artifacts --out .local/result.json
verisight audit explain --result .local/result.json --format html --out .local/report.html
verisight evaluate --result .local/result.json --truth examples/product-label-review/expected/structured-truth.json --out .local/quality.json
verisight serve --data .local/workspace --port 8765
```

Open [the workspace](http://127.0.0.1:8765) and [OpenAPI](http://127.0.0.1:8765/docs). Ctrl+C stops the server. These business commands are covered by installed-package smoke tests. The workspace starts empty; CLI artifacts/results are separate.

Example input: fictional model `VENTA-256`, label/manual voltage `12 V`, review date `2027-04-15`. Selected output:

```json
{"execution_status":"completed","label":"pass","rule_set_id":"label-document-review","version":"1.0.0"}
```

`task.json` contains user assertions. `task-evidence.json` uses explicit manual annotations. Only `task-ocr.json` calls actual OCR after [local model setup](docs/deployment.md). Structured/manual mode never claims image recognition.

## Installation modes

| Mode | Local command |
|---|---|
| Core rules/CLI/evaluation | `python -m pip install .` |
| Web and PDF/images | `python -m pip install ".[web,pdf]"` |
| Additional local CPU OCR | `python -m pip install ".[web,ocr]"` |
| Development | `python -m pip install -e ".[web,pdf,dev]"` |

Local wheel/sdist files are in `dist/`; see [deployment](docs/deployment.md). This repository does not claim a package-index release.

## Validation and limits

Local acceptance covers Windows 11/Ubuntu 24.04, Python 3.11/3.13, wheel/sdist, API/CLI/security and Edge browser E2E. Windows CPU OCR is tested separately. Ubuntu OCR and hosted CI are **not run**. Exact versions, counts, hashes and timings appear in [DELIVERY_REPORT.md](DELIVERY_REPORT.md) and [testing](docs/testing.md); no untriggered CI badge is shown.

This is an unauthenticated, trusted local workstation application. OCR uses configured line prefixes, not arbitrary layout/table/handwriting understanding. Evidence quality validates structure and optional box overlap; semantic support remains unverified.

## Documentation and contribution

[Architecture](docs/architecture.md) · [DSL](docs/rule-language.md) · [Evidence](docs/evidence-model.md) · [API](docs/api-reference.md) · [CLI](docs/cli-reference.md) · [Versioning](docs/versioning.md) · [Evaluation](docs/evaluation.md) · [Deployment](docs/deployment.md) · [Testing](docs/testing.md) · [Troubleshooting](docs/troubleshooting.md) · [Decisions](docs/design-decisions.md) · [Case study](docs/portfolio-case-study.md) · [Roadmap](docs/roadmap.md)

See [CONTRIBUTING](CONTRIBUTING.md), [SECURITY](SECURITY.md), [third-party notices](THIRD_PARTY_NOTICES.md) and [Apache-2.0](LICENSE). Maintainers should complete the [publication checklist](docs/maintainer-checklist.md).
