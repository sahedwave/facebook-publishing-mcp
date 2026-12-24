import httpx


class MetaAPIError(RuntimeError):
    pass


class MetaClient:
    def __init__(self, page_id: str, access_token: str, version: str):
        self.page_id = page_id
        self.access_token = access_token
        self.base = f"https://graph.facebook.com/{version}"

    def _credentials(self):
        if not self.page_id or not self.access_token:
            raise MetaAPIError(
                "Facebook is not connected yet. Configure META_PAGE_ID and "
                "META_PAGE_ACCESS_TOKEN in the server environment."
            )

    async def request(self, method: str, path: str, **kwargs):
        self._credentials()
        params = kwargs.pop("params", {})
        params["access_token"] = self.access_token
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(
                method, f"{self.base}/{path.lstrip('/')}",
                params=params, **kwargs
            )
        try:
            data = response.json()
        except ValueError:
            data = {"message": response.text[:500]}
        if response.is_error or "error" in data:
            detail = data.get("error", {}).get("message", data)
            raise MetaAPIError(f"Meta Graph API error: {detail}")
        return data

    async def page_info(self):
        return await self.request("GET", self.page_id, params={"fields": "id,name,category,link"})

    async def publish_text(self, message: str):
        return await self.request("POST", f"{self.page_id}/feed", data={"message": message})

    async def publish_photo(self, image_url: str, caption: str):
        return await self.request(
            "POST", f"{self.page_id}/photos",
            data={"url": image_url, "caption": caption}
        )

    async def recent_posts(self, limit: int = 10):
        return await self.request(
            "GET", f"{self.page_id}/published_posts",
            params={"fields": "id,message,created_time,permalink_url", "limit": limit}
        )
