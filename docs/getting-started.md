# Getting started / 开始使用

Use a fresh virtual environment and either README's commands. No sibling directory is needed. A core install runs `task.json` without image libraries; install `[web,pdf]` for source-backed manual annotations and the workspace.

After building the example policy, run:

```bash
verisight audit run --task examples/product-label-review/task-evidence.json --artifacts .local/artifacts --out .local/evidence-result.json
```

Material paths are relative to the task's parent unless --material-root is provided. Your own task must use declared field types and a separately versioned policy. Keep truth labels in evaluation files, separate from audit requests.

In the workspace import rules/rules.yaml. Upload label.png as label_photo, manual.pdf as manual_document and support.pdf as supporting_document. Choose local PaddleOCR only after explicit model setup. Structured/manual annotations must use the material IDs displayed by the upload view. The browser test remaps those IDs when running manual mode.

中文：结构化断言、人工标注和实际 OCR 是三个不同的输入来源。未知事实不会自动变成已确认缺失。材料路径必须位于指定根目录内。
