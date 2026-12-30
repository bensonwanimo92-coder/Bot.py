"""Durable memory, resumable task state, and approval-gated tool policy.

This module deliberately does not execute model-generated shell commands. It
provides persistence and policy primitives for a separate isolated tool runner.
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


TASK_STATES = {
    "queued", "planning", "waiting_approval", "running", "paused",
    "succeeded", "failed", "cancelled",
}
ALLOWED_TRANSITIONS = {
    "queued": {"planning", "cancelled"},
    "planning": {"waiting_approval", "running", "paused", "failed", "cancelled"},
    "waiting_approval": {"running", "paused", "cancelled"},
    "running": {"running", "paused", "succeeded", "failed", "waiting_approval", "cancelled"},
    "paused": {"queued", "cancelled"},
    "succeeded": set(), "failed": {"queued"}, "cancelled": set(),
}


@dataclass(frozen=True)
class Memory:
    id: str
    scope: str
    content: str
    metadata: dict[str, Any]
    created_at: float
    updated_at: float


class MemoryStore:
    """Small durable SQLite memory store; scope separates users/projects."""

    def __init__(self, database: str | Path):
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, content TEXT NOT NULL,
                metadata TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS memories_scope_updated ON memories(scope, updated_at DESC)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def put(self, scope: str, content: str, metadata: dict[str, Any] | None = None,
            memory_id: str | None = None) -> Memory:
        if not scope.strip() or not content.strip():
            raise ValueError("scope and content must be non-empty")
        now, key = time.time(), memory_id or str(uuid.uuid4())
        safe_metadata = metadata or {}
        encoded = json.dumps(safe_metadata, ensure_ascii=False, sort_keys=True)
        with self._connect() as db:
            existing = db.execute("SELECT created_at FROM memories WHERE id=? AND scope=?", (key, scope)).fetchone()
            created = existing["created_at"] if existing else now
            db.execute("""INSERT INTO memories(id,scope,content,metadata,created_at,updated_at)
                VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                content=excluded.content, metadata=excluded.metadata, updated_at=excluded.updated_at
                WHERE memories.scope=excluded.scope""", (key, scope, content, encoded, created, now))
            row = db.execute("SELECT * FROM memories WHERE id=? AND scope=?", (key, scope)).fetchone()
            if row is None:
                raise ValueError("memory id already belongs to another scope")
        return self._decode(row)

    def search(self, scope: str, query: str, limit: int = 10) -> list[Memory]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        # Safe baseline lexical retrieval. A vector index can be added without
        # changing the storage contract when an embedding runtime is selected.
        terms = [part.strip().lower() for part in query.split() if part.strip()]
        with self._connect() as db:
            rows = db.execute("SELECT * FROM memories WHERE scope=? ORDER BY updated_at DESC LIMIT 500", (scope,)).fetchall()
        if not terms:
            return [self._decode(row) for row in rows[:limit]]
        ranked = []
        for row in rows:
            haystack = (row["content"] + " " + row["metadata"]).lower()
            score = sum(haystack.count(term) for term in terms)
            if score:
                ranked.append((score, row["updated_at"], row))
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [self._decode(item[2]) for item in ranked[:limit]]

    @staticmethod
    def _decode(row: sqlite3.Row) -> Memory:
        return Memory(row["id"], row["scope"], row["content"], json.loads(row["metadata"]),
                      row["created_at"], row["updated_at"])


@dataclass(frozen=True)
class Task:
    id: str
    scope: str
    goal: str
    state: str
    plan: list[dict[str, Any]]
    checkpoint: dict[str, Any]
    attempts: int
    created_at: float
    updated_at: float


class TaskStore:
    """Persistent, resumable task ledger with explicit state transitions."""

    def __init__(self, database: str | Path, max_attempts: int = 5):
        self.database, self.max_attempts = str(database), max_attempts
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, goal TEXT NOT NULL,
                state TEXT NOT NULL, plan TEXT NOT NULL, checkpoint TEXT NOT NULL,
                attempts INTEGER NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS tasks_scope_state ON tasks(scope,state,updated_at)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def create(self, scope: str, goal: str) -> Task:
        if not scope.strip() or not goal.strip():
            raise ValueError("scope and goal must be non-empty")
        now, key = time.time(), str(uuid.uuid4())
        with self._connect() as db:
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?)",
                       (key, scope, goal, "queued", "[]", "{}", 0, now, now))
            row = db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone()
        return self._decode(row)

    def get(self, scope: str, task_id: str) -> Task | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=? AND scope=?", (task_id, scope)).fetchone()
        return self._decode(row) if row else None

    def transition(self, scope: str, task_id: str, new_state: str,
                   plan: Iterable[dict[str, Any]] | None = None,
                   checkpoint: dict[str, Any] | None = None) -> Task:
        if new_state not in TASK_STATES:
            raise ValueError("unknown task state")
        with self._connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=? AND scope=?", (task_id, scope)).fetchone()
            if row is None:
                raise KeyError("task not found")
            if new_state not in ALLOWED_TRANSITIONS[row["state"]]:
                raise ValueError(f"invalid task transition: {row['state']} -> {new_state}")
            attempts = row["attempts"] + (1 if new_state == "running" else 0)
            if attempts > self.max_attempts:
                raise ValueError("task retry limit reached")
            db.execute("""UPDATE tasks SET state=?, plan=?, checkpoint=?, attempts=?, updated_at=?
                WHERE id=? AND scope=?""", (
                new_state,
                json.dumps(list(plan) if plan is not None else json.loads(row["plan"]), ensure_ascii=False),
                json.dumps(checkpoint if checkpoint is not None else json.loads(row["checkpoint"]), ensure_ascii=False),
                attempts, time.time(), task_id, scope))
            updated = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return self._decode(updated)

    @staticmethod
    def _decode(row: sqlite3.Row) -> Task:
        return Task(row["id"], row["scope"], row["goal"], row["state"],
                    json.loads(row["plan"]), json.loads(row["checkpoint"]),
                    row["attempts"], row["created_at"], row["updated_at"])


class ToolPolicy:
    """Allow safe read/test actions; require explicit approval for mutations."""
    SAFE_TOOLS = frozenset({"read_file", "list_files", "search_code", "run_tests", "lint", "typecheck"})
    APPROVAL_TOOLS = frozenset({"write_file", "delete_file", "git_commit", "git_push", "deploy", "run_shell"})

    def decision(self, tool_name: str, approved: bool = False) -> str:
        if tool_name in self.SAFE_TOOLS:
            return "allow"
        if tool_name in self.APPROVAL_TOOLS:
            return "allow" if approved else "require_approval"
        return "deny"
