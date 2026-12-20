# Original project examples

A fictional portable fan, VENTA-256, from Example Workshop. The six explicit review preferences are illustrative business rules, not legal requirements. Every image and document is visibly synthetic. All text, graphics, policy, cases and annotations were authored for this example set.

`task.json` is an explicit user-asserted structured task and needs no image parser. `task-evidence.json` includes manual source annotations. `task-ocr.json` supplies only real materials; the OCR provider must extract values itself. Manual annotations never enter the OCR input. The support date is on PDF page index 1. `expected/cases.json` provides satisfied, violated and insufficient cases for every check, linked to independently rendered materials. `expected/regions.json` is the authored image-region truth for optional IoU checks.

No real brand, certificate or customer data is used. Images rasterize Pillow's bundled Aileron face; no font software is bundled. Run `python scripts/generate_examples.py` to regenerate the original set.
