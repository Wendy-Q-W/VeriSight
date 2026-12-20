# Evidence model / 证据模型

Material stores material_id, role, MIME, SHA256, original_name and page_count. Evidence stores evidence_id, material_id, page_index, bbox_xyxy_normalized, raw_text, normalized_value, fact_key, extraction_method, status and coverage_confirmed. Fact stores typed value/unit/status and evidence_ids. Their JSON schemas are packaged.

Pages are zero based in storage, one based in the UI. Boxes are [x1/W,y1/H,x2/W,y2/H] in the decoded/rendered page frame. Multiply by that same frame size to reverse the mapping. PDF pages render at scale 2. Bounds require 0<=x1<x2<=1 and 0<=y1<y2<=1. The UI waits for the selected source frame and ignores stale responses.

| State | Meaning |
|---|---|
| present | Typed assertion or reliable observation |
| missing_confirmed | Explicit coverage and absence annotation |
| unknown | No reliable observation, non-detection or conflicting values |
| unreadable | Detected prefix with low confidence/unparseable value |
| execution error | Decoder/provider/model fault; independent audit error and null label |

Structured facts without evidence are user assertions. Manual examples are marked manual. OCR rejects prefilled facts/evidence, reads configured line prefixes and requires confidence >=0.75. Every matching line is preserved. Conflicting values or unreadable alternatives prevent a confident fact. Non-detection never confirms absence.

Optional VERISIGHT_OCR_CACHE_DIR stores per-page lines keyed by file digest, page, runtime versions, model digests and render parameters. Record integrity is checked and IDs/roles remapped to the current task. The cache contains document text; use a private directory and manage retention separately. No shared-user cache/export is configured.

Limits: 10 MB/material, 25 MB/task, 12 materials, 12 PDF pages/material, 16 million pixels/page/image and 32 million total decoded pixels. OCR timeout is 90 seconds; decode/render timeout 20 seconds. Uploads decode before acceptance; source downloads recheck SHA256.

中文：文字、标准化值、材料哈希、页码、坐标共同形成证据链。人工标注不会被标记为 OCR。缓存包含正文，应独立保留和清理。
