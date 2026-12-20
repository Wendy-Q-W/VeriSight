"""SQLite persistence, content addressing, immutable candidates and tested activation."""

import json
from pathlib import Path
import sqlite3
import threading
import time

from verisight.compiler import load
from verisight.util import ReviewError, atomic_write, canonical, digest, file_hash, identifier, no_links

MIGRATION = """
CREATE TABLE IF NOT EXISTS meta (schema_version INTEGER NOT NULL);
INSERT INTO meta SELECT 1 WHERE NOT EXISTS(SELECT 1 FROM meta);
CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, request_hash TEXT NOT NULL,
 request TEXT NOT NULL, status TEXT NOT NULL, result TEXT, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS generations (id TEXT PRIMARY KEY, generation INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS task_events (seq INTEGER PRIMARY KEY, id TEXT NOT NULL, status TEXT NOT NULL,
 result TEXT, changed REAL NOT NULL);
CREATE TABLE IF NOT EXISTS feedback (seq INTEGER PRIMARY KEY, task_id TEXT NOT NULL,
 classification TEXT NOT NULL, note TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS active (ruleset TEXT PRIMARY KEY, version TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activation_history (seq INTEGER PRIMARY KEY, ruleset TEXT NOT NULL,
 version TEXT NOT NULL, previous TEXT, changed REAL NOT NULL);
CREATE TABLE IF NOT EXISTS regressions (ruleset TEXT, version TEXT, artifact TEXT, suite TEXT,
 threshold REAL, score REAL, report TEXT, PRIMARY KEY(ruleset, version));
"""


class Store:
    def __init__(self, root: Path):
        self.root = no_links(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.artifacts = self.root / "artifacts"
        no_links(self.artifacts).mkdir(exist_ok=True)
        for folder in ("blobs", "inputs"):
            no_links(self.root / folder).mkdir(exist_ok=True)
        self.lock = threading.RLock()
        no_links(self.root / "state.db")
        with self.connect() as db:
            db.executescript(MIGRATION)
            if db.execute("SELECT schema_version FROM meta").fetchone()[0] != 1:
                raise ReviewError("unsupported_database_version")
            for row in db.execute("SELECT id FROM tasks WHERE status IN ('queued','running')").fetchall():
                db.execute(
                    "INSERT INTO task_events(id,status,changed) VALUES(?,?,?)",
                    (row[0], "interrupted", time.time()),
                )
            db.execute("UPDATE tasks SET status='interrupted' WHERE status IN ('queued','running')")

    def connect(self):
        no_links(self.root / "state.db")
        db = sqlite3.connect(self.root / "state.db", timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def put_file(self, data: bytes):
        if not data or len(data) > 10_000_000:
            raise ReviewError("upload_size_limit")
        sha = file_hash(data)
        path = self.root / "blobs" / sha
        if path.exists():
            if file_hash(no_links(path).read_bytes()) != sha:
                raise ReviewError("blob_corruption")
        else:
            atomic_write(path, data)
        return sha

    def reserve(self, task: dict):
        tid = identifier(task["task_id"])
        with self.lock, self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
            sha = digest(task)
            if row:
                if row["request_hash"] != sha:
                    raise ReviewError("idempotency_conflict")
                return False
            count = db.execute("SELECT COUNT(*) FROM tasks WHERE status IN ('queued','running')").fetchone()[
                0
            ]
            if count >= 4:
                raise ReviewError("audit_queue_full")
            db.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?)",
                (tid, sha, canonical(task).decode(), "queued", None, time.time()),
            )
            db.execute("INSERT INTO generations VALUES(?,0)", (tid,))
            db.execute(
                "INSERT INTO task_events(id,status,changed) VALUES(?,?,?)", (tid, "queued", time.time())
            )
        return True

    def task(self, tid):
        identifier(tid)
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
        if row is None:
            raise ReviewError("task_not_found")
        return {
            "task_id": tid,
            "status": row["status"],
            "result": json.loads(row["result"]) if row["result"] else None,
        }

    def request(self, tid):
        with self.connect() as db:
            row = db.execute("SELECT request FROM tasks WHERE id=?", (identifier(tid),)).fetchone()
        if row is None:
            raise ReviewError("task_not_found")
        return json.loads(row[0])

    def generation(self, tid):
        with self.connect() as db:
            row = db.execute("SELECT generation FROM generations WHERE id=?", (tid,)).fetchone()
        return row[0] if row else 0

    def transition(self, tid, status, result=None, expected=None, generation=None):
        with self.lock, self.connect() as db:
            row = db.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()
            gen = db.execute("SELECT generation FROM generations WHERE id=?", (tid,)).fetchone()
            current = gen[0] if gen else 0
            if (
                not row
                or (expected is not None and row[0] not in expected)
                or (generation is not None and generation != current)
            ):
                return False
            if status in ("queued", "cancelled"):
                db.execute("INSERT OR REPLACE INTO generations VALUES(?,?)", (tid, current + 1))
            serialized = canonical(result).decode() if result else None
            db.execute("UPDATE tasks SET status=?,result=? WHERE id=?", (status, serialized, tid))
            db.execute(
                "INSERT INTO task_events(id,status,result,changed) VALUES(?,?,?,?)",
                (tid, status, serialized, time.time()),
            )
            return True

    def events(self, tid):
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT seq,status,result,changed FROM task_events WHERE id=? ORDER BY seq", (tid,)
                )
            ]

    def list_tasks(self):
        with self.connect() as db:
            return [
                dict(x)
                for x in db.execute("SELECT id as task_id,status,created FROM tasks ORDER BY created DESC")
            ]

    def delete(self, tid):
        with self.lock, self.connect() as db:
            row = db.execute("SELECT status FROM tasks WHERE id=?", (identifier(tid),)).fetchone()
            if row and row[0] in ("queued", "running"):
                raise ReviewError("cancel_task_before_delete")
            db.execute("DELETE FROM tasks WHERE id=?", (tid,))
            db.execute("DELETE FROM task_events WHERE id=?", (tid,))
            db.execute("DELETE FROM generations WHERE id=?", (tid,))
            db.execute("DELETE FROM feedback WHERE task_id=?", (tid,))
        self.garbage_collect()

    def garbage_collect(self):
        with self.lock, self.connect() as db:
            used: set[str] = set()
            for row in db.execute("SELECT request FROM tasks"):
                used.update(m["path"].split("/")[-2] for m in json.loads(row[0]).get("materials", []))
            for p in (self.root / "blobs").glob("*"):
                no_links(p)
                if p.name not in used:
                    p.unlink()
            for folder in (self.root / "inputs").glob("*"):
                no_links(folder)
                if folder.name not in used and folder.is_dir():
                    for p in folder.iterdir():
                        no_links(p).unlink()
                    folder.rmdir()

    def prune(self, days: int):
        if days < 0:
            raise ReviewError("invalid_retention_days")
        with self.connect() as db:
            ids = [
                x[0]
                for x in db.execute(
                    "SELECT id FROM tasks WHERE created<? AND status NOT IN ('queued','running')",
                    (time.time() - days * 86400,),
                )
            ]
        for tid in ids:
            self.delete(tid)
        return len(ids)

    def active(self, ruleset):
        with self.connect() as db:
            row = db.execute("SELECT version FROM active WHERE ruleset=?", (ruleset,)).fetchone()
        return row[0] if row else None

    def regression(self, ruleset, version, tasks: list, threshold: float, baseline_version=None):
        from verisight.audit import AuditService

        if not tasks or len(tasks) > 200 or not 0 <= threshold <= 1:
            raise ReviewError("invalid_regression_suite")
        artifact = load(self.artifacts, ruleset, version)
        service = AuditService(self.artifacts, self.root)
        baseline = load(self.artifacts, ruleset, baseline_version) if baseline_version else None
        rows = []
        for case in tasks:
            if set(case) != {"task", "expected"} or case["expected"] not in ("pass", "reject", "ambiguous"):
                raise ReviewError("invalid_regression_case")
            task = {**case["task"], "rule_set_id": ruleset, "version": version}
            result = service.run(task)
            before = service.run({**task, "version": baseline_version}) if baseline else None
            rows.append(
                {
                    "baseline_label": before["label"] if before else None,
                    "baseline_correct": (
                        before["execution_status"] == "completed" and before["label"] == case["expected"]
                    )
                    if before
                    else None,
                    "task_id": task["task_id"],
                    "actual": result["label"],
                    "expected": case["expected"],
                    "execution_status": result["execution_status"],
                    "matched": result["execution_status"] == "completed"
                    and result["label"] == case["expected"],
                }
            )
        score = sum(x["matched"] for x in rows) / len(rows)
        report = {
            "cases": rows,
            "baseline_version": baseline_version,
            "baseline_artifact_sha256": baseline["artifact_sha256"] if baseline else None,
            "differences": {
                "fixed": sum(r["baseline_correct"] is False and r["matched"] for r in rows)
                if baseline
                else None,
                "introduced_errors": sum(r["baseline_correct"] is True and not r["matched"] for r in rows)
                if baseline
                else None,
                "unchanged": sum(r["baseline_label"] == r["actual"] for r in rows) if baseline else None,
            },
            "score": score,
            "threshold": threshold,
            "passed": score >= threshold and all(x["execution_status"] == "completed" for x in rows),
            "suite_sha256": digest(tasks),
            "artifact_sha256": artifact["artifact_sha256"],
        }
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO regressions VALUES(?,?,?,?,?,?,?)",
                (
                    ruleset,
                    version,
                    artifact["artifact_sha256"],
                    digest(tasks),
                    threshold,
                    score,
                    canonical(report).decode(),
                ),
            )
        return report

    def activate(self, ruleset, version):
        artifact = load(self.artifacts, ruleset, version)
        with self.lock, self.connect() as db:
            proof = db.execute(
                "SELECT report,artifact FROM regressions WHERE ruleset=? AND version=?", (ruleset, version)
            ).fetchone()
            if (
                not proof
                or proof["artifact"] != artifact["artifact_sha256"]
                or not json.loads(proof["report"])["passed"]
            ):
                raise ReviewError("passing_regression_required")
            row = db.execute("SELECT version FROM active WHERE ruleset=?", (ruleset,)).fetchone()
            previous = row[0] if row else None
            db.execute("INSERT OR REPLACE INTO active VALUES(?,?)", (ruleset, version))
            db.execute(
                "INSERT INTO activation_history(ruleset,version,previous,changed) VALUES(?,?,?,?)",
                (ruleset, version, previous, time.time()),
            )
        return {"active": version, "previous": previous}

    def rollback(self, ruleset):
        current = self.active(ruleset)
        with self.connect() as db:
            row = db.execute(
                "SELECT previous FROM activation_history WHERE ruleset=? AND version=? ORDER BY seq DESC LIMIT 1",
                (ruleset, current),
            ).fetchone()
        if not row or not row[0]:
            raise ReviewError("no_previous_version")
        return self.activate(ruleset, row[0])

    def add_feedback(self, tid, classification, note=""):
        self.task(tid)
        if (
            classification not in ("accepted", "rejected", "needs_clarification")
            or not isinstance(note, str)
            or len(note) > 2000
        ):
            raise ReviewError("invalid_feedback")
        with self.connect() as db:
            db.execute(
                "INSERT INTO feedback(task_id,classification,note,created) VALUES(?,?,?,?)",
                (tid, classification, note, time.time()),
            )
        return self.feedback(tid)

    def feedback(self, tid):
        self.task(tid)
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT seq,classification,note,created FROM feedback WHERE task_id=? ORDER BY seq",
                    (tid,),
                )
            ]
