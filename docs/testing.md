# Testing / 测试

Install development extras, then:

```bash
python -m pytest tests -m "not ocr" -q
python -m ruff check src tests scripts --no-cache
python -m mypy src
```

For true OCR configure the three runtime/model variables in deployment and run python -m pytest tests -q. Without them OCR tests explicitly skip. POSIX symlink and NTFS junction checks are mutually platform-specific; skips never count as inference success.

python scripts/platform_acceptance.py --out .local/acceptance runs tests, lint/types, wheel/sdist builds, fresh venv installs, pip check and actual CLI/HTTP smoke from outside the source tree. Use a new source checkout and output per OS/Python cell. Summaries record normalized source digests. Raw logs may contain local paths; keep them private.

Four local cells: Windows 11/Ubuntu 24.04 × Python 3.11/3.13. Exact outcomes are in [matrix.json](acceptance/matrix.json) and [delivery report](../DELIVERY_REPORT.md). Ubuntu runs in an actual local QEMU guest. Hosted CI has NOT RUN.

python scripts/browser_e2e.py --out .local/browser --ocr starts a fresh local server and Chromium-family browser. --executable accepts an already installed browser. It imports, uploads, recognizes actual materials, waits for the matching PDF frame, exports JSON and verifies feedback/quality/version gates/rollback. Omit --ocr for explicitly manual annotations. Browser dependencies must be installed by the user.

python scripts/benchmark.py --out .local/performance --ocr measures 100 structured reviews, cold/cached actual OCR, invocation counts and 50 ms RSS sampling. [Performance data](acceptance/performance.json) is a local example, not a throughput claim.

Security cases cover traversal, POSIX links/NTFS junctions, oversized/corrupt files, YAML/JSON, regex bounds, hostile archives, plugin faults and HTTP protections. Truth remains outside the executor.

中文：每个环境重新测试新目录与安装包。未运行与跳过单独标明，真实 OCR 不用预设结果替代。原始日志不作为公开报告。
