import asyncio
import logging
import os
from typing import Optional

from browser_use import Agent, Browser, ChatGoogle
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from openai import AsyncOpenAI
from playwright.async_api import async_playwright
from portkey_ai import createHeaders
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.config import settings
from app.tools.native.pii import resolve_tool_text

logger = logging.getLogger("browser_tool")

# Serialize access to the shared persistent Chromium profile directory
_browser_lock = asyncio.Lock()


def _get_browser_llm():
    """Returns a browser-use compatible LLM matching the configured provider."""
    provider = settings.LLM_PROVIDER
    if provider == "portkey":
        header_kwargs = {"api_key": settings.PORTKEY_API_KEY}
        if settings.PORTKEY_PROVIDER:
            header_kwargs["provider"] = settings.PORTKEY_PROVIDER
        if settings.PORTKEY_VIRTUAL_KEY:
            header_kwargs["virtual_key"] = settings.PORTKEY_VIRTUAL_KEY
        if settings.PORTKEY_CONFIG:
            header_kwargs["config"] = settings.PORTKEY_CONFIG
        client = AsyncOpenAI(
            api_key="portkey-proxy",
            base_url=settings.PORTKEY_BASE_URL,
            default_headers=createHeaders(**header_kwargs),
        )
        return OpenAIChatModel(
            settings.PORTKEY_MODEL,
            provider=OpenAIProvider(openai_client=client),
        )

    return ChatGoogle(
        model=settings.GEMINI_MODEL,
        api_key=settings.GOOGLE_API_KEY,
    )


@tool
async def run_browser_task(
    goal: str,
    start_url: Optional[str] = None,
    config: RunnableConfig = None,
) -> str:
    """
    Execute an autonomous web browser task using a persistent logged-in Chromium session.
    Use this to open websites, navigate pages, click buttons (like 'Apply' on Naukri.com),
    fill forms, or extract live information from web pages.

    Args:
        goal: Clear, step-by-step instructions of what to accomplish in the browser.
        start_url: Optional URL to open first before performing the goal.
    """
    resolved_goal = resolve_tool_text(goal, config)
    resolved_url = resolve_tool_text(start_url, config) if start_url else None

    full_task = resolved_goal
    if resolved_url:
        full_task = f"First navigate to {resolved_url}. Then: {resolved_goal}"

    os.makedirs(settings.BROWSER_PROFILE_DIR, exist_ok=True)

    async with _browser_lock:
        browser = Browser(
            kind="chromium",
            headless=settings.BROWSER_HEADLESS,
            user_data_dir=settings.BROWSER_PROFILE_DIR,
        )
        try:
            agent = Agent(
                task=full_task,
                llm=_get_browser_llm(),
                browser=browser,
            )
            history = await agent.run(max_steps=settings.BROWSER_MAX_STEPS)
        except Exception as exc:
            logger.exception("Browser task failed")
            return f"Browser task failed with error: {exc}"
        finally:
            try:
                await browser.stop()
            except Exception:
                pass

    final_result = history.final_result()
    errors = history.errors() if history.has_errors() else []

    if final_result:
        if errors:
            return f"{final_result}\n\nWarnings/Errors encountered: {errors}"
        return str(final_result)

    if errors:
        return f"Browser task did not produce a final result. Errors: {errors}"
    return "Browser task finished without a final summary."


@tool
async def open_browser_for_login(
    url: str = "https://www.naukri.com",
    timeout_seconds: int = 300,
    config: RunnableConfig = None,
) -> str:
    """
    Open a visible Chromium browser tab using the persistent profile so the user can
    log in manually (e.g., enter credentials, OTP, or solve CAPTCHA).
    Waits until the user closes the browser window (or timeout) and saves the session
    for future `run_browser_task` calls.

    Args:
        url: The website URL to open for login (e.g. 'https://www.naukri.com').
        timeout_seconds: Max seconds to wait for the user to finish logging in and close the window.
    """
    resolved_url = resolve_tool_text(url, config)

    os.makedirs(settings.BROWSER_PROFILE_DIR, exist_ok=True)

    async with _browser_lock:
        try:
            async with async_playwright() as p:
                context = await p.chromium.launch_persistent_context(
                    user_data_dir=settings.BROWSER_PROFILE_DIR,
                    headless=False,
                )
                page = context.pages[0] if context.pages else await context.new_page()
                await page.goto(resolved_url)
                try:
                    await context.wait_for_event("close", timeout=timeout_seconds * 1000)
                except Exception:
                    await context.close()
                    return (
                        f"Timed out after {timeout_seconds}s waiting for the login window to close. "
                        "Any completed login state was saved; you can try again if needed."
                    )
        except Exception as exc:
            logger.exception("Failed to open browser for login")
            return f"Failed to open login browser: {exc}"

    return f"Browser login window for {resolved_url} was closed and the session has been saved. Ready to continue!"
