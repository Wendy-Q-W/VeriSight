"""Inspect distributable text, metadata, archives and complete local Git objects."""

import argparse
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import zipfile

EXCLUDE = {".git", ".venv", ".local", "build", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def safe_member(name):
    value = name.replace("\\", "/")
    return (
        bool(value)
        and not value.startswith("/")
        and ":" not in value
        and ".." not in PurePosixPath(value).parts
    )


def inspect_archive(data, name, visit, depth):
    if depth > 3:
        raise ValueError("archive_depth_limit")
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if len(z.infolist()) > 5000:
                raise ValueError("archive_member_limit")
            total = 0
            if z.comment:
                visit(name + "!archive-comment.txt", z.comment, depth + 1)
            for info in z.infolist():
                if not safe_member(info.filename):
                    raise ValueError("unsafe_archive_member")
                if info.comment:
                    visit(name + "!" + info.filename + ".comment.txt", info.comment, depth + 1)
                if info.is_dir():
                    continue
                total += info.file_size
                if total > 100_000_000 or info.file_size > 20_000_000:
                    raise ValueError("archive_size_limit")
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("archive_link")
                member_data = z.read(info)
                if info.filename.endswith(".dist-info/RECORD"):
                    rows = list(csv.reader(io.StringIO(member_data.decode("utf-8"))))
                    sanitized = []
                    for row in rows:
                        if len(row) != 3:
                            raise ValueError("invalid_wheel_record")
                        path, checksum, size = row
                        if checksum:
                            target = z.getinfo(path)
                            if target.file_size > 20_000_000:
                                raise ValueError("archive_size_limit")
                            actual = z.read(target)
                            encoded = (
                                base64.urlsafe_b64encode(hashlib.sha256(actual).digest()).decode().rstrip("=")
                            )
                            if checksum != "sha256=" + encoded or size != str(len(actual)):
                                raise ValueError("invalid_wheel_record")
                            # Verified content digests are not credentials; filenames remain fully inspected.
                            sanitized.append(path + ",verified-sha256," + size)
                        elif path == info.filename and not size:
                            sanitized.append(path)
                        else:
                            raise ValueError("invalid_wheel_record")
                    member_data = "\n".join(sanitized).encode()
                visit(name + "!" + info.filename, member_data, depth + 1)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
            total = 0
            for i, info in enumerate(archive):
                if i > 5000:
                    raise ValueError("archive_member_limit")
                if not safe_member(info.name) or info.issym() or info.islnk():
                    raise ValueError("unsafe_archive_member")
                if not info.isfile():
                    continue
                total += info.size
                if total > 100_000_000 or info.size > 20_000_000:
                    raise ValueError("archive_size_limit")
                stream = archive.extractfile(info)
                if stream is not None:
                    visit(name + "!" + info.name, stream.read(), depth + 1)


def audit(root, dictionary=None):
    root = Path(root).resolve()
    findings = []
    counts = {"files": 0, "git_blobs": 0, "git_commits": 0, "archive_members": 0, "binary_assets": 0}
    dictionary = dictionary or {}
    patterns = [re.compile(p, re.I) for p in dictionary.get("patterns", [])]
    terms = [str(v).casefold() for v in dictionary.get("terms", [])] + [
        str(v).replace("\\", "/").casefold() for v in dictionary.get("private_paths", [])
    ]
    secret = [
        re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        re.compile(rb"(?:sk-[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16})"),
        re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})"),
    ]

    def visit(name, data, depth=0):
        suffix = name.lower()
        if suffix.endswith((".whl", ".zip", ".tar.gz", ".tgz")):
            try:
                inspect_archive(data, name, visit, depth)
            except (
                ValueError,
                KeyError,
                OSError,
                RuntimeError,
                csv.Error,
                zipfile.BadZipFile,
                tarfile.TarError,
            ):
                findings.append({"file": name, "check": "invalid_or_unsafe_archive"})
            return
        if suffix.endswith((".png", ".pdf")):
            strings = [x.decode("ascii") for x in re.findall(rb"[\x20-\x7e]{8,}", data)]
            try:
                if suffix.endswith(".png"):
                    from PIL import Image

                    with Image.open(io.BytesIO(data)) as picture:
                        strings.append(json.dumps(picture.info, ensure_ascii=False, default=str))
                else:
                    import pypdfium2 as pdfium

                    with pdfium.PdfDocument(data) as document:
                        strings.append(json.dumps(document.get_metadata_dict(), ensure_ascii=False))
            except Exception:
                findings.append({"file": name, "check": "invalid_document_metadata"})
            clean = "\n".join(strings).replace("\\", "/").casefold()
        else:
            clean = data.decode("utf-8", errors="replace").replace("\\", "/").casefold()
        identifier = name.replace("\\", "/").casefold()
        if any(t and (t in clean or t in identifier) for t in terms) or any(
            p.search(clean) or p.search(identifier) for p in patterns
        ):
            findings.append({"file": name, "check": "content_policy"})
        if any(p.search(data) for p in secret):
            findings.append({"file": name, "check": "credential_pattern"})
        if re.search(rb"[A-Za-z]:[\\/]+Users[\\/]+[^\r\n\x00]+", data, re.I):
            findings.append({"file": name, "check": "personal_path"})
        suffix = name.lower()
        if suffix.endswith((".png", ".pdf")):
            counts["binary_assets"] += 1
            if "/materials/" not in "/" + name and "/images/" not in "/" + name:
                findings.append({"file": name, "check": "binary_provenance"})
        elif (
            suffix.endswith((".pyc", ".exe", ".dll", ".onnx", ".pdiparams", ".db", ".key")) or b"\x00" in data
        ):
            findings.append({"file": name, "check": "unexpected_binary"})
        if depth:
            counts["archive_members"] += 1

    for directory, dirs, files in os.walk(root, followlinks=False):
        bad_dirs = set()
        for d in dirs:
            candidate = Path(directory) / d
            from verisight.util import no_links, ReviewError

            try:
                no_links(candidate)
            except ReviewError:
                bad_dirs.add(d)
                findings.append({"file": candidate.relative_to(root).as_posix(), "check": "link"})
        dirs[:] = [d for d in dirs if d not in EXCLUDE and d not in bad_dirs and not d.endswith(".egg-info")]
        for filename in files:
            p = Path(directory) / filename
            if p.is_symlink():
                findings.append({"file": p.relative_to(root).as_posix(), "check": "link"})
            else:
                visit(p.relative_to(root).as_posix(), p.read_bytes())
                counts["files"] += 1
    if (root / ".git").is_dir():

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=root, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
            )

        for line in git("rev-list", "--objects", "--all").decode().splitlines():
            sha, _, name = line.partition(" ")
            kind = git("cat-file", "-t", sha).decode().strip()
            if kind == "blob":
                visit(name, git("cat-file", "blob", sha))
                counts["git_blobs"] += 1
            elif kind in ("commit", "tag"):
                visit("git-" + kind + "-" + sha, git("cat-file", kind, sha))
                counts["git_commits"] += kind == "commit"
        if git("remote").strip():
            findings.append({"file": "git-config", "check": "remote_configured"})
    return {
        "status": "PASS" if not findings else "FAIL",
        "counts": counts,
        "findings": findings,
        "scope": "Distributable files, nested packages, metadata strings and all reachable Git objects. Private dictionaries are external inputs. Heuristic checks complement maintainer review.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dictionary", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    dictionary = json.loads(args.dictionary.read_text(encoding="utf-8")) if args.dictionary else None
    report = audit(args.root, dictionary)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))
    return report["status"] != "PASS"


if __name__ == "__main__":
    raise SystemExit(main())
