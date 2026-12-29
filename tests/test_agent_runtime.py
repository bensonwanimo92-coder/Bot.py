from pathlib import Path
import pytest

from agent.runtime import TaskAgent, Workspace


def test_workspace_rejects_path_escape(tmp_path):
    ws = Workspace(tmp_path / "project")
    with pytest.raises(ValueError):
        ws.resolve("../outside.txt")


def test_workspace_write_requires_approval(tmp_path):
    ws = Workspace(tmp_path)
    with pytest.raises(PermissionError):
        ws.write("src/main.py", "print('hi')")
    ws.write("src/main.py", "print('hi')", approved=True)
    assert ws.read("src/main.py") == "print('hi')"


def test_task_plan_identifies_build_and_test_work(tmp_path):
    agent = TaskAgent(Workspace(tmp_path))
    plan = agent.plan("Build a small app and run tests")
    assert plan.needs_files
    assert plan.needs_execution
    assert "Prepare a minimal, reviewable file patch" in plan.steps


def test_sensitive_actions_stop_for_approval(tmp_path):
    result = TaskAgent(Workspace(tmp_path)).handle("Deploy this project")
    assert result.status == "approval_required"
    assert result.requires_approval


def test_unknown_commands_are_rejected(tmp_path):
    agent = TaskAgent(Workspace(tmp_path))
    with pytest.raises(ValueError):
        agent.run_check("shell", approved=True)


def test_commands_require_approval(tmp_path):
    agent = TaskAgent(Workspace(tmp_path))
    with pytest.raises(PermissionError):
        agent.run_check("syntax")
