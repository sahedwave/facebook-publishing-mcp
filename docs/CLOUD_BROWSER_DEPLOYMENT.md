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
FACEBOOK_PAGE_URL=https://www.facebook.com/
AUTO_PUBLISH_ENABLED=false
```

Keep `AUTO_PUBLISH_ENABLED=false` while testing. After the owner has logged in, confirmed the correct Page is active, and tested the composer, set it to `true` to permit AI-initiated publishing.

## Chromium process

The browser must run with a persistent profile on the mounted volume, for example:

```bash
chromium --no-sandbox --disable-dev-shm-usage \
  --user-data-dir=/data/chromium-profile \
  --remote-debugging-address=127.0.0.1 \
  --remote-debugging-port=9222 \
  --no-first-run
```

For a headful browser, run it inside Xvfb and provide a separately authenticated noVNC desktop. Put the noVNC endpoint behind TLS and authentication. Do not publish the CDP port.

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
- The branch does not yet contain a continuously running AI content planner/model, scheduler, analytics ingestion, or hosted deployment. MCP clients can invoke the browser tools, but true unattended AI operation also needs an AI provider key, a scheduler, a persistent queue, and a hosting account.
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
