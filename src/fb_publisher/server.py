from fastmcp import FastMCP

from .config import Settings
from .meta import MetaClient
from .security import BearerTokenMiddleware
from .store import DraftStore

settings = Settings.from_env()
settings.validate_server()
meta = MetaClient(settings.meta_page_id, settings.meta_page_access_token, settings.graph_version)
store = DraftStore(settings.database_path)

mcp = FastMCP(
    name="Facebook Page Publisher",
    instructions=(
        "Manage drafts and publish to the single Facebook Page configured on this server. "
        "Always create a draft first. Publishing requires confirm_publish=true. "
        "Never ask the user to paste access tokens into chat."
    ),
)


@mcp.tool()
async def facebook_page_info() -> dict:
    """Return information about the Facebook Page connected to this server."""
    return await meta.page_info()


@mcp.tool()
async def facebook_create_text_draft(message: str) -> dict:
    """Save a text post as a draft. This does not publish anything."""
    if not message.strip():
        raise ValueError("message cannot be empty")
    draft_id = store.create("text", {"message": message})
    return {"draft_id": draft_id, "status": "draft", "message": message}


@mcp.tool()
async def facebook_create_photo_draft(image_url: str, caption: str = "") -> dict:
    """Save a public HTTPS image URL and caption as a draft; nothing is published."""
    if not image_url.startswith("https://"):
        raise ValueError("image_url must be an HTTPS URL")
    draft_id = store.create("photo", {"image_url": image_url, "caption": caption})
    return {"draft_id": draft_id, "status": "draft", "image_url": image_url, "caption": caption}


@mcp.tool()
async def facebook_get_draft(draft_id: str) -> dict:
    """Inspect a draft before publication."""
    draft = store.get(draft_id)
    if not draft:
        raise ValueError("Draft not found")
    return draft


@mcp.tool()
async def facebook_publish_draft(draft_id: str, confirm_publish: bool = False) -> dict:
    """Publish a draft. Requires confirm_publish=true as an explicit approval gate."""
    if confirm_publish is not True:
        return {"status": "approval_required", "message": "Review the draft, then call again with confirm_publish=true to publish."}
    draft = store.get(draft_id)
    if not draft:
        raise ValueError("Draft not found")
    if draft["status"] != "draft":
        raise ValueError(f"Draft cannot be published; current status is {draft['status']}")
    if draft["kind"] == "text":
        result = await meta.publish_text(draft["payload"]["message"])
    elif draft["kind"] == "photo":
        result = await meta.publish_photo(draft["payload"]["image_url"], draft["payload"]["caption"])
    else:
        raise ValueError("Unsupported draft type")
    if not store.mark_published(draft_id, result):
        raise RuntimeError("Draft state changed during publication; check the Page before retrying.")
    return {"status": "published", "draft_id": draft_id, "meta_result": result}


@mcp.tool()
async def facebook_get_recent_posts(limit: int = 10) -> dict:
    """List recently published posts on the connected Page (maximum 25)."""
    if not 1 <= limit <= 25:
        raise ValueError("limit must be between 1 and 25")
    return await meta.recent_posts(limit)


app = mcp.http_app(transport="streamable-http")
app.add_middleware(BearerTokenMiddleware, token=settings.mcp_bearer_token)
