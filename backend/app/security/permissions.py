import fnmatch
import os
import shlex
import sys
from pathlib import Path

from app.config import settings


class WorkspacePermissionError(ValueError):
    """Raised when a requested path or command violates workspace security policy."""


_BLOCKED_NAMES = {
    ".env",
    ".git",
    ".browser_profile",
}

_BLOCKED_PATTERNS = (
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "id_rsa*",
    "id_ed25519*",
)

_SHELL_OPERATORS = {"|", "||", "&&", ";", ">", ">>", "<", "<<", "&"}

_ALLOWED_COMMANDS = {
    "ls",
    "pwd",
    "head",
    "tail",
    "wc",
    "find",
    "grep",
    "rg",
    "which",
    "git",
    "pytest",
    "python",
    "python3",
    "npm",
}

_ALLOWED_GIT_SUBCOMMANDS = {"status", "diff", "log", "branch", "show", "ls-files"}
_ALLOWED_NPM_SUBCOMMANDS = {"test", "run"}
_ALLOWED_NPM_RUN_SCRIPTS = {"build", "lint", "test"}


def get_workspace_root() -> Path:
    """Returns the canonicalized workspace root directory, creating it if needed."""
    root = Path(settings.WORKSPACE_ROOT).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _is_sensitive_name(name: str) -> bool:
    if name in _BLOCKED_NAMES:
        return True
    return any(fnmatch.fnmatch(name, pat) for pat in _BLOCKED_PATTERNS)


def resolve_safe_path(user_path: str = ".") -> Path:
    """
    Resolves a user/LLM-provided path strictly inside WORKSPACE_ROOT.
    Follows symlinks via .resolve() and rejects escapes or sensitive files (.env, .git, keys).
    """
    if not user_path or not user_path.strip():
        user_path = "."

    root = get_workspace_root()
    raw = Path(user_path.strip())
    candidate = raw.resolve() if raw.is_absolute() else (root / raw).resolve()

    if not candidate.is_relative_to(root):
        raise WorkspacePermissionError(
            f"Access denied: '{user_path}' resolves outside WORKSPACE_ROOT ({root})."
        )

    rel_parts = candidate.relative_to(root).parts
    for part in rel_parts:
        if _is_sensitive_name(part):
            raise WorkspacePermissionError(
                f"Access denied: '{part}' is a protected/sensitive path."
            )

    return candidate


def validate_command(command: str) -> list[str]:
    """
    Parses and validates a command against the workspace allowlist (shell=False).
    Blocks shell chaining, subshells, non-allowlisted binaries, and python -c one-liners.
    """
    if not command or not command.strip():
        raise WorkspacePermissionError("Command cannot be empty.")

    if any(seq in command for seq in ("$(", "`", "\n", "\r")):
        raise WorkspacePermissionError("Shell command substitution and newlines are not allowed.")

    try:
        tokens = shlex.split(command)
    except ValueError as exc:
        raise WorkspacePermissionError(f"Invalid command syntax: {exc}") from exc

    if not tokens:
        raise WorkspacePermissionError("Command cannot be empty.")

    for tok in tokens:
        if tok in _SHELL_OPERATORS:
            raise WorkspacePermissionError(f"Shell operator '{tok}' is not allowed.")

    binary = Path(tokens[0]).name
    if binary not in _ALLOWED_COMMANDS:
        raise WorkspacePermissionError(
            f"Command '{binary}' is not in the allowed list: {sorted(_ALLOWED_COMMANDS)}"
        )

    if binary == "git":
        sub = tokens[1] if len(tokens) > 1 else ""
        if sub not in _ALLOWED_GIT_SUBCOMMANDS:
            raise WorkspacePermissionError(
                f"git subcommand '{sub}' is not allowed. Allowed: {sorted(_ALLOWED_GIT_SUBCOMMANDS)}"
            )

    if binary == "npm":
        sub = tokens[1] if len(tokens) > 1 else ""
        if sub not in _ALLOWED_NPM_SUBCOMMANDS:
            raise WorkspacePermissionError(
                f"npm subcommand '{sub}' is not allowed. Allowed: {sorted(_ALLOWED_NPM_SUBCOMMANDS)}"
            )
        if sub == "run":
            script = tokens[2] if len(tokens) > 2 else ""
            if script not in _ALLOWED_NPM_RUN_SCRIPTS:
                raise WorkspacePermissionError(
                    f"npm run '{script}' is not allowed. Allowed: {sorted(_ALLOWED_NPM_RUN_SCRIPTS)}"
                )

    if binary in ("python", "python3"):
        for tok in tokens[1:]:
            if tok == "-c" or tok.startswith("-c"):
                raise WorkspacePermissionError("Inline 'python -c' execution is not allowed.")

    # Validate any path-like arguments stay inside WORKSPACE_ROOT and off sensitive files
    for tok in tokens[1:]:
        if tok.startswith("-"):
            continue
        if tok.startswith("/") or ".." in Path(tok).parts or _is_sensitive_name(Path(tok).name):
            resolve_safe_path(tok)

    return tokens


def build_sandboxed_args(tokens: list[str], workspace_root: Path) -> list[str]:
    """
    On macOS, wraps command tokens with Apple's sandbox-exec (Seatbelt) to restrict
    all file writes to WORKSPACE_ROOT and /tmp when ENABLE_SANDBOX_EXEC is enabled.
    """
    if sys.platform == "darwin" and settings.ENABLE_SANDBOX_EXEC and os.path.exists("/usr/bin/sandbox-exec"):
        escaped_root = str(workspace_root).replace('"', '\\"')
        profile = (
            "(version 1)"
            "(allow default)"
            '(deny file-write* (subpath "/"))'
            f'(allow file-write* (subpath "{escaped_root}"))'
            '(allow file-write* (subpath "/tmp"))'
            '(allow file-write* (subpath "/private/tmp"))'
        )
        return ["/usr/bin/sandbox-exec", "-p", profile, *tokens]
    return tokens
