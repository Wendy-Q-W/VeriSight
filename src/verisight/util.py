"""Bounded serialization and paths used by every adapter."""

import hashlib
import json
import os
import re
import stat
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


class ReviewError(ValueError):
    pass


def canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def no_links(path: Path) -> Path:
    for item in (path, *path.parents):
        if item.is_symlink():
            raise ReviewError("symlink_forbidden")
        if sys.platform == "win32":
            try:
                attributes = item.lstat().st_file_attributes
            except FileNotFoundError:
                continue
            if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ReviewError("symlink_forbidden")
    return path


def safe_path(root: Path, relative: str) -> Path:
    if not relative or "\\" in relative or ":" in relative or Path(relative).is_absolute():
        raise ReviewError("unsafe_path")
    if any(x in ("..", "") for x in relative.split("/")):
        raise ReviewError("unsafe_path")
    for segment in relative.split("/"):
        if segment.endswith((".", " ")) or segment.split(".")[0].upper() in {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *("COM" + str(i) for i in range(1, 10)),
            *("LPT" + str(i) for i in range(1, 10)),
        }:
            raise ReviewError("unsafe_path")
    target = no_links(root / relative).resolve()
    if not target.is_relative_to(no_links(root).resolve()):
        raise ReviewError("unsafe_path")
    return target


def identifier(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", value) or value in (".", ".."):
        raise ReviewError("invalid_identifier")
    return value


def read_json(path: Path, limit: int = 2_000_000):
    no_links(path)
    if path.stat().st_size > limit:
        raise ReviewError("json_too_large")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ReviewError("duplicate_json_key")
            result[key] = value
        return result

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ReviewError("nonfinite_json")),
    )


def write_json(path: Path, value: Any):
    atomic_write(path, canonical(value))


def atomic_write(path: Path, data: bytes):
    no_links(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".write-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def immutable_json(path: Path, value: Any):
    no_links(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".immutable-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(name, path)
        except FileExistsError:
            raise ReviewError("immutable_version_conflict") from None
    finally:
        os.unlink(name)


def stop_process_tree(process):
    """Terminate the owned worker and descendants, including Windows venv launchers."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=10)


def run_bounded(command, *, input, timeout, **kwargs):
    """Like subprocess.run, with an owned session and descendant cleanup on timeout."""
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, start_new_session=(os.name != "nt"), **kwargs
    ) as process:
        try:
            stdout, stderr = process.communicate(input=input, timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_process_tree(process)
            process.communicate(timeout=5)
            raise
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
