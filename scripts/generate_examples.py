"""Create original product documents and explicit, human-authored example annotations."""

from copy import deepcopy
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import yaml

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/product-label-review"
FIELDS = {
    "product.category": {"value_type": "string"},
    "product.declared_model": {"value_type": "string"},
    "product.demo_only": {"value_type": "boolean"},
    "label.model": {"value_type": "string"},
    "label.made_on": {"value_type": "string"},
    "label.warning": {"value_type": "string"},
    "label.voltage": {"value_type": "number", "unit": "V"},
    "manual.voltage": {"value_type": "number", "unit": "V"},
    "document.valid_until": {"value_type": "date"},
}
VALUES = {
    "label.model": "VENTA-256",
    "label.made_on": "2027-02-14",
    "label.warning": "Keep dry. Indoor use only.",
    "label.voltage": 12.0,
    "manual.voltage": 12.0,
    "document.valid_until": "2028-03-31",
}
PREFIX = {
    "label.model": "Model:",
    "label.made_on": "Made on:",
    "label.warning": "Warning:",
    "label.voltage": "Voltage:",
    "manual.voltage": "Supply:",
    "document.valid_until": "Valid through:",
}
ROLE = {
    k: (
        "manual_document"
        if k.startswith("manual.")
        else "supporting_document"
        if k.startswith("document.")
        else "label_photo"
    )
    for k in VALUES
}
MATERIAL = {
    k: ("manual" if k.startswith("manual.") else "support" if k.startswith("document.") else "label")
    for k in VALUES
}
RULE_FIELDS = {
    "LABEL-001": "label.model",
    "LABEL-002": "label.model",
    "LABEL-003": "label.made_on",
    "DOC-001": "document.valid_until",
    "LABEL-004": "label.warning",
    "DOC-002": "manual.voltage",
}


def policy():
    applies = {"left": "product.category", "op": "equals", "value": "portable_fan"}
    checks = [
        {
            "id": "LABEL-001",
            "description": "The product label states a model identifier.",
            "requirements": {"op": "required", "fact": "label.model"},
        },
        {
            "id": "LABEL-002",
            "description": "The label and registry model identifiers agree.",
            "depends_on": ["LABEL-001"],
            "requirements": {
                "op": "all",
                "children": [
                    {"op": "eq_normalized", "left": "product.declared_model", "right": "label.model"},
                    {"op": "not", "children": [{"op": "equals", "left": "label.model", "value": ""}]},
                ],
            },
        },
        {
            "id": "LABEL-003",
            "description": "The manufacture date is a valid ISO calendar date.",
            "requirements": {
                "op": "all",
                "children": [
                    {"op": "regex", "left": "label.made_on", "value": r"[0-9]{4}-[0-9]{2}-[0-9]{2}"},
                    {"op": "date_valid", "left": "label.made_on"},
                ],
            },
        },
        {
            "id": "DOC-001",
            "description": "The support document remains current on the chosen review date.",
            "unless": {"field": "product.demo_only", "op": "eq", "value": True},
            "requirements": {
                "op": "date_after",
                "left": "document.valid_until",
                "right": "review_date",
                "inclusive": True,
            },
        },
        {
            "id": "LABEL-004",
            "description": "The warning includes our handling instruction.",
            "requirements": {
                "op": "all",
                "children": [
                    {"op": "required", "fact": "label.warning"},
                    {"op": "contains", "left": "label.warning", "value": "Keep dry", "case_sensitive": False},
                ],
            },
        },
        {
            "id": "DOC-002",
            "description": "The manual and label list the same supply voltage.",
            "requirements": {
                "op": "numeric_compare",
                "left": "label.voltage",
                "right": "manual.voltage",
                "comparison": "eq",
                "unit": "V",
                "tolerance": 0.0,
            },
        },
    ]
    for check in checks:
        check.update(
            version="1.0.0", applicability=deepcopy(applies), evidence_roles=[], on_unknown="ambiguous"
        )
    return {
        "schema_version": "1.1",
        "rule_set_id": "label-document-review",
        "version": "1.0.0",
        "description": "Original project examples: explicit label and document review preferences.",
        "fields": FIELDS,
        "extractors": [{"key": k, "role": ROLE[k], "prefix": PREFIX[k], **FIELDS[k]} for k in VALUES],
        "checks": checks,
    }


def canvas(lines):
    image = Image.new("RGB", (1800, 1200), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1800, 150), fill="#e9f5f1")
    draw.text((75, 25), "SYNTHETIC EXAMPLE", font=ImageFont.load_default(size=48), fill="#16384a")
    draw.text((75, 90), "NOT A LEGAL CERTIFICATE", font=ImageFont.load_default(size=28), fill="#16384a")
    boxes = {}
    for key, y, text in lines:
        font = ImageFont.load_default(size=52)
        draw.text((85, y), text, font=font, fill="#16384a")
        x1, y1, x2, y2 = draw.textbbox((85, y), text, font=font)
        boxes[key] = [x1 / 1800, y1 / 1200, x2 / 1800, y2 / 1200]
    draw.text(
        (85, 1100),
        "Example Workshop  |  Original project examples",
        font=ImageFont.load_default(size=28),
        fill="#466273",
    )
    return image, boxes


def display(key, value):
    return (
        PREFIX[key] + " " + (str(int(value)) + " V" if FIELDS[key]["value_type"] == "number" else str(value))
    )


def write_materials(folder, values, obscured=None, missing=None):
    folder.mkdir(parents=True, exist_ok=True)
    boxes = {}
    images = []
    label_lines = []
    for key, y in [
        ("label.model", 240),
        ("label.made_on", 405),
        ("label.voltage", 570),
        ("label.warning", 735),
    ]:
        if key == missing:
            continue
        text = display(key, values[key]) if key != obscured else PREFIX[key] + " [obscured]"
        label_lines.append((key, y, text))
    label, b = canvas(label_lines)
    label.save(folder / "label.png")
    boxes.update(b)
    images.append(label)
    manual, b = canvas([("manual.voltage", 300, display("manual.voltage", values["manual.voltage"]))])
    manual.save(folder / "manual.pdf", resolution=144)
    boxes.update(b)
    images.append(manual)
    page1, _ = canvas([("notes", 300, "Support notes for an example portable fan.")])
    page2, b = canvas(
        [("document.valid_until", 300, display("document.valid_until", values["document.valid_until"]))]
    )
    boxes.update(b)
    page1.save(folder / "support.pdf", resolution=144, save_all=True, append_images=[page2])
    images.extend([page1, page2])
    if missing:
        boxes[missing] = [0.0, 0.15, 1.0, 0.9]
    for image in images:
        image.close()
    return boxes


def task(identifier, values, folder, boxes, missing=None, obscured=None):
    evidence = []
    facts = []
    for i, (key, value) in enumerate(values.items()):
        status = "missing_confirmed" if key == missing else "unknown" if key == obscured else "present"
        eid = "annotation-" + str(i)
        ev = {
            "evidence_id": eid,
            "material_id": MATERIAL[key],
            "page_index": 1 if key == "document.valid_until" else 0,
            "bbox_xyxy_normalized": boxes[key],
            "raw_text": (
                "Complete label panel inspected; field absent."
                if key == missing
                else "[obscured]"
                if key == obscured
                else display(key, value)
            ),
            "normalized_value": value if status == "present" else None,
            "fact_key": key,
            "extraction_method": "manual",
            "status": status,
            "coverage_confirmed": key == missing,
        }
        evidence.append(ev)
        facts.append(
            {
                "key": key,
                "value": value if status == "present" else None,
                **FIELDS[key],
                "status": status,
                "evidence_ids": [eid],
            }
        )
    product = {"category": "portable_fan", "declared_model": "VENTA-256", "demo_only": False}
    return {
        "schema_version": "1.0",
        "task_id": identifier,
        "rule_set_id": "label-document-review",
        "version": "1.0.0",
        "product": product,
        "review_date": "2027-04-15",
        "facts": facts,
        "evidence": evidence,
        "materials": [
            {"material_id": "label", "role": "label_photo", "path": folder + "/label.png"},
            {"material_id": "manual", "role": "manual_document", "path": folder + "/manual.pdf"},
            {"material_id": "support", "role": "supporting_document", "path": folder + "/support.pdf"},
        ],
        "provider": "structured",
    }


def main():
    for part in ("rules", "materials", "expected"):
        (EXAMPLE / part).mkdir(parents=True, exist_ok=True)
    rules = policy()
    (EXAMPLE / "rules/rules.yaml").write_text(yaml.safe_dump(rules, sort_keys=False), encoding="utf-8")
    boxes = write_materials(EXAMPLE / "materials", VALUES)
    positive = task("example-review", VALUES, "materials", boxes)
    (EXAMPLE / "task-evidence.json").write_text(json.dumps(positive, indent=2), encoding="utf-8")
    core = deepcopy(positive)
    core.update(task_id="example-structured", materials=[], evidence=[])
    for fact in core["facts"]:
        fact["evidence_ids"] = []
    (EXAMPLE / "task.json").write_text(json.dumps(core, indent=2), encoding="utf-8")
    (EXAMPLE / "materials/registry.json").write_text(json.dumps(core["product"], indent=2), encoding="utf-8")
    (EXAMPLE / "facts.json").write_text(json.dumps(core["facts"], indent=2), encoding="utf-8")
    ocr = deepcopy(positive)
    ocr.update(task_id="example-local-ocr", provider="paddleocr", facts=[], evidence=[])
    (EXAMPLE / "task-ocr.json").write_text(json.dumps(ocr, indent=2), encoding="utf-8")
    (EXAMPLE / "expected/regions.json").write_text(json.dumps(boxes, indent=2), encoding="utf-8")
    suite = []
    for rid, key in RULE_FIELDS.items():
        for variant in ("satisfied", "violated", "insufficient"):
            values = deepcopy(VALUES)
            missing = None
            obscured = None
            if variant == "violated":
                if rid == "LABEL-001":
                    missing = key
                elif rid == "LABEL-002":
                    values[key] = "VENTA-864"
                elif rid == "LABEL-003":
                    values[key] = "2027-19-42"
                elif rid == "DOC-001":
                    values[key] = "2026-01-31"
                elif rid == "LABEL-004":
                    values[key] = "Store upright."
                else:
                    values[key] = 9.0
            elif variant == "insufficient":
                obscured = key
            name = rid.lower() + "-" + variant
            folder = "materials/cases/" + name
            boxes = write_materials(EXAMPLE / folder, values, obscured, missing)
            sample = task("example-" + name, values, folder, boxes, missing, obscured)
            suite.append(
                {
                    "task": sample,
                    "expected": {"satisfied": "pass", "violated": "reject", "insufficient": "ambiguous"}[
                        variant
                    ],
                    "target_check": rid,
                    "variant": variant,
                }
            )
    (EXAMPLE / "expected/cases.json").write_text(json.dumps(suite, indent=2), encoding="utf-8")
    regression = [{"task": c["task"], "expected": c["expected"]} for c in suite]
    (EXAMPLE / "expected/regression.json").write_text(json.dumps(regression, indent=2), encoding="utf-8")
    (EXAMPLE / "expected/structured-truth.json").write_text(
        json.dumps({core["task_id"]: "pass"}), encoding="utf-8"
    )
    (EXAMPLE / "README.md").write_text(
        """# Original project examples

A fictional portable fan, VENTA-256, from Example Workshop. The six explicit review preferences are illustrative business rules, not legal requirements. Every image and document is visibly synthetic. All text, graphics, policy, cases and annotations were authored for this example set.

`task.json` is an explicit user-asserted structured task and needs no image parser. `task-evidence.json` includes manual source annotations. `task-ocr.json` supplies only real materials; the OCR provider must extract values itself. Manual annotations never enter the OCR input. The support date is on PDF page index 1. `expected/cases.json` provides satisfied, violated and insufficient cases for every check, linked to independently rendered materials. `expected/regions.json` is the authored image-region truth for optional IoU checks.

No real brand, certificate or customer data is used. Images rasterize Pillow's bundled Aileron face; no font software is bundled. Run `python scripts/generate_examples.py` to regenerate the original set.
""",
        encoding="utf-8",
    )
    with Image.open(EXAMPLE / "materials/label.png") as im:
        im.filter(ImageFilter.GaussianBlur(25)).save(EXAMPLE / "materials/blurred-label.png")
    blank, _ = canvas([])
    blank.save(EXAMPLE / "materials/blank-label.png")
    blank.close()
    print("Original project examples generated: six rules and eighteen annotated cases.")


if __name__ == "__main__":
    main()
