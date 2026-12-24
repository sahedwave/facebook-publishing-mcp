# Facebook Publishing MCP

An approval-first MCP server for publishing to one Facebook Page through Meta's official Graph API. Designed for MCP-compatible clients such as Claude and ChatGPT.

## Capabilities

- Read connected Page information
- Create text and photo drafts
- Inspect drafts
- Publish only after explicit confirmation (`confirm_publish=true`)
- Read recent published posts

The server never stores your Facebook password. The Page access token is supplied only as a server environment secret. Never commit secrets or paste them into AI chat.

## Status and limitations

This is the initial implementation. It is not yet connected to your Facebook account or deployed. You must configure a Meta developer app, obtain the Page ID and Page access token, and provide the required permissions. Meta may require app review depending on the app's use.

The photo tool accepts a publicly fetchable HTTPS image URL; local file upload is not implemented. Video publishing, scheduled publishing, OAuth onboarding, token refresh, and automatic retries are not included yet.

The included Render configuration is a deployment starting point, not a guarantee of free 24/7 hosting. Free services may sleep and persistent storage may incur charges. Confirm current provider terms before deployment.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
```

Set environment variables (do not commit the real values):

```bash
export MCP_BEARER_TOKEN='a-long-random-secret-at-least-32-characters'
export META_PAGE_ID='your-page-id'
export META_PAGE_ACCESS_TOKEN='your-page-access-token'
export META_GRAPH_VERSION='currently-supported-version'
python -m fb_publisher
```

MCP endpoint: `http://localhost:8000/mcp`
Health endpoint: `http://localhost:8000/health`

Remote MCP requests require `Authorization: Bearer <MCP_BEARER_TOKEN>`.

## Meta setup

1. Create a Meta developer app at https://developers.facebook.com/.
2. Configure the relevant Facebook Login / Pages products in the developer dashboard.
3. Confirm your Facebook user has the necessary Page access.
4. Obtain the Page permissions required for the operations enabled. Publishing commonly requires `pages_manage_posts`; Page listing and reading may require `pages_show_list` and `pages_read_engagement`.
5. Obtain a Page access token using Meta's official OAuth/developer tools.
6. Configure `META_PAGE_ID`, `META_PAGE_ACCESS_TOKEN`, and a currently supported Graph API version as deployment secrets.
7. Test `facebook_page_info` before publishing.

Never send the Page token to ChatGPT or Claude. The token remains on the server.

## Connect MCP clients

Configure each client separately using:
- Transport: Streamable HTTP
- URL: `https://YOUR-HOST/mcp`
- Authorization: Bearer token

The exact custom MCP setup and availability differ by ChatGPT/Claude product, plan, and client version.

## Approval workflow

1. Create a draft.
2. Retrieve and review the draft.
3. Obtain the user's explicit instruction to publish.
4. Call `facebook_publish_draft` with `confirm_publish=true`.

The server is scoped to one configured Page and does not expose arbitrary Graph API calls.
