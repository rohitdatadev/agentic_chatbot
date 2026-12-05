"""
One-time interactive login helper for the persistent browser profile.
Run this script, log into Naukri.com (or any other site), and close the browser window.
Your authenticated session will be saved in BROWSER_PROFILE_DIR for future agent runs.

Usage:
    cd backend && source ../venv/bin/activate && python scripts/browser_login.py https://www.naukri.com
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from playwright.async_api import async_playwright
from app.config import settings


async def main():
    target_url = sys.argv[1] if len(sys.argv) > 1 else "https://www.naukri.com"
    os.makedirs(settings.BROWSER_PROFILE_DIR, exist_ok=True)
    print(f"Opening Chromium with persistent profile: {settings.BROWSER_PROFILE_DIR}")
    print(f"Navigating to: {target_url}")
    print("Log in manually, then close the browser window to save your session.")

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=settings.BROWSER_PROFILE_DIR,
            headless=False,
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(target_url)
        try:
            await context.wait_for_event("close", timeout=0)
        except Exception:
            pass
    print("Session saved.")


if __name__ == "__main__":
    asyncio.run(main())
