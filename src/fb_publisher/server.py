import asyncio

from fastmcp import FastMCP

from .autopilot import Autopilot

from .browser_tools import register_browser_tools
from .config import Settings
from .meta import MetaClient
from .security import BearerTokenMiddleware
from .store import DraftStore

settings = Settings.from_env()
settings.validate_server()
meta = MetaClient(settings.meta_page_id, settings.meta_page_access_token, settings.graph_version)
store = DraftStore(settings.database_path)
autopilot = Autopilot(settings.database_path)

mcp = FastMCP(
    name="Nexora AI Publisher",
    instructions=(
        "You operate the owner's persistent cloud browser for the configured Facebook Page. "
        "Inspect the page before interacting. Use accessible labels, never guess coordinates. "
        "You may publish autonomously only when AUTO_PUBLISH_ENABLED is true. "
        "Never request, reveal, or store Facebook passwords, cookies, or session tokens. "
        "If login, 2FA, CAPTCHA, or an account checkpoint appears, stop and ask the owner to complete it."
    ),
)

# Existing official Graph API tools remain available as an optional fallback.
@mcp.tool()
async def facebook_page_info() -> dict:
    """Return information about the Facebook Page connected through the optional Graph API."""
    return await meta.page_info()


@mcp.tool()
async def facebook_create_text_draft(message: str) -> dict:
    """Save a text post as a Graph API draft; this does not publish anything."""
    if not message.strip():
        raise ValueError("message cannot be empty")
    draft_id = store.create("text", {"message": message})
    return {"draft_id": draft_id, "status": "draft", "message": message}


@mcp.tool()
async def facebook_create_photo_draft(image_url: str, caption: str = "") -> dict:
    """Save a public HTTPS image URL as a Graph API draft."""
    if not image_url.startswith("https://"):
        raise ValueError("image_url must be an HTTPS URL")
    draft_id = store.create("photo", {"image_url": image_url, "caption": caption})
    return {"draft_id": draft_id, "status": "draft", "image_url": image_url, "caption": caption}


@mcp.tool()
async def facebook_get_draft(draft_id: str) -> dict:
    """Inspect an existing Graph API draft."""
    draft = store.get(draft_id)
    if not draft:
        raise ValueError("Draft not found")
    return draft


@mcp.tool()
async def facebook_publish_draft(draft_id: str, confirm_publish: bool = False) -> dict:
    """Publish an existing Graph API draft after explicit confirmation."""
    if confirm_publish is not True:
        return {"status": "approval_required"}
    draft = store.get(draft_id)
    if not draft or draft["status"] != "draft":
        raise ValueError("Draft not found or not publishable")
    if draft["kind"] == "text":
        result = await meta.publish_text(draft["payload"]["message"])
    elif draft["kind"] == "photo":
        result = await meta.publish_photo(draft["payload"]["image_url"], draft["payload"]["caption"])
    else:
        raise ValueError("Unsupported draft type")
    if not store.mark_published(draft_id, result):
        raise RuntimeError("Draft state changed during publication; verify the Page before retrying.")
    return {"status": "published", "draft_id": draft_id, "meta_result": result}


@mcp.tool()
async def facebook_get_recent_posts(limit: int = 10) -> dict:
    """List recently published posts through the optional Graph API (maximum 25)."""
    if not 1 <= limit <= 25:
        raise ValueError("limit must be between 1 and 25")
    return await meta.recent_posts(limit)


register_browser_tools(mcp)

@mcp.tool()
async def nexora_autopilot_status() -> dict:
    """Show AI provider configuration, schedule, daily limit, and recent publishing runs."""
    return autopilot.status()


@mcp.tool()
async def nexora_autopilot_run_now() -> dict:
    """Generate and publish one AI-written post now, subject to autopilot and daily-limit safeguards."""
    return await autopilot.run_now()


app = mcp.http_app(transport="streamable-http")
app.add_middleware(BearerTokenMiddleware, token=settings.mcp_bearer_token)

_scheduler_task = None


async def _start_scheduler():
    global _scheduler_task
    if autopilot.enabled:
        _scheduler_task = asyncio.create_task(autopilot.serve())


async def _stop_scheduler():
    if _scheduler_task:
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass


app.add_event_handler("startup", _start_scheduler)
app.add_event_handler("shutdown", _stop_scheduler)
