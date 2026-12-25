# Nexora Cloud Browser Agent

This branch adds a persistent Chromium controller to the existing MCP server. It is a self-hosted browser automation service, not a Meta Graph API integration.

## Important deployment requirements

- A Linux VM/container host with a **persistent volume** mounted at `/data`.
- Chromium started with remote debugging bound to loopback only (`127.0.0.1:9222`).
- A private interactive desktop (for example, noVNC behind HTTPS and strong authentication) so the owner can complete the first Facebook login and any 2FA/CAPTCHA challenge.
- The MCP service must be reachable only over HTTPS and protected by a random `MCP_BEARER_TOKEN`.
- Never expose port 9222 publicly. Never copy cookies, browser profile files, passwords, or session tokens into AI chat or Git.

## Environment

```env
MCP_BEARER_TOKEN=<random secret, 32+ characters>
BROWSER_CDP_URL=http://127.0.0.1:9222
FACEBOOK_PAGE_URL=https://www.facebook.com/<your-page>
AUTO_PUBLISH_ENABLED=false
```

Set `FACEBOOK_PAGE_URL` to the exact Page URL (not the home feed or personal profile). The publisher refuses to post until this is set to a non-root Page URL. Keep `AUTO_PUBLISH_ENABLED=false` while testing. After the owner has logged in, confirmed the correct Page is active, and tested the composer, set it to `true` to permit AI-initiated publishing.

## Chromium process

The browser must run with a persistent profile on the mounted volume, for example:

```bash
chromium --no-sandbox --disable-dev-shm-usage \
  --user-data-dir=/data/chromium-profile \
  --remote-debugging-address=127.0.0.1 \
  --remote-debugging-port=9222 \
  --no-first-run
```

The included Docker image starts Chromium inside Xvfb and serves noVNC on the internal port 6080. The Caddy desktop hostname proxies that service over HTTPS with HTTP Basic Authentication; the VNC session also has its own password. The browser profile is persisted in the named Docker volume. Do not publish the CDP port.

## VPS deployment

1. Create a Linux VPS with Docker Compose and enough disk for a persistent browser profile.
2. Point the MCP and desktop DNS names at the VPS public IP. Allow inbound TCP 80 and 443 only; keep 9222 and 6080 private behind Caddy.
3. Copy `.env.example` to `.env`. Set `MCP_BEARER_TOKEN` to a random 32+ character secret, set a strong `VNC_PASSWORD`, and configure both hostnames.
4. Generate the Caddy Basic Auth hash with `docker run --rm caddy:2 caddy hash-password --plaintext 'your-long-password'` and set `DESKTOP_PASSWORD_HASH`.
5. Run `docker compose up -d --build`.
6. Open `https://DESKTOP_DOMAIN/vnc.html?autoconnect=true`, enter the VNC password, and complete Facebook login/2FA yourself. The desktop hostname also requires the Caddy username/password.
7. Connect each AI client to `https://MCP_DOMAIN/mcp` with Streamable HTTP and the bearer token.
8. Keep both automation flags false until you verify the logged-in Page and manually test the composer. Then enable the flags deliberately.

The VNC protocol has legacy password limitations; use a unique password, keep the desktop behind Caddy Basic Auth, and do not expose the container's 6080 or Chromium's 9222 directly.

## MCP tools

- `nexora_browser_status`
- `nexora_browser_open`
- `nexora_browser_inspect`
- `nexora_browser_click`
- `nexora_browser_fill`
- `nexora_browser_screenshot`
- `nexora_publish_post`

The generic controls are intentionally limited to Facebook/Meta HTTPS origins and exact accessible labels. The publish tool refuses to run unless `AUTO_PUBLISH_ENABLED=true`. It accepts text and an optional public HTTPS image URL (JPEG/PNG/WebP, max 12 MB).

## Known limitations

- Facebook frequently changes its UI. The composer automation uses accessible labels and may need selector maintenance.
- CAPTCHA, 2FA, login alerts, Page-role changes, and account checkpoints require the owner to intervene. The agent must not bypass these controls.
- A successful click is not proof of publication. Verify the post in the Page feed before retrying to avoid duplicates.
- The included scheduler generates and submits text-only posts when explicitly enabled. It does not yet include image generation, analytics ingestion, or automatic comment/reply management. A hosted VPS and provider API credentials are still required.
- Automated activity must comply with Meta's current terms and rate limits. Use low volume and monitor the Page.

## Local development

Install the package and Playwright browser, then start Chromium with the command above. Install Playwright's Chromium build with `playwright install chromium` if using the Playwright-managed browser rather than system Chromium.

## AI autopilot configuration

The scheduler is optional and disabled by default. To enable scheduled AI-generated text posts, configure:

```env
AUTOPILOT_ENABLED=true
AUTO_PUBLISH_ENABLED=true
AI_PROVIDER=openai
AI_API_KEY=<provider API key>
AI_MODEL=<model available to your API account>
TIMEZONE=Asia/Dhaka
POST_TIMES=10:00,19:00
DAILY_POST_LIMIT=2
CONTENT_CATEGORIES=Islamic reflections,science,history,interesting facts,entertainment
```

For Anthropic, set `AI_PROVIDER=anthropic` and use an Anthropic API key/model. The scheduler calls the provider API directly; a ChatGPT or Claude consumer subscription does not automatically include API usage. API usage and hosting may incur charges.

The scheduler creates one post per configured local-time slot, enforces the daily limit, records each slot in SQLite to avoid duplicate attempts after restarts, and stores failed attempts for inspection. It generates text-only posts. Image generation, analytics, and automatic comment/reply management are not implemented in this branch.

Connect clients to MCP and call `nexora_autopilot_status` to inspect configuration. `nexora_autopilot_run_now` requests one immediate AI-generated post and obeys the same daily limit. Do not enable the scheduler until you have tested the logged-in browser, verified the correct Page, and checked the content policy.
