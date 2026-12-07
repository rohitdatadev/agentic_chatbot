import asyncio
import json
import logging
from typing import Any, Optional

import httpx
from langchain_core.tools import StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.config import settings
from app.database import get_pool
from app.integrations.mcp.catalog import (
    ExtensionManifest,
    build_connection_config,
    get_manifest,
)
from app.security.approval import require_approval
from app.security.audit import audit_log

logger = logging.getLogger("mcp_manager")


def _wrap_tool_with_approval(tool_obj: Any, manifest: ExtensionManifest) -> Any:
    """
    Wraps mutating MCP tools listed in manifest.approval_required_tools with
    LangGraph interrupt() approval and security audit logging.
    """
    raw_name = tool_obj.name
    needs_approval = any(
        raw_name == req or raw_name.endswith(f"_{req}")
        for req in manifest.approval_required_tools
    )
    if not needs_approval:
        return tool_obj

    orig_coroutine = getattr(tool_obj, "coroutine", None)

    async def _gated_coro(**kwargs):
        approved = require_approval(
            action=raw_name,
            summary=f"Run MCP tool '{raw_name}' ({manifest.name})",
            details={"extension": manifest.id, "tool": raw_name, "args": kwargs},
        )
        if not approved:
            audit_log(raw_name, f"Rejected by user (ext={manifest.id})", allowed=False)
            return f"Action rejected by user: {raw_name}."

        audit_log(raw_name, f"Approved MCP call (ext={manifest.id})", allowed=True)
        if orig_coroutine is not None:
            return await orig_coroutine(**kwargs)
        return await tool_obj.ainvoke(kwargs)

    return StructuredTool(
        name=tool_obj.name,
        description=tool_obj.description,
        args_schema=tool_obj.args_schema,
        coroutine=_gated_coro,
    )


class MCPManager:
    """Manages active MCP extension connections and discovered LangChain tools."""

    def __init__(self) -> None:
        self._active_tools: list[Any] = []
        self._tool_counts: dict[str, int] = {}
        self._errors: dict[str, str] = {}
        self._context_hints: list[str] = []
        self._lock = asyncio.Lock()

    def get_active_tools(self) -> list[Any]:
        return list(self._active_tools)

    def get_context_hints(self) -> list[str]:
        return list(self._context_hints)

    def get_status_map(self) -> dict[str, dict[str, Any]]:
        status: dict[str, dict[str, Any]] = {}
        for ext_id, count in self._tool_counts.items():
            status[ext_id] = {"tool_count": count, "error": self._errors.get(ext_id)}
        for ext_id, err in self._errors.items():
            if ext_id not in status:
                status[ext_id] = {"tool_count": 0, "error": err}
        return status

    async def fetch_installed_rows(self) -> list[dict[str, Any]]:
        pool = get_pool()
        async with pool.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT extension_id, enabled, env_config, installed_at, updated_at
                FROM installed_extensions
                ORDER BY installed_at ASC;
                """
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def refresh(self) -> None:
        """Reloads all enabled extensions from PostgreSQL and discovers their tools."""
        async with self._lock:
            rows = await self.fetch_installed_rows()
            new_tools: list[Any] = []
            new_counts: dict[str, int] = {}
            new_errors: dict[str, str] = {}
            new_hints: list[str] = []

            for row in rows:
                ext_id = row["extension_id"]
                if not row.get("enabled", True):
                    continue
                manifest = get_manifest(ext_id)
                if not manifest:
                    new_errors[ext_id] = "Extension is no longer in the approved catalog."
                    continue

                env_cfg = row.get("env_config") or {}
                if isinstance(env_cfg, str):
                    env_cfg = json.loads(env_cfg)

                try:
                    discovered = await self._discover_with_refresh(manifest, env_cfg)
                    wrapped = [_wrap_tool_with_approval(t, manifest) for t in discovered]
                    new_tools.extend(wrapped)
                    new_counts[ext_id] = len(wrapped)

                    hint = await self._build_extension_hint(ext_id, len(wrapped), env_cfg)
                    if hint:
                        new_hints.append(hint)
                except Exception as exc:
                    logger.warning("Failed to load MCP extension '%s': %s", ext_id, exc)
                    new_errors[ext_id] = str(exc)

            self._active_tools = new_tools
            self._tool_counts = new_counts
            self._errors = new_errors
            self._context_hints = new_hints

    async def _build_extension_hint(
        self,
        ext_id: str,
        tool_count: int,
        env_cfg: dict[str, str],
    ) -> str:
        if ext_id == "github":
            token = env_cfg.get("GITHUB_PERSONAL_ACCESS_TOKEN")
            if token:
                try:
                    async with httpx.AsyncClient(timeout=6.0) as client:
                        resp = await client.get(
                            "https://api.github.com/user",
                            headers={
                                "Authorization": f"Bearer {token}",
                                "Accept": "application/vnd.github+json",
                            },
                        )
                        if resp.status_code == 200:
                            login = resp.json().get("login")
                            if login:
                                return (
                                    f"GitHub MCP extension is active ({tool_count} tools, authenticated user: '{login}'). "
                                    f"For 'my repositories' or GitHub queries, call github_search_repositories(query='user:{login}') "
                                    "or other github_* tools."
                                )
                except Exception as exc:
                    logger.debug("Could not resolve GitHub username: %s", exc)
        if ext_id in ("google", "gmail", "gdrive", "gcalendar"):
            token = env_cfg.get("GOOGLE_OAUTH_ACCESS_TOKEN")
            email = ""
            if token:
                try:
                    async with httpx.AsyncClient(timeout=6.0) as client:
                        resp = await client.get(
                            "https://www.googleapis.com/oauth2/v2/userinfo",
                            headers={"Authorization": f"Bearer {token}"},
                        )
                        if resp.status_code == 200:
                            email = resp.json().get("email") or ""
                except Exception as exc:
                    logger.debug("Could not resolve Google account email: %s", exc)
            acct = f", account: '{email}'" if email else ""
            extra = ""
            if ext_id == "gcalendar":
                extra = " Note: when calling gcalendar_list_events, include eventType=['DEFAULT', 'BIRTHDAY', 'OUT_OF_OFFICE', 'FOCUS_TIME', 'FROM_GMAIL'] so birthdays are included."
            return f"MCP extension '{ext_id}' is active ({tool_count} tools{acct}). Use {ext_id}_* tools for {ext_id} requests.{extra}"
        return f"MCP extension '{ext_id}' is active ({tool_count} tools)."

    async def _refresh_google_token(self, ext_id: str, env_cfg: dict[str, str]) -> Optional[str]:
        refresh_token = env_cfg.get("GOOGLE_OAUTH_REFRESH_TOKEN")
        if not (refresh_token and settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET):
            return None
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                    "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            new_token = resp.json().get("access_token")
        if not new_token:
            return None

        env_cfg["GOOGLE_OAUTH_ACCESS_TOKEN"] = new_token
        try:
            pool = get_pool()
            async with pool.connection() as conn:
                await conn.execute(
                    "UPDATE installed_extensions SET env_config = %s::jsonb, updated_at = NOW() WHERE extension_id = %s;",
                    (json.dumps(env_cfg), ext_id),
                )
        except Exception as exc:
            logger.warning("Failed to persist refreshed Google token for '%s': %s", ext_id, exc)
        return new_token

    async def _discover_with_refresh(
        self,
        manifest: ExtensionManifest,
        env_config: dict[str, str],
    ) -> list[Any]:
        try:
            return await self._discover_for_manifest(manifest, env_config)
        except Exception as exc:
            if manifest.id in ("gmail", "gdrive", "gcalendar") and "401" in repr(exc):
                refreshed = await self._refresh_google_token(manifest.id, env_config)
                if refreshed:
                    return await self._discover_for_manifest(manifest, env_config)
            raise

    async def _discover_for_manifest(
        self,
        manifest: ExtensionManifest,
        env_config: Optional[dict[str, str]] = None,
    ) -> list[Any]:
        conn_cfg = build_connection_config(manifest, env_config)
        client = MultiServerMCPClient(
            connections={manifest.id: conn_cfg},
            tool_name_prefix=True,
        )
        return await client.get_tools()

    async def test_connection(
        self,
        manifest: ExtensionManifest,
        env_config: Optional[dict[str, str]] = None,
    ) -> list[str]:
        """Connects to a single MCP extension and returns discovered tool names."""
        tools = await self._discover_for_manifest(manifest, env_config)
        return [t.name for t in tools]

    async def shutdown(self) -> None:
        self._active_tools = []
        self._tool_counts = {}
        self._errors = {}


mcp_manager = MCPManager()
