import asyncio
import logging
import xml.etree.ElementTree as ET
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from app.tools.native.pii import resolve_tool_text

logger = logging.getLogger("search_tool")

_DEFAULT_TIMEOUT = 12.0
_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"
_STRIP_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "header", "aside")


def _clamp_results(max_results: int, upper: int = 10) -> int:
    return max(1, min(max_results, upper))


def _parse_google_news_rss(xml_text: str, limit: int) -> list[dict[str, str]]:
    """Parses Google News RSS XML into a list of headline dicts."""
    root = ET.fromstring(xml_text)
    items = []
    for item in root.findall("./channel/item")[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""
        if title or link:
            items.append(
                {
                    "title": title,
                    "link": link,
                    "pub_date": pub_date,
                    "source": source,
                }
            )
    return items


def _extract_readable_text(html: str, max_chars: int) -> str:
    """Extracts clean, readable body text from HTML while dropping boilerplate tags."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(_STRIP_TAGS):
        tag.decompose()

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    body_text = soup.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in body_text.splitlines() if line.strip()]
    cleaned = "\n".join(lines)

    if title:
        cleaned = f"Title: {title}\n\n{cleaned}"

    if len(cleaned) > max_chars:
        return cleaned[:max_chars].rstrip() + "\n\n[Truncated]"
    return cleaned


@tool
async def google_news_search(
    query: str,
    max_results: int = 5,
    region: str = "IN",
    config: RunnableConfig = None,
) -> str:
    """
    Search Google News via RSS for recent news articles, headlines, dates, and links.
    Fast and lightweight (no browser). Use this for recent news and current events.

    Args:
        query: News topic or search query (e.g. 'AI engineer hiring India').
        max_results: Number of news items to return (1-10, default 5).
        region: Two-letter country code for localized news (default 'IN', e.g. 'US').
    """
    resolved_query = resolve_tool_text(query, config).strip()
    if not resolved_query:
        return "Search query cannot be empty."

    limit = _clamp_results(max_results)
    lang_code = region.strip().upper() or "IN"
    params = {
        "q": resolved_query,
        "hl": f"en-{lang_code}",
        "gl": lang_code,
        "ceid": f"{lang_code}:en",
    }

    try:
        async with httpx.AsyncClient(
            timeout=_DEFAULT_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": _DEFAULT_USER_AGENT},
        ) as client:
            resp = await client.get(_GOOGLE_NEWS_RSS_URL, params=params)
            resp.raise_for_status()
        items = _parse_google_news_rss(resp.text, limit)
    except Exception as exc:
        logger.warning("Google News RSS search failed for %r: %s", resolved_query, exc)
        return f"Google News search failed: {exc}"

    if not items:
        return f"No recent Google News results found for '{resolved_query}'."

    lines = [f"Google News results for '{resolved_query}':"]
    for idx, item in enumerate(items, start=1):
        meta = " | ".join(part for part in (item["source"], item["pub_date"]) if part)
        lines.append(f"{idx}. {item['title']}")
        if meta:
            lines.append(f"   Source: {meta}")
        if item["link"]:
            lines.append(f"   URL: {item['link']}")
    return "\n".join(lines)


@tool
async def web_search(
    query: str,
    max_results: int = 5,
    config: RunnableConfig = None,
) -> str:
    """
    Search the general web using DuckDuckGo for facts, documentation, tutorials,
    or general information. Fast and lightweight (no browser).

    Args:
        query: Web search query.
        max_results: Number of search results to return (1-10, default 5).
    """
    resolved_query = resolve_tool_text(query, config).strip()
    if not resolved_query:
        return "Search query cannot be empty."

    limit = _clamp_results(max_results)

    def _run_ddgs() -> list[dict]:
        with DDGS(timeout=6) as ddgs:
            return list(ddgs.text(resolved_query, max_results=limit))

    try:
        results = await asyncio.to_thread(_run_ddgs)
    except Exception as exc:
        if "no results found" in str(exc).lower():
            return (
                f"No web search results found for '{resolved_query}'. "
                "Try shorter, unquoted keywords or summarize using what you already found."
            )
        logger.warning("DuckDuckGo web search failed for %r: %s", resolved_query, exc)
        return f"Web search failed: {exc}"

    if not results:
        return f"No web search results found for '{resolved_query}'."

    lines = [f"Web search results for '{resolved_query}':"]
    for idx, r in enumerate(results, start=1):
        title = (r.get("title") or "Untitled").strip()
        href = (r.get("href") or r.get("link") or "").strip()
        body = (r.get("body") or r.get("snippet") or "").strip()
        lines.append(f"{idx}. {title}")
        if href:
            lines.append(f"   URL: {href}")
        if body:
            lines.append(f"   Snippet: {body}")
    return "\n".join(lines)


@tool
async def fetch_webpage(
    url: str,
    max_chars: int = 6000,
    config: RunnableConfig = None,
) -> str:
    """
    Fetch and extract readable text from a public webpage or news article URL
    without opening Chrome. Use this when you already have a URL from search results
    and need to read its full content.

    Args:
        url: The HTTP/HTTPS URL to read.
        max_chars: Maximum characters of extracted text to return (default 6000).
    """
    resolved_url = resolve_tool_text(url, config).strip()
    if not resolved_url.startswith(("http://", "https://")):
        return "Invalid URL: must start with http:// or https://"

    capped_chars = max(500, min(max_chars, 20000))

    try:
        async with httpx.AsyncClient(
            timeout=_DEFAULT_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": _DEFAULT_USER_AGENT},
        ) as client:
            resp = await client.get(resolved_url)
            resp.raise_for_status()
    except Exception as exc:
        logger.warning("Failed to fetch %s: %s", resolved_url, exc)
        return f"Failed to fetch webpage '{resolved_url}': {exc}"

    content_type = resp.headers.get("content-type", "").lower()
    if "html" not in content_type and "xml" not in content_type and "text" not in content_type:
        return f"Unsupported content-type '{content_type}' at {resolved_url}."

    text = _extract_readable_text(resp.text, capped_chars)
    if not text.strip():
        return f"No readable text could be extracted from {resolved_url}."
    return text
