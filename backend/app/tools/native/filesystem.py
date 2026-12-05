import asyncio
import os
import subprocess
from pathlib import Path
from typing import Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from app.security.approval import require_approval
from app.security.audit import audit_log
from app.security.permissions import (
    WorkspacePermissionError,
    build_sandboxed_args,
    get_workspace_root,
    resolve_safe_path,
    validate_command,
)
from app.tools.native.pii import resolve_tool_text

_SKIP_DIRS = {".git", "venv", ".venv", "node_modules", "__pycache__", ".browser_profile"}
_MAX_OUTPUT_CHARS = 8000


def _thread_id(config: Optional[RunnableConfig]) -> Optional[str]:
    if not config:
        return None
    return config.get("configurable", {}).get("thread_id")


@tool
async def list_dir(path: str = ".", config: RunnableConfig = None) -> str:
    """
    List files and directories inside the workspace.
    Automatically jailed to WORKSPACE_ROOT; sensitive paths (.env, .git) are hidden/blocked.
    """
    tid = _thread_id(config)
    resolved_input = resolve_tool_text(path, config)
    try:
        target = resolve_safe_path(resolved_input)
    except WorkspacePermissionError as exc:
        audit_log("list_dir", str(exc), allowed=False, thread_id=tid)
        return str(exc)

    if not target.exists():
        return f"Path does not exist: {resolved_input}"
    if not target.is_dir():
        return f"Not a directory: {resolved_input}"

    entries = []
    for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if item.name in _SKIP_DIRS or item.name.startswith(".env"):
            continue
        suffix = "/" if item.is_dir() else f" ({item.stat().st_size} bytes)"
        entries.append(f"{item.name}{suffix}")

    audit_log("list_dir", str(target), allowed=True, thread_id=tid)
    if not entries:
        return f"Directory '{resolved_input}' is empty."
    return "\n".join(entries[:200])


@tool
async def read_file(
    path: str,
    start_line: int = 1,
    end_line: int = 200,
    config: RunnableConfig = None,
) -> str:
    """
    Read lines from a text file inside the workspace (jailed to WORKSPACE_ROOT).
    Blocks sensitive files like .env, .git, and private keys.
    """
    tid = _thread_id(config)
    resolved_input = resolve_tool_text(path, config)
    try:
        target = resolve_safe_path(resolved_input)
    except WorkspacePermissionError as exc:
        audit_log("read_file", str(exc), allowed=False, thread_id=tid)
        return str(exc)

    if not target.exists() or not target.is_file():
        return f"File not found: {resolved_input}"

    start = max(1, start_line)
    end = max(start, min(end_line, start + 400))

    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as exc:
        return f"Failed to read '{resolved_input}': {exc}"

    slice_lines = lines[start - 1 : end]
    numbered = [f"{idx}: {line}" for idx, line in enumerate(slice_lines, start=start)]
    output = "\n".join(numbered)
    if len(output) > _MAX_OUTPUT_CHARS:
        output = output[:_MAX_OUTPUT_CHARS] + "\n...[Truncated]"

    audit_log("read_file", f"{target} ({start}-{end})", allowed=True, thread_id=tid)
    return output or "(empty file)"


@tool
async def search_files(
    query: str,
    path: str = ".",
    config: RunnableConfig = None,
) -> str:
    """
    Search for a text substring across files inside the workspace (case-insensitive).
    """
    tid = _thread_id(config)
    resolved_query = resolve_tool_text(query, config).strip()
    resolved_path = resolve_tool_text(path, config)
    if not resolved_query:
        return "Search query cannot be empty."

    try:
        target = resolve_safe_path(resolved_path)
    except WorkspacePermissionError as exc:
        audit_log("search_files", str(exc), allowed=False, thread_id=tid)
        return str(exc)

    if not target.exists():
        return f"Path not found: {resolved_path}"

    root = get_workspace_root()
    q_lower = resolved_query.lower()
    matches: list[str] = []

    def _scan() -> list[str]:
        found: list[str] = []
        walk_root = [target] if target.is_file() else None
        if walk_root:
            files_iter = walk_root
        else:
            files_iter = []
            for dirpath, dirnames, filenames in os.walk(target):
                dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
                for fname in filenames:
                    if fname.startswith(".env"):
                        continue
                    files_iter.append(Path(dirpath) / fname)

        for fpath in files_iter:
            try:
                if fpath.stat().st_size > 512_000:
                    continue
                text = fpath.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for lineno, line in enumerate(text.splitlines(), start=1):
                if q_lower in line.lower():
                    rel = fpath.relative_to(root)
                    found.append(f"{rel}:{lineno}: {line.strip()[:160]}")
                    if len(found) >= 50:
                        return found
        return found

    matches = await asyncio.to_thread(_scan)
    audit_log("search_files", f"query={resolved_query!r} hits={len(matches)}", allowed=True, thread_id=tid)
    if not matches:
        return f"No matches found for '{resolved_query}'."
    return "\n".join(matches)


@tool
async def write_file(
    path: str,
    content: str,
    config: RunnableConfig = None,
) -> str:
    """
    Create or overwrite a file inside the workspace. Requires user approval.
    """
    tid = _thread_id(config)
    resolved_input = resolve_tool_text(path, config)
    try:
        target = resolve_safe_path(resolved_input)
    except WorkspacePermissionError as exc:
        audit_log("write_file", str(exc), allowed=False, thread_id=tid)
        return str(exc)

    approved = require_approval(
        action="write_file",
        summary=f"Write {len(content)} chars to {resolved_input}",
        details={"path": str(target), "preview": content[:400]},
    )
    if not approved:
        audit_log("write_file", f"Rejected by user: {target}", allowed=False, thread_id=tid)
        return f"Action rejected by user: write_file({resolved_input})."

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    audit_log("write_file", f"Wrote {len(content)} chars to {target}", allowed=True, thread_id=tid)
    return f"Successfully wrote {len(content)} characters to {resolved_input}."


@tool
async def edit_file(
    path: str,
    target_text: str,
    replacement: str,
    config: RunnableConfig = None,
) -> str:
    """
    Replace an exact text snippet inside an existing workspace file. Requires user approval.
    """
    tid = _thread_id(config)
    resolved_input = resolve_tool_text(path, config)
    try:
        target = resolve_safe_path(resolved_input)
    except WorkspacePermissionError as exc:
        audit_log("edit_file", str(exc), allowed=False, thread_id=tid)
        return str(exc)

    if not target.exists() or not target.is_file():
        return f"File not found: {resolved_input}"

    current = target.read_text(encoding="utf-8", errors="replace")
    if target_text not in current:
        return f"Target text not found in {resolved_input}."

    approved = require_approval(
        action="edit_file",
        summary=f"Edit {resolved_input}",
        details={
            "path": str(target),
            "target_preview": target_text[:250],
            "replacement_preview": replacement[:250],
        },
    )
    if not approved:
        audit_log("edit_file", f"Rejected by user: {target}", allowed=False, thread_id=tid)
        return f"Action rejected by user: edit_file({resolved_input})."

    updated = current.replace(target_text, replacement, 1)
    target.write_text(updated, encoding="utf-8")
    audit_log("edit_file", f"Edited {target}", allowed=True, thread_id=tid)
    return f"Successfully edited {resolved_input}."


@tool
async def run_command(
    command: str,
    config: RunnableConfig = None,
) -> str:
    """
    Execute a safe, allowlisted command inside WORKSPACE_ROOT (shell=False, optional macOS sandbox-exec).
    Requires user approval.
    """
    tid = _thread_id(config)
    resolved_cmd = resolve_tool_text(command, config).strip()
    try:
        tokens = validate_command(resolved_cmd)
    except WorkspacePermissionError as exc:
        audit_log("run_command", f"Blocked '{resolved_cmd}': {exc}", allowed=False, thread_id=tid)
        return str(exc)

    approved = require_approval(
        action="run_command",
        summary=f"Run command: {resolved_cmd}",
        details={"command": resolved_cmd, "tokens": tokens},
    )
    if not approved:
        audit_log("run_command", f"Rejected by user: {resolved_cmd}", allowed=False, thread_id=tid)
        return f"Action rejected by user: run_command({resolved_cmd})."

    root = get_workspace_root()
    exec_args = build_sandboxed_args(tokens, root)

    def _exec() -> subprocess.CompletedProcess:
        return subprocess.run(
            exec_args,
            cwd=root,
            shell=False,
            capture_output=True,
            text=True,
            timeout=20,
        )

    try:
        proc = await asyncio.to_thread(_exec)
    except subprocess.TimeoutExpired:
        audit_log("run_command", f"Timeout: {resolved_cmd}", allowed=True, thread_id=tid)
        return f"Command timed out after 20s: {resolved_cmd}"
    except Exception as exc:
        return f"Command execution failed: {exc}"

    audit_log("run_command", f"Executed '{resolved_cmd}' rc={proc.returncode}", allowed=True, thread_id=tid)
    combined = (proc.stdout or "") + (f"\n[stderr]\n{proc.stderr}" if proc.stderr else "")
    combined = combined.strip() or "(no output)"
    if len(combined) > _MAX_OUTPUT_CHARS:
        combined = combined[:_MAX_OUTPUT_CHARS] + "\n...[Truncated]"
    return f"Exit code: {proc.returncode}\n{combined}"
