import pytest
from unittest.mock import AsyncMock, patch
from langchain_core.tools import tool

from app.integrations.mcp.catalog import (
    build_connection_config,
    get_manifest,
    load_catalog,
)
from app.integrations.mcp.manager import MCPManager, _wrap_tool_with_approval
from app.tools.registry import get_tools


def test_catalog_loads_approved_manifests_and_rejects_unknown():
    catalog = load_catalog()
    ids = [m.id for m in catalog]
    assert "github" in ids
    assert "context7" in ids
    assert get_manifest("github") is not None
    assert get_manifest("not-in-catalog") is None


def test_build_connection_config_stdio():
    manifest = get_manifest("github")
    cfg = build_connection_config(manifest, {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_test123"})
    assert cfg["transport"] == "stdio"
    assert cfg["command"] == "npx"
    assert cfg["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] == "ghp_test123"


def test_wrap_tool_with_approval_only_wraps_mutating_tools():
    manifest = get_manifest("github")

    @tool
    async def github_get_issue(issue_number: int) -> str:
        """Read issue."""
        return f"issue {issue_number}"

    @tool
    async def github_create_issue(title: str) -> str:
        """Create issue."""
        return f"created {title}"

    wrapped_read = _wrap_tool_with_approval(github_get_issue, manifest)
    wrapped_write = _wrap_tool_with_approval(github_create_issue, manifest)

    assert wrapped_read is github_get_issue
    assert wrapped_write is not github_create_issue
    assert wrapped_write.name == "github_create_issue"


@pytest.mark.asyncio
async def test_mcp_manager_refresh_registers_tools_in_registry():
    @tool
    async def context7_get_docs(topic: str) -> str:
        """Fetch docs."""
        return f"docs for {topic}"

    mgr = MCPManager()
    fake_rows = [{"extension_id": "context7", "enabled": True, "env_config": {}}]

    with patch.object(mgr, "fetch_installed_rows", AsyncMock(return_value=fake_rows)), \
         patch.object(mgr, "_discover_for_manifest", AsyncMock(return_value=[context7_get_docs])):
        await mgr.refresh()

    assert len(mgr.get_active_tools()) == 1
    assert mgr.get_status_map()["context7"]["tool_count"] == 1

    with patch("app.tools.registry.mcp_manager", mgr):
        all_names = [t.name for t in get_tools()]
        assert "context7_get_docs" in all_names


def test_oauth_authorize_url_and_state_verification(monkeypatch):
    from urllib.parse import parse_qs, urlparse
    from app.config import settings
    from app.integrations.oauth import (
        build_authorize_url,
        get_oauth_provider,
        verify_oauth_state,
    )

    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "cid_test")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "csec_test")
    cfg = get_oauth_provider("github")
    assert cfg is not None and cfg.is_configured()

    url = build_authorize_url(cfg)
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    assert parsed.netloc == "github.com"
    assert qs["client_id"] == ["cid_test"]
    assert qs["scope"] == ["repo read:user"]

    state = qs["state"][0]
    assert verify_oauth_state(state, "github") is True
    # Single-use CSRF state cannot be replayed
    assert verify_oauth_state(state, "github") is False


@pytest.mark.asyncio
async def test_google_services_streamable_http_and_oauth_routing():
    import sys
    from urllib.parse import parse_qs, urlparse
    from app.config import settings
    from app.integrations.oauth import build_authorize_url, consume_oauth_state, get_oauth_provider

    settings.GOOGLE_OAUTH_CLIENT_ID = settings.GOOGLE_OAUTH_CLIENT_ID or "g_cid"
    settings.GOOGLE_OAUTH_CLIENT_SECRET = settings.GOOGLE_OAUTH_CLIENT_SECRET or "g_csec"

    # Gmail uses in-repo stdio MCP server (bypasses gmailmcp DATA_PROTECTION_POLICY)
    gmail_manifest = get_manifest("gmail")
    assert gmail_manifest is not None and gmail_manifest.transport == "stdio"
    gmail_cfg = build_connection_config(gmail_manifest, {"GOOGLE_OAUTH_ACCESS_TOKEN": "dummy_token"})
    assert gmail_cfg["command"] == sys.executable
    mgr = MCPManager()
    gmail_tools = await mgr.test_connection(gmail_manifest, {"GOOGLE_OAUTH_ACCESS_TOKEN": "dummy_token"})
    for expected in ("gmail_gmail_list_messages", "gmail_gmail_get_message", "gmail_gmail_send_email", "gmail_gmail_reply_message"):
        assert expected in gmail_tools

    # Drive & Calendar use Google's official streamable_http MCP endpoints
    expected_urls = {
        "gdrive": "https://drivemcp.googleapis.com/mcp/v1",
        "gcalendar": "https://calendarmcp.googleapis.com/mcp/v1",
    }

    for service_id, expected_url in expected_urls.items():
        manifest = get_manifest(service_id)
        assert manifest is not None
        assert manifest.transport == "streamable_http"
        cfg = build_connection_config(manifest, {"GOOGLE_OAUTH_ACCESS_TOKEN": "dummy_token"})
        assert cfg["url"] == expected_url
        assert cfg["headers"]["Authorization"] == "Bearer dummy_token"

    for service_id in ("gmail", "gdrive", "gcalendar"):
        oauth_cfg = get_oauth_provider(service_id)
        assert oauth_cfg is not None
        auth_url = build_authorize_url(oauth_cfg)
        qs = parse_qs(urlparse(auth_url).query)
        assert qs["redirect_uri"] == ["http://localhost:8000/api/integrations/google/oauth/callback"]
        resolved = consume_oauth_state(qs["state"][0], "google")
        assert resolved is not None and resolved.extension_id == service_id
