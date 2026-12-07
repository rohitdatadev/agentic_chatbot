"""
Gmail MCP Server over stdio backed by Google's standard Gmail REST API (gmail.googleapis.com).
Uses OAuth tokens from PostgreSQL (installed_extensions) and automatically refreshes
expired access tokens via GOOGLE_OAUTH_REFRESH_TOKEN.
"""
import base64
import os
from email.message import EmailMessage
from typing import Any, Optional

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("gmail")

_GMAIL_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_access_token = os.getenv("GOOGLE_OAUTH_ACCESS_TOKEN", "")


async def _refresh_access_token() -> str:
    global _access_token
    refresh_token = os.getenv("GOOGLE_OAUTH_REFRESH_TOKEN", "")
    client_id = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
    client_secret = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
    if not (refresh_token and client_id and client_secret):
        raise RuntimeError("Gmail OAuth token expired and refresh credentials are unavailable.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        resp.raise_for_status()
        new_token = resp.json().get("access_token")
    if not new_token:
        raise RuntimeError("Failed to refresh Gmail access token.")
    _access_token = new_token
    return new_token


async def _gmail_request(
    method: str,
    url: str,
    *,
    params: Optional[dict[str, Any]] = None,
    json_body: Optional[dict[str, Any]] = None,
) -> httpx.Response:
    global _access_token
    if not _access_token:
        await _refresh_access_token()

    async with httpx.AsyncClient(timeout=20.0) as client:
        headers = {"Authorization": f"Bearer {_access_token}"}
        resp = await client.request(method, url, params=params, json=json_body, headers=headers)
        if resp.status_code == 401:
            await _refresh_access_token()
            headers["Authorization"] = f"Bearer {_access_token}"
            resp = await client.request(method, url, params=params, json=json_body, headers=headers)
        resp.raise_for_status()
        return resp


def _decode_base64url(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_email_body(payload: dict[str, Any]) -> str:
    if not payload:
        return ""
    mime = payload.get("mimeType", "")
    body_data = (payload.get("body") or {}).get("data")
    if mime == "text/plain" and body_data:
        return _decode_base64url(body_data)
    for part in payload.get("parts") or []:
        text = _extract_email_body(part)
        if text:
            return text
    if body_data:
        return _decode_base64url(body_data)
    return ""


def _build_raw_email(
    to: str,
    subject: str,
    body: str,
    in_reply_to: str = "",
    references: str = "",
) -> str:
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")


@mcp.tool()
async def gmail_list_messages(query: str = "", max_results: int = 10) -> str:
    """
    List or search Gmail messages.
    Args:
        query: Optional Gmail search query (e.g. 'is:unread', 'from:example@gmail.com').
        max_results: Max emails to return (1-25, default 10).
    """
    limit = max(1, min(max_results, 25))
    params: dict[str, Any] = {"maxResults": limit}
    if query.strip():
        params["q"] = query.strip()

    resp = await _gmail_request("GET", f"{_GMAIL_BASE}/messages", params=params)
    msg_refs = resp.json().get("messages") or []
    if not msg_refs:
        return "No matching emails found."

    lines = []
    for ref in msg_refs[:limit]:
        mid = ref["id"]
        detail = await _gmail_request(
            "GET",
            f"{_GMAIL_BASE}/messages/{mid}",
            params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]},
        )
        data = detail.json()
        headers = {h["name"]: h["value"] for h in (data.get("payload") or {}).get("headers", [])}
        lines.append(
            f"- ID: {mid}\n"
            f"  Subject: {headers.get('Subject', '(no subject)')}\n"
            f"  From: {headers.get('From', '')}\n"
            f"  Date: {headers.get('Date', '')}\n"
            f"  Snippet: {data.get('snippet', '')}"
        )
    return "\n".join(lines)


@mcp.tool()
async def gmail_get_message(message_id: str) -> str:
    """Read the full content and headers of a Gmail message by its ID."""
    resp = await _gmail_request("GET", f"{_GMAIL_BASE}/messages/{message_id}", params={"format": "full"})
    data = resp.json()
    headers = {h["name"]: h["value"] for h in (data.get("payload") or {}).get("headers", [])}
    body = _extract_email_body(data.get("payload") or {})
    if len(body) > 6000:
        body = body[:6000] + "\n...[Truncated]"
    return (
        f"Subject: {headers.get('Subject', '(no subject)')}\n"
        f"From: {headers.get('From', '')}\n"
        f"To: {headers.get('To', '')}\n"
        f"Date: {headers.get('Date', '')}\n\n"
        f"{body or data.get('snippet', '')}"
    )


@mcp.tool()
async def gmail_create_draft(to: str, subject: str, body: str) -> str:
    """Create a Gmail draft (does not send). Requires user approval."""
    raw = _build_raw_email(to, subject, body)
    resp = await _gmail_request("POST", f"{_GMAIL_BASE}/drafts", json_body={"message": {"raw": raw}})
    draft_id = resp.json().get("id")
    return f"Created Gmail draft (id={draft_id}) to {to} with subject '{subject}'."


@mcp.tool()
async def gmail_send_email(to: str, subject: str, body: str) -> str:
    """Send an email via Gmail. Requires user approval."""
    raw = _build_raw_email(to, subject, body)
    resp = await _gmail_request("POST", f"{_GMAIL_BASE}/messages/send", json_body={"raw": raw})
    msg_id = resp.json().get("id")
    return f"Email sent successfully (id={msg_id}) to {to}."


@mcp.tool()
async def gmail_reply_message(message_id: str, body: str) -> str:
    """Reply to an existing Gmail message by its ID. Requires user approval."""
    orig = await _gmail_request(
        "GET",
        f"{_GMAIL_BASE}/messages/{message_id}",
        params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Message-ID", "References"]},
    )
    data = orig.json()
    headers = {h["name"]: h["value"] for h in (data.get("payload") or {}).get("headers", [])}
    reply_to = headers.get("From", "")
    subj = headers.get("Subject", "")
    if not subj.lower().startswith("re:"):
        subj = f"Re: {subj}"
    msg_id_hdr = headers.get("Message-ID", "")
    refs = f"{headers.get('References', '')} {msg_id_hdr}".strip()

    raw = _build_raw_email(reply_to, subj, body, in_reply_to=msg_id_hdr, references=refs)
    resp = await _gmail_request(
        "POST",
        f"{_GMAIL_BASE}/messages/send",
        json_body={"raw": raw, "threadId": data.get("threadId")},
    )
    return f"Reply sent (id={resp.json().get('id')}) to {reply_to}."


@mcp.tool()
async def gmail_list_labels() -> str:
    """List Gmail labels in the user's mailbox."""
    resp = await _gmail_request("GET", f"{_GMAIL_BASE}/labels")
    labels = resp.json().get("labels") or []
    return "\n".join(f"- {lb['name']} (id={lb['id']})" for lb in labels) or "No labels found."


@mcp.tool()
async def gmail_trash_message(message_id: str) -> str:
    """Move a Gmail message to Trash by its ID. Requires user approval."""
    await _gmail_request("POST", f"{_GMAIL_BASE}/messages/{message_id}/trash")
    return f"Moved Gmail message '{message_id}' to Trash."


if __name__ == "__main__":
    mcp.run(transport="stdio")
