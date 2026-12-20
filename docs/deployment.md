# Deployment / 安装部署

Use a virtual environment on Windows 11/Ubuntu 24.04 and Python 3.11/3.13. Python 3.12 is declared compatible but outside this acceptance matrix. Core: python -m pip install .; workspace: python -m pip install ".[web,pdf]". Public dependencies need pip network access or a separately prepared wheelhouse; no global installer is required.

Local package installation, from the project root:

```bash
python -m pip install "dist/verisight-0.1.0-py3-none-any.whl[web,pdf]"
python -m pip check
```

Use another environment for python -m pip install "dist/verisight-0.1.0.tar.gz[web,pdf]". The sdist includes examples/tests/docs. requirements constraints pin tested versions, not wheel hashes; optional platform resolution may differ.

## Explicit local OCR

Install python -m pip install ".[web,ocr]", or use a separate OCR venv and set VERISIGHT_OCR_PYTHON to its executable. That runtime must also import VeriSight. Tested: PaddleOCR 3.8.0/PaddlePaddle 3.3.1 with mobile weights. PaddleX requires PyYAML 6.0.2; optional OCR constraints are separate from development constraints.

Obtain weights yourself after reviewing upstream [detector](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det) and [recognizer](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_rec) cards, declaring Apache-2.0 at review time. No weights or download commands are included. [Tested file digests](ocr-models.json) contain no local paths.

Set VERISIGHT_OCR_DET_DIR and VERISIGHT_OCR_REC_DIR to existing model folders. PowerShell: $env:NAME='your-local-value'; bash: export NAME='your-local-value'. Optional VERISIGHT_OCR_CACHE_DIR selects a private text cache. After building the policy:

```bash
verisight audit run --task examples/product-label-review/task-ocr.json --artifacts .local/artifacts --out .local/ocr-result.json
```

Windows CPU OCR is tested. Ubuntu OCR is NOT RUN; core/PDF/web remain independent and tested. Missing/incorrect models produce errors. Python socket connect/DNS are blocked in the worker with offline flags; this is not a kernel sandbox against compromised native dependencies.

## Storage

verisight serve --data .local/workspace --port 8765 binds loopback. SQLite, sources and feedback stay there. Back up after stopping. Task deletion/retention collects unreferenced sources; explicitly configured OCR caches need separate retention. Do not expose this unauthenticated service publicly. Multi-user hosting needs further design.

中文：安装包可独立安装，OCR 可选。模型由用户自行获取并授权，不自动下载。运行数据与缓存包含正文，必须保存在私有目录。
