# Third-party notices

Project source and original examples use Apache-2.0, with project attribution in NOTICE. Installed dependencies, weights and system browsers retain their own licenses. No third-party runtime binaries or model weights are included in the project wheel/sdist.

| Component | Reviewed license / handling |
|---|---|
| Pydantic / PyYAML | MIT; separately installed |
| regex | Apache-2.0 AND CNRI-Python in installed metadata |
| FastAPI / Starlette / Uvicorn / python-multipart | Preserve upstream MIT/BSD/Apache notices as recorded in inventory |
| Pillow | MIT-CMU; native notices retained in its wheels |
| pypdfium2 | Apache-2.0 OR BSD-3-Clause; PDFium and bundled components have additional notices |
| PaddleOCR / PaddlePaddle / PaddleX | Apache-2.0; optional separately installed runtime |
| PP-OCRv5 mobile detector/recognizer | Model cards declare Apache-2.0; user obtains separately |
| Aileron Regular rendered by Pillow | Creator states No Rights Reserved; original rendered pixels only, no font file |
| System browser | Test tool only; no binary redistributed |

Exact installed metadata appears in [inventory](docs/dependencies.json), with reproduction constraints in requirements/. Native dependency distributions can contain multiple upstream licenses; preserve their license directories if redistributing those binaries. Inventory is an engineering review of recorded versions, not a blanket legal opinion about future builds. Vulnerability checks cover known public advisories at the recorded date.

Reviewed primary sources: [Pillow font API](https://pillow.readthedocs.io/en/stable/reference/ImageFont.html), [Aileron creator](https://dotcolon.net/fonts/aileron/), [PDFium license](https://pdfium.googlesource.com/pdfium/+/refs/heads/main/LICENSE), [pypdfium2](https://pypdfium2.readthedocs.io/en/stable/), [detector](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det), [recognizer](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_rec).

Before publication the maintainer must confirm the copyright holder identity and authority to grant Apache-2.0 for all project contributions. Review notices again if dependencies or binary distribution scope change.

Project author and maintainer: **Wendy-Q-W**. Authorship metadata was supplied by the owner; no personal email or uncreated repository URL is asserted.
