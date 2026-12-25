"""MCP tools exposing the persistent cloud browser to connected AI clients."""
from .browser import browser_agent


def register_browser_tools(mcp) -> None:
    @mcp.tool()
    async def nexora_browser_status() -> dict:
        """Check the persistent cloud browser connection and current tab."""
        return await browser_agent.status()

    @mcp.tool()
    async def nexora_browser_open(url: str) -> dict:
        """Navigate the cloud browser to an HTTPS Facebook or Meta page."""
        return await browser_agent.open(url)

    @mcp.tool()
    async def nexora_browser_inspect() -> dict:
        """Inspect visible page text, buttons and form fields; use before interacting."""
        return await browser_agent.snapshot()

    @mcp.tool()
    async def nexora_browser_click(button_label: str) -> dict:
        """Click one uniquely matched visible button by its exact accessible name."""
        return await browser_agent.click(button_label)

    @mcp.tool()
    async def nexora_browser_fill(field_label: str, text: str) -> dict:
        """Fill one uniquely matched accessible textbox. Never use this to submit passwords."""
        return await browser_agent.fill(field_label, text)

    @mcp.tool()
    async def nexora_browser_screenshot() -> dict:
        """Return a base64 PNG screenshot of the current cloud-browser tab."""
        return await browser_agent.screenshot()

    @mcp.tool()
    async def nexora_publish_post(text: str, image_url: str = "") -> dict:
        """Publish a Page post through the logged-in browser. Requires AUTO_PUBLISH_ENABLED=true."""
        return await browser_agent.publish_post(text, image_url or None)
