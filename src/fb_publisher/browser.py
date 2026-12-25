"""Persistent Playwright/CDP browser controller for Nexora.

The Chromium process is managed by the deployment container. Its user-data
profile must live on a persistent volume; never export cookies or passwords.
"""
from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.async_api import async_playwright, Browser, BrowserContext, Page


class BrowserAgentError(RuntimeError):
    pass


class BrowserAgent:
    def __init__(self) -> None:
        self.cdp_url = os.getenv("BROWSER_CDP_URL", "http://127.0.0.1:9222")
        self.page_url = os.getenv("FACEBOOK_PAGE_URL", "")
        self.auto_publish = os.getenv("AUTO_PUBLISH_ENABLED", "false").lower() == "true"
        self._playwright = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()

    async def connect(self) -> Browser:
        if self._browser and self._browser.is_connected():
            return self._browser
        self._playwright = self._playwright or await async_playwright().start()
        try:
            self._browser = await self._playwright.chromium.connect_over_cdp(self.cdp_url)
        except Exception as exc:
            raise BrowserAgentError(
                "Cloud Chromium is unavailable. Check the browser container and BROWSER_CDP_URL."
            ) from exc
        return self._browser

    async def page(self) -> Page:
        browser = await self.connect()
        contexts = browser.contexts
        if not contexts:
            raise BrowserAgentError("Chromium has no persistent context.")
        context: BrowserContext = contexts[0]
        pages = context.pages
        return pages[0] if pages else await context.new_page()

    @staticmethod
    def _allowed_url(url: str) -> str:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        allowed = host == "facebook.com" or host.endswith(".facebook.com") or host == "meta.com" or host.endswith(".meta.com")
        if parsed.scheme != "https" or not allowed:
            raise BrowserAgentError("Navigation is restricted to HTTPS Facebook/Meta domains.")
        return url

    async def status(self) -> dict:
        browser = await self.connect()
        page = await self.page()
        return {
            "connected": browser.is_connected(),
            "tabs": len(browser.contexts[0].pages),
            "current_url": page.url,
            "title": await page.title(),
            "auto_publish_enabled": self.auto_publish,
            "login_state": "unknown; inspect the page to confirm",
        }

    async def open(self, url: str) -> dict:
        self._allowed_url(url)
        page = await self.page()
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        return {"url": page.url, "title": await page.title()}

    async def snapshot(self) -> dict:
        page = await self.page()
        return await page.evaluate("""() => ({
          url: location.href, title: document.title,
          text: (document.body?.innerText || '').slice(0, 12000),
          buttons: [...document.querySelectorAll('button,[role=button]')]
            .filter(e => e.getClientRects().length)
            .slice(0, 100).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,160), label:e.getAttribute('aria-label')})),
          inputs: [...document.querySelectorAll('input,textarea,[role=textbox],[contenteditable=true]')]
            .filter(e => e.getClientRects().length)
            .slice(0, 50).map(e => ({tag:e.tagName, role:e.getAttribute('role'), label:e.getAttribute('aria-label'), placeholder:e.getAttribute('placeholder'), type:e.getAttribute('type')}))
        })""")

    async def click(self, label: str) -> dict:
        if not label.strip() or len(label) > 160:
            raise BrowserAgentError("Provide a visible button label (1–160 characters).")
        page = await self.page()
        async with self._lock:
            candidates = page.get_by_role("button", name=label, exact=True)
            count = await candidates.count()
            if count != 1:
                raise BrowserAgentError(f"Expected exactly one button named {label!r}; found {count}. Inspect the page first.")
            await candidates.click(timeout=15000)
        return {"clicked": label, "url": page.url}

    async def fill(self, label: str, value: str) -> dict:
        if not label.strip() or len(label) > 160:
            raise BrowserAgentError("Provide an accessible field label.")
        if len(value) > 10000:
            raise BrowserAgentError("Text exceeds the 10,000-character limit.")
        page = await self.page()
        async with self._lock:
            locator = page.get_by_role("textbox", name=label, exact=True)
            count = await locator.count()
            if count != 1:
                raise BrowserAgentError(f"Expected exactly one textbox named {label!r}; found {count}. Inspect the page first.")
            await locator.fill(value, timeout=15000)
        return {"filled": label, "characters": len(value)}

    async def screenshot(self) -> dict:
        page = await self.page()
        data = await page.screenshot(type="png", full_page=False)
        import base64
        return {"mime_type": "image/png", "base64": base64.b64encode(data).decode("ascii")}

    async def publish_post(self, text: str, image_url: str | None = None) -> dict:
        if not self.auto_publish:
            raise BrowserAgentError("Autonomous publishing is disabled. Set AUTO_PUBLISH_ENABLED=true only after testing the logged-in Page.")
        if not text.strip() or len(text) > 6000:
            raise BrowserAgentError("Post text must contain 1–6,000 characters.")
        if not self.page_url:
            raise BrowserAgentError("Set FACEBOOK_PAGE_URL to the exact Facebook Page URL before publishing.")
        target = self._allowed_url(self.page_url)
        parsed_target = urlparse(target)
        if parsed_target.path in {"", "/"} and not parsed_target.query:
            raise BrowserAgentError("FACEBOOK_PAGE_URL must identify the Page, not the generic Facebook home feed.")
        page = await self.page()
        # Always navigate to the configured Page; never risk publishing to a personal profile/feed.
        await page.goto(target, wait_until="domcontentloaded", timeout=60000)
        if "login" in page.url.lower():
            raise BrowserAgentError("Facebook login is required. Complete login in the private cloud-browser session first.")
        async with self._lock:
            launchers = [
                page.get_by_text("What's on your mind", exact=False),
                page.get_by_text("Create post", exact=True),
            ]
            opened = False
            for locator in launchers:
                if await locator.count():
                    try:
                        await locator.first.click(timeout=5000)
                        opened = True
                        break
                    except Exception:
                        pass
            if not opened:
                raise BrowserAgentError("Could not find Facebook's post composer. Inspect the page; Facebook may have changed its UI.")
            dialog = page.get_by_role("dialog").last
            textbox = dialog.locator('[contenteditable="true"][role="textbox"], [role="textbox"][contenteditable="true"]').first
            await textbox.wait_for(state="visible", timeout=15000)
            await textbox.fill(text)
            if image_url:
                await self._attach_remote_image(dialog, image_url)
            post_button = dialog.get_by_role("button", name="Post", exact=True)
            if await post_button.count() != 1:
                raise BrowserAgentError("Could not uniquely identify the Post button; refusing to publish.")
            await post_button.click(timeout=15000)
            await page.wait_for_timeout(2500)
        return {"status": "submitted", "url": page.url, "verification": "submission action completed; inspect recent posts to confirm publication"}

    async def _attach_remote_image(self, dialog, image_url: str) -> None:
        parsed = urlparse(image_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise BrowserAgentError("Image URL must use HTTPS.")
        try:
            infos = await asyncio.to_thread(socket.getaddrinfo, parsed.hostname, None)
            for info in infos:
                address = ipaddress.ip_address(info[4][0])
                if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
                    raise BrowserAgentError("Image URL resolves to a non-public address.")
        except socket.gaierror as exc:
            raise BrowserAgentError("Could not resolve the image host.") from exc
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            response = await client.get(image_url)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").split(";")[0].lower()
        if content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise BrowserAgentError("Image must be JPEG, PNG, or WebP.")
        if len(response.content) > 12 * 1024 * 1024:
            raise BrowserAgentError("Image exceeds the 12 MB upload limit.")
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[content_type]
        temp = Path("/tmp") / ("nexora-upload" + ext)
        temp.write_bytes(response.content)
        file_input = dialog.locator('input[type="file"]')
        if await file_input.count() == 0:
            raise BrowserAgentError("Facebook's image upload input was not found.")
        await file_input.first.set_input_files(str(temp))


browser_agent = BrowserAgent()
