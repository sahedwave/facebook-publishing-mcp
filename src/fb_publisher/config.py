from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    mcp_bearer_token: str
    meta_page_id: str
    meta_page_access_token: str
    graph_version: str
    database_path: str
    host: str
    port: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            mcp_bearer_token=os.environ.get("MCP_BEARER_TOKEN", ""),
            meta_page_id=os.environ.get("META_PAGE_ID", ""),
            meta_page_access_token=os.environ.get("META_PAGE_ACCESS_TOKEN", ""),
            graph_version=os.environ.get("META_GRAPH_VERSION", "v23.0"),
            database_path=os.environ.get("DATABASE_PATH", "data/publisher.sqlite3"),
            host=os.environ.get("HOST", "0.0.0.0"),
            port=int(os.environ.get("PORT", "8000")),
        )

    def validate_server(self) -> None:
        if len(self.mcp_bearer_token) < 32:
            raise RuntimeError("MCP_BEARER_TOKEN must be a random secret of at least 32 characters.")
