from app.integrations.mcp.manager import mcp_manager
from app.tools.browser.browser_tools import open_browser_for_login, run_browser_task
from app.tools.native.filesystem import (
    edit_file,
    list_dir,
    read_file,
    run_command,
    search_files,
    write_file,
)
from app.tools.native.web_search import fetch_webpage, google_news_search, web_search


def get_tools() -> list:
    """
    Central registry of tools available to the LangGraph agent.
    Combines native/browser tools with currently enabled MCP extension tools.
    """
    base_tools = [
        google_news_search,
        web_search,
        fetch_webpage,
        list_dir,
        read_file,
        search_files,
        write_file,
        edit_file,
        run_command,
        run_browser_task,
        open_browser_for_login,
    ]
    return [*base_tools, *mcp_manager.get_active_tools()]
