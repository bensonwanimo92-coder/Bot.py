import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wanimo_core.tools import ToolError, WorkspaceTools


def test_workspace_tools_list_read_and_search(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
    tools = WorkspaceTools(tmp_path)
    assert tools.list_files() == ["src/"]
    assert tools.read_file("src/main.py")["content"].startswith("def greet")
    matches = tools.search_code("hello")
    assert matches[0]["path"] == "src/main.py"
    assert matches[0]["line"] == 2


def test_workspace_tools_reject_path_traversal(tmp_path: Path):
    tools = WorkspaceTools(tmp_path)
    with pytest.raises(ToolError, match="escapes workspace"):
        tools.read_file("../secret.txt")


def test_workspace_tools_reject_symlinks(tmp_path: Path):
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (tmp_path / "link.txt").symlink_to(outside)
    tools = WorkspaceTools(tmp_path)
    with pytest.raises(ToolError, match="symlinks"):
        tools.read_file("link.txt")


def test_workspace_tools_only_runs_allowlisted_tests(tmp_path: Path):
    (tmp_path / "test_sample.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    tools = WorkspaceTools(tmp_path, timeout=15)
    result = tools.run_tests("pytest")
    assert result["passed"] is True
    with pytest.raises(ToolError, match="not allow-listed"):
        tools.run_tests("echo")
