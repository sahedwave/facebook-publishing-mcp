# Nexora AI Publisher

A self-hosted, persistent cloud-browser agent controlled through MCP by compatible AI clients. It operates the owner's logged-in Facebook browser; it does not require a Meta Developer App for the browser-control path.

## Current branch

See [Cloud Browser Deployment](docs/CLOUD_BROWSER_DEPLOYMENT.md) for the Docker/VPS architecture, persistent browser profile, private desktop login, security configuration, and known limitations.

## Quick start

1. Provision a Linux VPS with Docker Compose and a persistent disk.
2. Point two DNS names to the VPS: one for the MCP endpoint and one for the private browser desktop.
3. Copy `.env.example` to `.env`, set strong secrets, domains, and a Caddy password hash.
4. Run `docker compose up -d --build`.
5. Open the desktop domain, authenticate, and complete Facebook login/2FA yourself.
6. Confirm the correct Page is active. Keep `AUTO_PUBLISH_ENABLED=false` while testing.
7. Connect ChatGPT/Claude separately to `https://MCP_DOMAIN/mcp` using Streamable HTTP and the bearer secret.
8. Enable autonomous posting only after the Page and posting flow have been tested.

## MCP browser tools

- `nexora_browser_status`
- `nexora_browser_open`
- `nexora_browser_inspect`
- `nexora_browser_click`
- `nexora_browser_fill`
- `nexora_browser_screenshot`
- `nexora_publish_post`

The earlier Graph API tools remain as an optional fallback. No Facebook password, cookies, or access tokens should be pasted into an AI conversation.

## Scope and limitations

The optional text autopilot and local-time scheduler are included. Set an OpenAI or Anthropic API key, model, and schedule to enable it. Consumer ChatGPT/Claude subscriptions do not provide API credits. Image generation, analytics ingestion, and automatic comment/reply management are not implemented yet. A hosted VPS and one-time Facebook login are still required. Facebook UI changes can break selectors. The owner must handle login challenges, 2FA, CAPTCHA, and checkpoints. A post submission is not considered verified until it appears on the Page.

Use responsibly and comply with Meta's current terms, automation restrictions, and rate limits.
