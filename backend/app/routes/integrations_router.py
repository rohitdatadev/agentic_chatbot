import json
import logging
from typing import Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.database import get_pool
from app.integrations.mcp.catalog import get_manifest, load_catalog
from app.integrations.mcp.manager import mcp_manager
from app.integrations.oauth import (
    build_authorize_url,
    consume_oauth_state,
    exchange_code_for_token,
    get_oauth_provider,
)

logger = logging.getLogger("integrations_router")
router = APIRouter(prefix="/api/integrations", tags=["Integrations"])


class InstallExtensionRequest(BaseModel):
    env_config: Dict[str, str] = Field(default_factory=dict)


class ToggleExtensionRequest(BaseModel):
    enabled: bool


@router.get("")
async def list_integrations():
    """Lists all backend-approved MCP extensions merged with installed/active status."""
    catalog = load_catalog()
    installed_rows = await mcp_manager.fetch_installed_rows()
    installed_map = {r["extension_id"]: r for r in installed_rows}
    status_map = mcp_manager.get_status_map()

    items = []
    for manifest in catalog:
        row = installed_map.get(manifest.id)
        status = status_map.get(manifest.id, {})
        env_cfg = (row or {}).get("env_config") or {}
        if isinstance(env_cfg, str):
            env_cfg = json.loads(env_cfg)

        oauth_cfg = get_oauth_provider(manifest.id)
        items.append(
            {
                "id": manifest.id,
                "name": manifest.name,
                "description": manifest.description,
                "category": manifest.category,
                "transport": manifest.transport,
                "required_env": manifest.required_env,
                "approval_required_tools": manifest.approval_required_tools,
                "oauth_configured": bool(oauth_cfg and oauth_cfg.is_configured()),
                "installed": row is not None,
                "enabled": bool(row["enabled"]) if row else False,
                "configured_env_keys": list(env_cfg.keys()),
                "tool_count": status.get("tool_count", 0),
                "error": status.get("error"),
            }
        )
    return items


async def _save_extension_and_refresh(extension_id: str, env_cfg: dict[str, str]) -> None:
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            """
            INSERT INTO installed_extensions (extension_id, enabled, env_config)
            VALUES (%s, TRUE, %s::jsonb)
            ON CONFLICT (extension_id)
            DO UPDATE SET
                enabled = TRUE,
                env_config = EXCLUDED.env_config,
                updated_at = NOW();
            """,
            (extension_id, json.dumps(env_cfg)),
        )
    await mcp_manager.refresh()


@router.post("/{extension_id}/install")
async def install_integration(extension_id: str, req: InstallExtensionRequest):
    """Validates an approved extension, tests its MCP connection, and persists it."""
    manifest = get_manifest(extension_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Extension '{extension_id}' is not in the approved catalog.")

    cleaned_env = {k: v.strip() for k, v in req.env_config.items() if v and v.strip()}
    missing = [key for key in manifest.required_env if not cleaned_env.get(key)]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required credentials: {', '.join(missing)}",
        )

    try:
        discovered_tools = await mcp_manager.test_connection(manifest, cleaned_env)
    except Exception as exc:
        logger.warning("Install connection test failed for '%s': %s", extension_id, exc)
        raise HTTPException(status_code=400, detail=f"Failed to connect to MCP server '{extension_id}': {exc}")

    await _save_extension_and_refresh(extension_id, cleaned_env)
    return {
        "status": "installed",
        "extension_id": extension_id,
        "enabled": True,
        "discovered_tools": discovered_tools,
    }


def _oauth_popup_html(payload: dict) -> HTMLResponse:
    safe_json = json.dumps(payload)
    html = f"""<!doctype html>
<html>
  <head><meta charset="utf-8"><title>OAuth Complete</title></head>
  <body style="font-family: system-ui, sans-serif; padding: 24px; text-align: center;">
    <p>{'Authorization succeeded! You can close this window.' if payload.get('type') == 'oauth_success' else payload.get('error', 'Authorization failed.')}</p>
    <script>
      if (window.opener) {{
        window.opener.postMessage({safe_json}, "*");
      }}
      window.close();
    </script>
  </body>
</html>"""
    return HTMLResponse(content=html)


@router.get("/{provider}/oauth/start")
async def oauth_start(provider: str):
    """Redirects the browser popup to the OAuth provider's authorization page."""
    cfg = get_oauth_provider(provider)
    if not cfg:
        raise HTTPException(status_code=404, detail=f"Unsupported OAuth provider '{provider}'.")
    if not cfg.is_configured():
        raise HTTPException(
            status_code=400,
            detail=f"OAuth credentials for '{provider}' are not configured in backend/.env.",
        )
    return RedirectResponse(url=build_authorize_url(cfg))


@router.get("/{provider}/oauth/callback")
async def oauth_callback(
    provider: str,
    code: str = "",
    state: str = "",
    error: str = "",
):
    """Handles OAuth callback, exchanges code for token, installs extension, and notifies UI."""
    if error:
        return _oauth_popup_html({"type": "oauth_error", "provider": provider, "error": error})

    cfg = consume_oauth_state(state, provider) if (code and state) else None
    if not cfg:
        return _oauth_popup_html({"type": "oauth_error", "provider": provider, "error": "Invalid or expired OAuth state."})

    try:
        env_cfg = await exchange_code_for_token(cfg, code)
        manifest = get_manifest(cfg.extension_id)
        if manifest:
            await mcp_manager.test_connection(manifest, env_cfg)
            await _save_extension_and_refresh(cfg.extension_id, env_cfg)
    except Exception as exc:
        logger.warning("OAuth callback failed for '%s': %s", provider, exc)
        return _oauth_popup_html({"type": "oauth_error", "provider": provider, "error": str(exc)})

    return _oauth_popup_html({"type": "oauth_success", "provider": provider, "extension_id": cfg.extension_id})


@router.post("/{extension_id}/toggle")
async def toggle_integration(extension_id: str, req: ToggleExtensionRequest):
    """Enables or disables an installed extension and refreshes active MCP tools."""
    manifest = get_manifest(extension_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Extension '{extension_id}' is not in the approved catalog.")

    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            UPDATE installed_extensions
            SET enabled = %s, updated_at = NOW()
            WHERE extension_id = %s
            RETURNING extension_id;
            """,
            (req.enabled, extension_id),
        )
        updated = await cursor.fetchone()

    if not updated:
        raise HTTPException(status_code=404, detail=f"Extension '{extension_id}' is not installed.")

    await mcp_manager.refresh()
    status = mcp_manager.get_status_map().get(extension_id, {})
    return {
        "status": "ok",
        "extension_id": extension_id,
        "enabled": req.enabled,
        "tool_count": status.get("tool_count", 0),
        "error": status.get("error"),
    }


@router.delete("/{extension_id}")
async def uninstall_integration(extension_id: str):
    """Uninstalls an extension and disconnects its MCP tools."""
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            "DELETE FROM installed_extensions WHERE extension_id = %s;",
            (extension_id,),
        )
    await mcp_manager.refresh()
    return {"status": "uninstalled", "extension_id": extension_id}
