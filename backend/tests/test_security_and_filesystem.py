import pytest

from app.config import settings
from app.security.permissions import (
    WorkspacePermissionError,
    resolve_safe_path,
    validate_command,
)
from app.tools.native.filesystem import list_dir, read_file
from app.tools.registry import get_tools


def test_registry_includes_filesystem_and_security_tools():
    names = [t.name for t in get_tools()]
    for expected in ("list_dir", "read_file", "search_files", "write_file", "edit_file", "run_command"):
        assert expected in names


def test_resolve_safe_path_blocks_escape_and_sensitive_files(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "WORKSPACE_ROOT", str(tmp_path))
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=1", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("", encoding="utf-8")

    # Allowed inside workspace
    assert resolve_safe_path("notes.txt") == (tmp_path / "notes.txt").resolve()

    # Blocked escapes & secrets
    for bad in ("../outside.txt", "/etc/passwd", ".env", ".env.prod", ".git/config", "certs/server.pem", ".browser_profile"):
        with pytest.raises(WorkspacePermissionError):
            resolve_safe_path(bad)


def test_resolve_safe_path_blocks_symlink_escape(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    outside = tmp_path / "outside.txt"
    workspace.mkdir()
    outside.write_text("secret", encoding="utf-8")
    link = workspace / "leak.txt"
    link.symlink_to(outside)

    monkeypatch.setattr(settings, "WORKSPACE_ROOT", str(workspace))
    with pytest.raises(WorkspacePermissionError):
        resolve_safe_path("leak.txt")


def test_validate_command_allowlist_and_blocks():
    assert validate_command("ls -la") == ["ls", "-la"]
    assert validate_command("git status") == ["git", "status"]
    assert validate_command("pytest backend/tests/ -v") == ["pytest", "backend/tests/", "-v"]

    for dangerous in (
        "rm -rf /",
        "sudo ls",
        "ls; whoami",
        "ls && pwd",
        "ls | grep foo",
        "echo $(whoami)",
        "python -c 'import os'",
        "git push origin main",
        "cat ../../etc/passwd",
    ):
        with pytest.raises(WorkspacePermissionError):
            validate_command(dangerous)


@pytest.mark.asyncio
async def test_filesystem_read_and_list_respect_jail(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "WORKSPACE_ROOT", str(tmp_path))
    (tmp_path / "hello.txt").write_text("line1\nline2\n", encoding="utf-8")
    (tmp_path / ".env").write_text("API_KEY=secret", encoding="utf-8")

    listing = await list_dir.ainvoke({"path": "."})
    assert "hello.txt" in listing
    assert ".env" not in listing

    content = await read_file.ainvoke({"path": "hello.txt"})
    assert "1: line1" in content

    blocked = await read_file.ainvoke({"path": ".env"})
    assert "Access denied" in blocked
