from pathlib import Path

import pytest

from wanimo_core.runtime import MemoryStore, TaskStore, ToolPolicy


def test_memory_is_persistent_and_scoped(tmp_path: Path):
    db = tmp_path / "state" / "wanimo.sqlite3"
    store = MemoryStore(db)
    saved = store.put("user-a", "Prefers Python examples", {"kind": "preference"})
    assert store.search("user-a", "Python")[0].id == saved.id
    assert store.search("user-b", "Python") == []
    reopened = MemoryStore(db)
    assert reopened.search("user-a", "examples")[0].content == "Prefers Python examples"


def test_memory_rejects_cross_scope_id_reuse(tmp_path: Path):
    store = MemoryStore(tmp_path / "memory.db")
    saved = store.put("a", "private note", memory_id="fixed")
    with pytest.raises(ValueError):
        store.put("b", "different note", memory_id=saved.id)


def test_task_can_pause_and_resume_from_checkpoint(tmp_path: Path):
    store = TaskStore(tmp_path / "tasks.db")
    task = store.create("project-1", "Fix failing tests")
    task = store.transition(task.scope, task.id, "planning", plan=[{"step": "inspect"}])
    task = store.transition(task.scope, task.id, "running", checkpoint={"completed": ["inspect"]})
    task = store.transition(task.scope, task.id, "paused")
    task = store.transition(task.scope, task.id, "queued")
    assert task.state == "queued"
    assert task.checkpoint == {"completed": ["inspect"]}
    assert task.attempts == 1


def test_task_rejects_invalid_state_transition(tmp_path: Path):
    store = TaskStore(tmp_path / "tasks.db")
    task = store.create("project-1", "Ship release")
    with pytest.raises(ValueError):
        store.transition(task.scope, task.id, "succeeded")


def test_tool_policy_requires_approval_for_mutations():
    policy = ToolPolicy()
    assert policy.decision("read_file") == "allow"
    assert policy.decision("run_tests") == "allow"
    assert policy.decision("write_file") == "require_approval"
    assert policy.decision("deploy") == "require_approval"
    assert policy.decision("unknown") == "deny"



def test_task_can_update_checkpoint_while_running(tmp_path: Path):
    store = TaskStore(tmp_path / "tasks.db")
    task = store.create("project-2", "Inspect and test")
    task = store.transition(task.scope, task.id, "planning")
    task = store.transition(task.scope, task.id, "waiting_approval")
    task = store.transition(task.scope, task.id, "running")
    task = store.transition(task.scope, task.id, "running",
                            checkpoint={"completed_steps": 1})
    assert task.state == "running"
    assert task.checkpoint == {"completed_steps": 1}
