import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.tools.native.pii import resolve_tool_text
from app.tools.registry import get_tools
from app.tools.native.web_search import (
    _extract_readable_text,
    _parse_google_news_rss,
    fetch_webpage,
    google_news_search,
    web_search,
)


def test_registry_includes_search_and_browser_tools():
    tool_names = [t.name for t in get_tools()]
    assert "google_news_search" in tool_names
    assert "web_search" in tool_names
    assert "fetch_webpage" in tool_names
    assert "run_browser_task" in tool_names
    assert "open_browser_for_login" in tool_names


def test_resolve_tool_text_restores_placeholders():
    config = {"configurable": {"vault_map": {"<URL_1>": "https://example.com/news"}}}
    assert resolve_tool_text("Read <URL_1>", config) == "Read https://example.com/news"
    assert resolve_tool_text("Plain query", None) == "Plain query"


def test_parse_google_news_rss_extracts_items():
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <item>
          <title>AI Breakthrough 2026 - TechNews</title>
          <link>https://news.google.com/articles/abc</link>
          <pubDate>Sat, 05 Dec 2026 08:00:00 GMT</pubDate>
          <source url="https://technews.example.com">TechNews</source>
        </item>
        <item>
          <title>Second Headline</title>
          <link>https://news.google.com/articles/def</link>
          <pubDate>Fri, 04 Dec 2026 12:00:00 GMT</pubDate>
        </item>
      </channel>
    </rss>"""
    items = _parse_google_news_rss(sample_xml, limit=1)
    assert len(items) == 1
    assert items[0]["title"] == "AI Breakthrough 2026 - TechNews"
    assert items[0]["source"] == "TechNews"


def test_extract_readable_text_strips_boilerplate_and_truncates():
    html = """
    <html>
      <head><title>Sample Article</title><script>var x = 1;</script></head>
      <body>
        <nav>Home | About</nav>
        <main><p>First paragraph of real content.</p><p>Second paragraph.</p></main>
        <footer>Copyright 2026</footer>
      </body>
    </html>"""
    text = _extract_readable_text(html, max_chars=500)
    assert "Title: Sample Article" in text
    assert "First paragraph of real content." in text
    assert "var x = 1" not in text
    assert "Copyright 2026" not in text

    truncated = _extract_readable_text(html, max_chars=30)
    assert truncated.endswith("[Truncated]")


@pytest.mark.asyncio
async def test_google_news_search_empty_query():
    res = await google_news_search.ainvoke({"query": "   "})
    assert "cannot be empty" in res.lower()


@pytest.mark.asyncio
async def test_fetch_webpage_rejects_invalid_url():
    res = await fetch_webpage.ainvoke({"url": "ftp://example.com/file"})
    assert "Invalid URL" in res


@pytest.mark.asyncio
async def test_web_search_formats_ddgs_results():
    fake_results = [
        {"title": "FastAPI Docs", "href": "https://fastapi.tiangolo.com", "body": "Modern Python web framework."}
    ]
    mock_ddgs_instance = MagicMock()
    mock_ddgs_instance.text.return_value = fake_results
    mock_ddgs_cls = MagicMock()
    mock_ddgs_cls.return_value.__enter__.return_value = mock_ddgs_instance

    with patch("app.tools.native.web_search.DDGS", mock_ddgs_cls):
        res = await web_search.ainvoke({"query": "FastAPI"})

    assert "FastAPI Docs" in res
    assert "https://fastapi.tiangolo.com" in res
    assert "Modern Python web framework." in res
