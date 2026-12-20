# VeriSight local delivery report

Date: 2026-12-18. Status: local engineering acceptance PASS; final content audit PASS. No hosted publication was performed.

## Acceptance

| Check | Status | Reproducible evidence |
|---|---|---|
| Product installation | PASS | PACKAGE_INSTALLATION_AUDIT.json: eight fresh final-package installs plus a core-only environment |
| Original example | PASS | Six explicit checks, 18 independently rendered annotated cases; tests/integration/test_examples.py |
| Typed DSL and artifacts | PASS | tests/unit/test_rules.py; version/source/IR/content hash verification |
| CLI/API/Web | PASS | Installed smoke journeys and docs/acceptance/browser.json |
| Actual OCR/PDF | PASS on Windows CPU | Five opt-in OCR tests; source text, boxes, multi-page indices, cache identity, conflict/blur handling |
| Versioning and feedback | PASS | Gated candidate regression, introduced-error rejection, three feedback classes and exact hash rollback |
| Quality plugins | PASS | Independent processes, explicit truth, bounded I/O, crash/timeout isolation and real descendant termination |
| Security | PASS | Path/link boundaries, real NTFS/POSIX checks, file/pixel limits, native upload decoding, YAML/JSON, regex and archive checks |
| Windows/Ubuntu | PASS | Four cells below; lint/types and wheel/sdist smoke in each |
| Final wheel/sdist | PASS | Historical edition tested in four cells; author edition installed on Windows Python 3.13 |
| Public content/history | PASS | PUBLIC_CONTENT_AUDIT.json; full post-commit check retained privately |
| Dependency vulnerability review | PASS | 75 development and 75 optional OCR package records, zero known advisories, no skipped packages at review time |
| License inventory | PASS; holder confirmation REQUIRED | THIRD_PARTY_NOTICES.md and docs/dependencies.json; no weights/native dependency binaries redistributed |
| Ubuntu OCR | NOT RUN | Optional capability; core, PDF and workspace do not depend on it |
| Hosted CI | NOT RUN | Workflow prepared locally; requires a future maintainer upload |
| Remote publication | NOT RUN | No GitHub repository, remote, push, uploaded files or Release created |

## Test results

110 passed, 1 skipped in the complete Windows Python 3.13 suite, including actual CPU OCR. One upstream Starlette/httpx deprecation warning is recorded; no failed checks. The POSIX symlink test skips on Windows and is paired with an actual NTFS junction test. The reverse platform-specific skip applies on Ubuntu. Five OCR tests are deselected in the core matrix and are never counted as executed inference there.

| Cell | Python | Passed | Platform skips | wheel + sdist / lint / types |
|---|---|---:|---:|---|
| windows311-release | 3.11.18 | 105 | 1 | PASS |
| windows313-release | 3.13.14 | 105 | 1 | PASS |
| ubuntu311-release | 3.11.18 | 105 | 1 | PASS |
| ubuntu313-release | 3.13.18 | 105 | 1 | PASS |

Host: Windows 11, build 26300. Python 3.11's compatibility API reports release 10; this is the same Windows 11 host. Ubuntu: actual local QEMU guest, 24.04.5 LTS, kernel 6.8.0-155-generic. Tested implementation commit: 31d4990. Documentation/package snapshot: 6af9a1e. The final metadata commit can be inspected with git log -1; it is intentionally not embedded recursively into itself.

Common normalized source digest (engine, tests, scripts, original examples and build configuration):

`016c8f02ba27f0f2ecf4135bc1256ab514e0bd25fe558bffbee5e8cc1706be01`

The matrix's per-cell package digests describe its independently built snapshot packages. The runtime-edition packages were installed into eight fresh environments; their historical hashes remain in PACKAGE_INSTALLATION_AUDIT.json. The author-edition hashes below were additionally checked in two fresh Windows Python 3.13 environments, completed CLI review/export/evaluation, served real HTTP/OpenAPI/web assets and passed pip check. A ninth fresh core-only environment verified the structured review/evaluation with no Pillow, FastAPI or PaddleOCR installed.

## Final local distributions

| File in dist/ | Bytes | SHA256 |
|---|---:|---|
| verisight-0.1.0-py3-none-any.whl | 55837 | `50e802b1d482384de3a8b19411f22b7bac5bb74bef7b99dae6387a516208870b` |
| verisight-0.1.0.tar.gz | 3429669 | `d55591461d22bf4e579b828bf756d9094627d017e572f197b30a7538c7461602` |

Install from this local directory:

```bash
python -m pip install "dist/verisight-0.1.0-py3-none-any.whl[web,pdf]"
python -m pip check
```

The sdist includes original examples/tests/technical documentation. Delivery-specific root audit/manifest/report files are separate local deliverables to avoid recursive package-checksum references. No model weights or third-party runtime binaries are bundled.

## Browser and measured performance

Edge 159.0.4402.55 completed a fresh actual local OCR workflow: three uploads, six-check pass, PDF evidence on zero-based page 1, correctly matched source rendering, JSON download, feedback/quality, equivalent candidate activation/rollback and blocked activation after one introduced error. There were zero JavaScript errors. Original screenshots are under docs/images; the demo walkthrough is docs/demo-script.md.

100 structured reviews: median 2.603 ms, p95 3.335 ms. Actual four-page OCR: cold 14.763 s with four inference calls; cached 0.503 s with zero inference calls and four verified cache hits. Sampled process-tree peak RSS: 1136414720 bytes, sampled every 50 ms. Shared pages can be counted more than once; this local workload was not an isolated CPU benchmark or an exact memory maximum. These figures do not establish general recognition accuracy or throughput.

## Fixes proven by tests

- Decode uploaded images/PDFs before accepting them; bound total decoded pixels.
- Preserve unknown versus proven absence, typed units/dates and conflicting source evidence.
- Discard stale browser image requests and wait for the selected PDF frame.
- Bound plugin input/output and terminate complete owned process trees, including Windows virtual-environment launchers, on timeout or output overflow.
- Verify wheel RECORD digests against actual members before excluding those verified hashes from credential matching; inspect archive comments, paths and links as well.

## Reproduce

```bash
python -m pip install -e ".[web,pdf,dev]"
python -m pytest tests -m "not ocr" -q
python -m ruff check src tests scripts --no-cache
python -m mypy src
python scripts/platform_acceptance.py --out .local/acceptance
python scripts/verify_public_tree.py
```

README.md and README.zh-CN.md contain the installed command journey. For actual OCR, explicitly configure existing runtime/model folders as described in docs/deployment.md, then run all tests and scripts/browser_e2e.py --ocr. No automatic model download occurs. An external private dictionary can be supplied to the content auditor; the public tree does not contain its terms or source locations. Raw logs remain outside the distributable tree; public evidence is under docs/acceptance and PACKAGE_INSTALLATION_AUDIT.json.

## Content and maintenance

The content audit covers distributable files, nested wheel/sdist members, binary metadata/strings and all reachable Git objects. Original asset provenance and the displayed screenshots were also reviewed. The heuristic scanner complements semantic review. PUBLIC_FILE_MANIFEST.json lists every other tracked file's size/SHA256, explicitly excluding its own recursive digest; dist hashes are recorded separately above. Local Git has a fresh main history and no remote. Final post-commit validation, manifest verification and Git integrity checks must be clean at handoff.

Before any publication the maintainer must confirm copyright ownership/Apache-2.0 authority, truthful Git attribution and security/contact details, and choose an account/repository visibility. Follow docs/maintainer-checklist.md and docs/github-upload-guide.md manually. Ubuntu OCR and hosted CI remain explicitly unrun. This product is a trusted single-user loopback application with configured prefix extraction; no authentication, broad layout understanding, legal certification or hostile-plugin sandbox is claimed.

Project author and maintainer: **Wendy-Q-W**. Authorship metadata was supplied by the owner; no personal email or uncreated repository URL is asserted.

## Wendy-Q-W author edition

Project author and maintainer metadata, copyright notices, bilingual homepages and upload instructions were updated. Runtime src is byte-identical to the fully tested implementation. Package author fields and sdist AUTHORS.md were verified; both rebuilt distributions passed fresh Windows Python 3.13 installations, pip check and real CLI/HTTP smoke tests. The previous four-cell matrix is retained as historical runtime evidence and was not rerun for this metadata-only update. No remote action was performed.
