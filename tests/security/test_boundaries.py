import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import zipfile
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from verisight.api import create_app
from verisight.compiler import parse
from verisight.evidence import native_extract
from verisight.models import AuditTask, Evidence, Fact
from verisight.util import ReviewError, read_json, safe_path


@pytest.mark.parametrize(
    "path",
    [
        "../secret",
        "/absolute",
        "x/../../y",
        "x\\y",
        "x:stream",
        "CON",
        "aux.txt",
        "folder/NUL",
        "trailing.",
        "trailing ",
        "a//b",
    ],
)
def test_paths_are_rejected(tmp_path, path):
    with pytest.raises(ReviewError):
        safe_path(tmp_path, path)


def test_posix_symlink_escape(tmp_path):
    if sys.platform == "win32":
        pytest.skip("POSIX symlink; NTFS junction tested separately")
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ReviewError):
        safe_path(root, "link/a.txt")


@pytest.mark.windows_only
@pytest.mark.skipif(sys.platform != "win32", reason="NTFS junction requires Windows")
def test_ntfs_junction_escape(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    link = root / "junction"
    p = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
    assert p.returncode == 0, p.stderr
    try:
        with pytest.raises(ReviewError):
            safe_path(root, "junction/a.txt")
    finally:
        os.rmdir(link)


@pytest.mark.parametrize("data", ['{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'])
def test_untrusted_json(tmp_path, data):
    p = tmp_path / "bad.json"
    p.write_text(data)
    with pytest.raises(ReviewError):
        read_json(p)


@pytest.mark.parametrize("mutation", ["bbox", "page", "missing", "duplicate", "prefill", "nonfinite"])
def test_evidence_contracts_reject_invalid_claims(task, mutation):
    from pydantic import ValidationError

    if mutation == "bbox":
        with pytest.raises(ValidationError):
            Evidence(
                evidence_id="e",
                material_id="m",
                page_index=0,
                bbox_xyxy_normalized=[0.9, 0.1, 0.2, 0.3],
                raw_text="",
                fact_key="label.model",
                extraction_method="manual",
            )
    elif mutation == "page":
        with pytest.raises(ValidationError):
            Evidence(
                evidence_id="e",
                material_id="m",
                page_index=12,
                bbox_xyxy_normalized=[0.1, 0.1, 0.2, 0.3],
                raw_text="",
                fact_key="label.model",
                extraction_method="manual",
            )
    elif mutation == "missing":
        task["facts"][0].update(value=None, status="missing_confirmed")
        from verisight.evidence import validate_references

        with pytest.raises(ReviewError):
            validate_references(AuditTask.model_validate(task), [])
    elif mutation == "duplicate":
        task["facts"].append(task["facts"][0])
        with pytest.raises(ValidationError):
            AuditTask.model_validate(task)
    elif mutation == "prefill":
        task["provider"] = "paddleocr"
        with pytest.raises(ValidationError):
            AuditTask.model_validate(task)
    else:
        with pytest.raises(ValidationError):
            Fact(key="x", status="present", value_type="number", value=float("nan"))


def test_http_host_header_upload_and_origin_boundaries(tmp_path, example):
    with TestClient(create_app(tmp_path / "data"), base_url="http://127.0.0.1") as c:
        assert c.post("/rulesets", content="{}").status_code == 403
        assert c.get("/health", headers={"Host": "attacker.example"}).status_code == 400
        assert (
            c.post(
                "/materials?name=../escape.png", content=b"x", headers={"X-VeriSight": "local"}
            ).status_code
            == 409
        )
        for name, data in [
            ("bad.pdf", b"%PDF-1.7 broken"),
            ("bad.png", b"not-an-image"),
            ("payload.zip", b"PK\x03\x04"),
        ]:
            r = c.post("/materials", params={"name": name}, content=data, headers={"X-VeriSight": "local"})
            assert r.status_code == 409, (name, r.text)
        r = c.post("/materials?name=large.png", content=b"x" * 10000001, headers={"X-VeriSight": "local"})
        assert r.status_code == 413
        r = c.get("/health")
        assert r.headers["x-content-type-options"] == "nosniff"
        assert "frame-ancestors" in r.headers["content-security-policy"]


def test_oversized_image_and_pdf_decode_fail_explicitly(tmp_path, task):
    p = tmp_path / "large.png"
    im = Image.new("1", (4100, 4100))
    im.save(p)
    im.close()
    t = {
        **task,
        "facts": [],
        "materials": [{"material_id": "large", "role": "label_photo", "path": "large.png"}],
    }
    with pytest.raises(ReviewError):
        native_extract(AuditTask.model_validate(t), tmp_path, False)
    for name, data in [("broken.pdf", b"%PDF-1.7\n%%%%EOF"), ("fake.png", b"\x89PNG\r\n\x1a\ninvalid")]:
        p = tmp_path / name
        p.write_bytes(data)
        t["materials"][0]["path"] = name
        with pytest.raises(ReviewError):
            native_extract(AuditTask.model_validate(t), tmp_path, False)


def test_regex_resource_limit_and_policy_size(policy, task):
    from verisight.compiler import Policy
    from verisight.core import execute

    policy["checks"] = [
        {
            "id": "PATTERN",
            "description": "Bounded regex",
            "requirements": {"op": "regex", "left": "label.model", "value": "(a+)+$"},
        }
    ]
    task["facts"][0]["value"] = "a" * 100001
    with pytest.raises(ReviewError, match="regex_input_limit"):
        execute(
            Policy.model_validate(policy),
            AuditTask.model_validate(task),
            [Fact.model_validate(f) for f in task["facts"]],
        )
    with pytest.raises(ReviewError, match="policy_too_large"):
        parse(b"x" * 128001)


def test_archive_scanner_rejects_zip_slip_symlink_and_nested_secret(tmp_path):
    script = Path(__file__).resolve().parents[2] / "scripts/verify_public_tree.py"
    spec = importlib.util.spec_from_file_location("public_scan", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("../escape.txt", "untrusted")
    assert module.audit(tmp_path)["status"] == "FAIL"
    bad.unlink()
    with zipfile.ZipFile(bad, "w") as z:
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        z.writestr(info, "outside")
    assert module.audit(tmp_path)["status"] == "FAIL"
    bad.unlink()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("inner.txt", "sk" + "-" + "a" * 32)
    assert any(f["check"] == "credential_pattern" for f in module.audit(tmp_path)["findings"])


def test_wheel_record_digest_is_verified_before_credential_exclusion(tmp_path):
    import base64
    import hashlib

    script = Path(__file__).resolve().parents[2] / "scripts/verify_public_tree.py"
    spec = importlib.util.spec_from_file_location("record_scan", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = b"original safe source"
    checksum = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
    package = tmp_path / "example.whl"

    def write(checksum):
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("module.py", data)
            archive.writestr(
                "example.dist-info/RECORD",
                f"module.py,sha256={checksum},{len(data)}\nexample.dist-info/RECORD,,\n",
            )

    write(checksum)
    assert module.audit(tmp_path)["status"] == "PASS"
    write("a" * 43)
    assert module.audit(tmp_path)["status"] == "FAIL"
    package.unlink()
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("module.py", data)
        archive.comment = ("sk" + "-" + "x" * 35).encode()
    assert any(f["check"] == "credential_pattern" for f in module.audit(tmp_path)["findings"])
