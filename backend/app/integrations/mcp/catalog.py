import json
import os
import sys
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.config import settings

_CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"


class ExtensionManifest(BaseModel):
    id: str = Field(..., min_length=1)
    name: str
    description: str
    category: str = "General"
    transport: Literal["stdio", "streamable_http"]
    command: Optional[str] = None
    args: list[str] = Field(default_factory=list)
    url: Optional[str] = None
    headers: dict[str, str] = Field(default_factory=dict)
    required_env: list[str] = Field(default_factory=list)
    approval_required_tools: list[str] = Field(default_factory=list)


def load_catalog() -> list[ExtensionManifest]:
    """Loads and validates the backend-approved MCP extension catalog."""
    raw = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
    return [ExtensionManifest(**item) for item in raw]


def get_manifest(extension_id: str) -> Optional[ExtensionManifest]:
    """Returns the approved manifest for extension_id, or None if not in catalog."""
    for item in load_catalog():
        if item.id == extension_id:
            return item
    return None


def build_connection_config(
    manifest: ExtensionManifest,
    env_config: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Builds a MultiServerMCPClient connection dict from an approved manifest + user env."""
    env_vars = dict(env_config or {})
    if manifest.transport == "stdio":
        if not manifest.command:
            raise ValueError(f"Manifest '{manifest.id}' missing stdio command.")
        cmd = sys.executable if manifest.command == "python" else manifest.command
        merged_env = {**os.environ, **env_vars}
        if manifest.id in ("google", "gmail", "gdrive", "gcalendar"):
            if settings.GOOGLE_OAUTH_CLIENT_ID:
                merged_env.setdefault("GOOGLE_OAUTH_CLIENT_ID", settings.GOOGLE_OAUTH_CLIENT_ID)
            if settings.GOOGLE_OAUTH_CLIENT_SECRET:
                merged_env.setdefault("GOOGLE_OAUTH_CLIENT_SECRET", settings.GOOGLE_OAUTH_CLIENT_SECRET)
        return {
            "transport": "stdio",
            "command": cmd,
            "args": manifest.args,
            "env": merged_env,
        }

    if not manifest.url:
        raise ValueError(f"Manifest '{manifest.id}' missing streamable_http url.")
    headers = dict(manifest.headers)
    google_token = env_vars.get("GOOGLE_OAUTH_ACCESS_TOKEN")
    if google_token and "Authorization" not in headers:
        headers["Authorization"] = f"Bearer {google_token}"
    return {
        "transport": "streamable_http",
        "url": manifest.url,
        "headers": headers,
    }
