# Gemini Managed Agents API & CLI Reference

Reference for provisioning and managing **Gemini Managed Agents** (`v1beta`) via the `gemini-api` CLI and the `google-genai` Python SDK.

> **CLI & SDK version note:**
> - `gemini-api` v0.7.0 `triggers` supports `list`, `get`, `run`, `list-executions`, `update`, and `delete`, **not** `triggers create`. Always create cron triggers via the generated Python script (`client.triggers.create(...)`) or REST `POST https://generativelanguage.googleapis.com/v1beta/triggers`. Check `gemini-api triggers --help` on newer CLI versions before assuming `triggers create` exists.
> - The `google-genai` Python SDK lacks `client.agents.update`, so `provision_managed_agent.py provision --update` sends REST `PATCH /v1beta/agents/{id}` (without `"id"` in the body) and skips creating a duplicate cron trigger unless `--create-trigger` is passed.

---

## Base Agent & Model Selection

- **Default base agent:** `antigravity-preview-09-2026` (general-purpose Linux sandbox with code execution, file operations, Google Search, and URL context).
- **Model lock-in:** When saving a managed agent via `agents.create`, `agent_config.model` is locked to the created agent and **cannot** be overridden at interaction time. Pick the model carefully before provisioning.

| Model | `agent_config.model` | Best for |
| --- | --- | --- |
| Gemini 4 Hydrogen *(default)* | `gemini-4-hydrogen` | Everyday coding and agentic workflows with speed and efficiency |
| Gemini 4 Carbon | `gemini-4-carbon` | Complex software engineering, deep reasoning, long-horizon tasks |
| Gemini 4 Argon | `gemini-4-argon` | Efficient frontier reasoning with lower token spend per turn |
| Gemini 4 Neon | `gemini-4-neon` | Frontier intelligence with fast end-to-end completion |
| Gemini 3.8 Flash | `gemini-3.8-flash` | Balanced reasoning, coding, and tool use |
| Gemini 3.6 Flash | `gemini-3.6-flash` | Balanced general agentic workflows |
| Gemini 3.5 Flash-Lite | `gemini-3.5-flash-lite` | Low-latency, cost-sensitive checks, triage, and formatting |

### Reserved Agent ID Prefixes

Agent IDs must match `^[a-z0-9][a-z0-9_-]*$`, be unique within the project, and must **not** start with any of the following prefixes (case-insensitive):

`antigravity-`, `veo-`, `omni-`, `lyria-`, `imagen-`, `gemma-`, `gemini-`, `google-`, `youtube-`, `android-`, `chrome-`, `pixel-`, `waze-`, `fitbit-`, `nest-`, `kaggle-`.

---

## `gemini-api` CLI Commands (v0.7.0)

Always prefer `--dry-run` before mutating resources, and never print secret values.

### Authentication check

```sh
gemini-api whoami -o json
```

Credentials resolve in order: `--api-key`/`--access-token` flags → `GEMINI_API_KEY`/`GEMINI_ACCESS_TOKEN` env vars → OS keychain → `~/.config/gemini-api/config.yaml`.

### Agents

```sh
# List / inspect
gemini-api agent list --page-size 10 -o json
gemini-api agent get <agent-id> -o json

# Dry-run & create
gemini-api agent create --body @agent.json --dry-run
gemini-api agent create --body @agent.json -o json
# Or with flags:
gemini-api agent create --id <agent-id> --base-agent antigravity-preview-09-2026 \
  --description "..." --system-instruction "..." \
  --agent-config '{"type":"antigravity","model":"gemini-4-hydrogen"}'

# Update / delete
gemini-api agent update <agent-id> --body @agent.json -o json
gemini-api agent delete <agent-id>

# One-shot background run & status poll
RUN_ID=$(gemini-api agent run "<prompt>" --agent <agent-id> --background --jq '.id')
gemini-api agent status "$RUN_ID" -o json
```

### Credentials

Stored credentials are **write-only**; once created, secret values are never returned by any API endpoint.

```sh
# List / inspect metadata (never exposes secrets)
gemini-api credentials list -o json
gemini-api credentials get <credential-id> -o json

# Create bearer token credential (read secret from env var via jq, never hardcode)
jq -n --arg token "$GITHUB_TOKEN" \
  '{id: "github-production", type: "bearer_token", token: $token}' \
  | gemini-api credentials create --body @-

# Create environment variable credential (always include injection_location and scope trusted_domains!)
jq -n --arg value "$SLACK_BOT_TOKEN" \
  '{id: "slack-bot-token", type: "environment_variable", value: $value, injection_location: "header", trusted_domains: ["slack.com"]}' \
  | gemini-api credentials create --body @-

# Update / delete
gemini-api credentials update <credential-id> --body @-
gemini-api credentials delete <credential-id>
```

### Environments

```sh
gemini-api environments list --page-size 10 -o json
gemini-api environments get <env-id> -o json
gemini-api environments create --body @environment.json --dry-run
gemini-api environments files list -e <env-id> -r
gemini-api environments files download <env-id> <path> --out ./<local-file>
gemini-api environments delete <env-id>
```

### Triggers (Day-2 Management)

```sh
gemini-api triggers list -o json
gemini-api triggers get <trigger-id> -o json
gemini-api triggers run <trigger-id> -o json
gemini-api triggers list-executions <trigger-id> -o json
gemini-api triggers update <trigger-id> --status paused -o json
gemini-api triggers update <trigger-id> --status active -o json
gemini-api triggers delete <trigger-id>
```

### Creating a Cron Trigger (REST fallback when CLI lacks `triggers create`)

Prefer running the generated Python script (`uv run automations/<agent-id>/provision.py provision`). If using REST directly:

```sh
curl -sSf -X POST "https://generativelanguage.googleapis.com/v1beta/triggers" \
  -H "Content-Type: application/json" \
  -H "x-goog-api-key: $GEMINI_API_KEY" \
  -d @trigger.json
```

---

## Canonical `v1beta` JSON Shapes

### Agent (`POST /v1beta/agents`)

```json
{
  "id": "pr-triage-bot",
  "description": "Triages open pull requests and flags failing checks.",
  "base_agent": "antigravity-preview-09-2026",
  "agent_config": {
    "type": "antigravity",
    "model": "gemini-4-hydrogen"
  },
  "system_instruction": "You are a concise engineering automation agent.",
  "tools": [
    { "type": "code_execution" },
    { "type": "google_search" },
    { "type": "url_context" }
  ],
  "base_environment": {
    "type": "remote",
    "sources": [
      {
        "type": "repository",
        "source": "https://github.com/my-org/my-repo",
        "target": "/workspace/repo"
      },
      {
        "type": "inline",
        "target": ".agents/AGENTS.md",
        "content": "Always summarize findings in a Markdown table."
      },
      {
        "type": "inline",
        "target": ".agents/skills/report/SKILL.md",
        "content": "---\nname: report\n---\n# Report Skill\n..."
      }
    ],
    "network": {
      "allowlist": [
        { "domain": "api.github.com", "credential": "github-production" },
        { "domain": "github.com", "credential": "github-production" },
        { "domain": "*" }
      ]
    },
    "env": {
      "APP_ENV": "production",
      "SLACK_BOT_TOKEN": { "credential": "slack-bot-token" }
    }
  }
}
```

### Environment Configuration Notes

- **`type`:** Always `"remote"` (or pass an existing `environment_id` string).
- **`sources`:** Supports `repository` (Git URL), `gcs` (`gs://bucket/prefix`), and `inline` (target + content, ideal for `.agents/AGENTS.md` and `.agents/skills/<name>/SKILL.md`).
- **`network.allowlist`:** Rules apply at the egress proxy. Prefer `{"domain": "...", "credential": "<cred-id>"}` over inline `transform` headers so secrets never sit in agent or trigger configs. Include `{"domain": "*"}` only if unrestricted unauthenticated egress is intentionally required; omit it for strict domain lock-down.
- **`env`:** Accepts plaintext string config values (e.g., `"NODE_ENV": "production"`) alongside credential references (`{"credential": "<cred-id>"}`). Credential references inject a `__GEMINI_CRED_<id>__` placeholder that the egress proxy replaces only for domains listed in that credential's `trusted_domains`.

### Credential Types (`POST /v1beta/credentials`)

| Type | Fields | Injection behavior |
| --- | --- | --- |
| `bearer_token` | `id`, `token`, optional `header_name` (default `Authorization`), optional `prefix` (default `Bearer`) | Egress proxy injects header on allowlisted domains |
| `oauth2` | `id`, `client_id`, `client_secret`, `refresh_token`, token URL fields | Egress proxy refreshes and injects token |
| `environment_variable` | `id`, `value`, `injection_location`, `trusted_domains` | Injects `__GEMINI_CRED_<id>__` placeholder; substituted only for `trusted_domains` |

### Remote MCP Server Tool

Only **remote streamable HTTP** MCP servers are supported (local `stdio` servers are ineligible). `name` must match `^[a-z0-9_-]+$` (strictly lowercase).

```json
{
  "type": "mcp_server",
  "name": "linear",
  "url": "https://mcp.linear.app/mcp",
  "credential": "linear-api-token",
  "allowed_tools": [
    {
      "tools": ["list_issues", "get_issue"]
    }
  ]
}
```

### Trigger (`POST /v1beta/triggers`)

Triggers are **cron-only** natively and start in `active` status. Each execution reuses the same sandbox environment, so state stored under `/workspace/` persists across runs.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `schedule` | string | Yes | Standard 5-field cron expression (e.g., `0 9 * * 1-5`) |
| `time_zone` | string | Yes | IANA time zone (e.g., `America/New_York`, `UTC`; never `PST` or raw offset) |
| `display_name` | string | No | Human-readable trigger name |
| `max_consecutive_failures` | integer | No | Auto-pause threshold (default: `5`) |
| `execution_timeout_seconds` | integer | No | Per-run timeout in seconds (default: `600`) |
| `interaction` | object | Yes | `CreateInteractionRequest` (`agent`, `input`, optional `environment`, optional `tools`) |

Key response fields: `id`, `status` (`active`, `paused`, or `error`), `next_run_time` (ISO 8601), `consecutive_failure_count`.

### Terminal Interaction Statuses

`completed`, `failed`, `cancelled`, `incomplete`, `budget_exceeded`. Non-terminal: `queued`, `in_progress`, `requires_action`, `requires_continuation`.

Note: The Gemini **Webhooks API** (`/v1beta/webhooks`) is for *outbound* completion callbacks (e.g., batch events), not inbound event triggers for agents. Use the **GitHub Actions** or **Cloud Run** bridge templates in [templates.md](./templates.md) for inbound event-driven runs.
