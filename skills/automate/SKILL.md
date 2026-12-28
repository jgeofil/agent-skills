---
name: automate
description: Interactively design, validate, provision, and verify Gemini Managed Agents automations using the gemini-api CLI and a reusable Python script, with trigger choices for cron-only (Gemini Triggers API), GitHub Actions bridges, or Cloud Run webhook receivers.
---

# Create Gemini Managed Agent Automation (Interactive)

Use this skill when the user wants to design, build, schedule, or provision a **Gemini Managed Agent** automation (`antigravity-preview-09-2026`) — either recurring on a cron schedule or event-driven via a GitHub Actions or Cloud Run bridge.

**Disambiguation.** "Automation" can mean many things (plain shell scripts, local Antigravity sidecar schedules, non-agent CI pipelines, dbt, browser automation). Confirm that **Gemini Managed Agents** is the intended surface before starting the flow; route to the named surface when the user asks for something else.

## House Rules

- **Plain language in chat.** Keep conversation concise and readable; avoid dumping raw JSON payloads, internal API flags, or proto details unless the user asks for them.
- **Zero-secret rule.** Never ask the user to paste API keys or tokens into chat, never print/echo raw secret values, and never hardcode secrets in generated scripts, workflows, or configs. Always use **Gemini Managed Credentials** + `environment.network.allowlist`, **GitHub Actions Secrets**, or **Google Cloud Secret Manager**.
- **Always emit the reusable Python script.** In addition to CLI provisioning via `gemini-api`, always generate `automations/<agent-id>/provision.py` (adapted from [provision_managed_agent.py](./scripts/provision_managed_agent.py)) + `automation.json` so the user can version-control, dry-run, re-provision, test, pause, or delete the automation later.
- **Repo file references.** Only mount or reference repository files that are committed on the target branch. To pass local instructions or skills that are not committed, inline them via `environment.sources` (`type: "inline"`, targeting `.agents/AGENTS.md` or `.agents/skills/<name>/SKILL.md`).
- **Explicit approval before mutating cloud resources.** Never create/update/delete live agents, triggers, credentials, or deployments without showing the draft table + dry-run preview and receiving explicit confirmation.

## Execution Spine (Stages 0–5)

### Stage 0 — Readiness Check (silent)

Check available tools without narrating raw diagnostics unless something is missing:

1. `which gemini-api` and `gemini-api whoami -o json` (never print secret values).
2. `which uv` (needed for running the generated PEP 723 Python script and GH Actions template).
3. As relevant to the chosen trigger mode: `gh auth status` (GitHub repos / GH Actions) or `gcloud projects list --limit=1 --quiet` (Cloud Run).

Do **not** block if `gemini-api` is missing — offer to install it or proceed by generating the Python script and artifacts for later execution. Note the **`gemini-api` v0.7.0 caveat**: the CLI handles agents, credentials, environments, and day-2 trigger management (`list`/`get`/`run`/`update`/`delete`), **not** `triggers create`. Cron trigger creation always goes through the generated Python script (`client.triggers.create`) or REST `POST /v1beta/triggers`. See [api-and-cli.md](./references/api-and-cli.md).

### Stage 1 — Intent Capture & Trigger Mode Choice

If the prompt is missing 2+ of `{what kicks it off, what should happen, what outcome}`, send one short plain-chat message asking for a 1–2 sentence description and wait.

Then ask the user to choose the trigger architecture (use `ask_question` when available):

1. **Cron-only (Gemini Triggers API)** *(Recommended for recurring or polling jobs)* — Runs directly on Google's managed scheduler with a persistent `/workspace/` sandbox across runs.
2. **GitHub Actions bridge** — Triggers the saved managed agent on GitHub PR, push, comment, issue, or CI events (`.github/workflows/<agent-id>.yml`).
3. **Cloud Run webhook receiver** — Triggers the saved managed agent from Slack, Linear, PagerDuty, Sentry, or custom HTTP webhooks with HMAC-SHA256 verification.

### Stage 2 — Proactive Discovery & Completeness Gates

Before asking follow-up questions, discover what you can:

- **Repos:** `gh repo view --json nameWithOwner,defaultBranchRef` (or scoped `gh search repos` / `gh repo list <owner>`). Present: 1 match → inline confirm; 2 → inline either/or; 3+ → structured single-select.
- **Existing Gemini resources** (when `gemini-api` is configured): `gemini-api agent list --page-size 10 -o json`, `gemini-api credentials list -o json`, and `gemini-api triggers list -o json`.
- **Connected integration MCPs / local timezone:** Check available MCPs and host IANA timezone before asking.

Enforce these gates before showing the draft table:

| Gate | Requirement |
| --- | --- |
| **Agent ID** | Matches `^[a-z0-9][a-z0-9_-]*$`, unique in project, does **not** start with any reserved prefix (`antigravity-`, `gemini-`, `google-`, etc. — full list in [api-and-cli.md](./references/api-and-cli.md)). |
| **Model** | Choose from the supported models (`gemini-4-hydrogen` default). Remind the user that `agent_config.model` is **locked at creation time** on saved agents. |
| **Trigger** | **Cron:** 5-field cron expression + valid IANA timezone (never `PST` or raw offset). **GH Actions:** exact event types + minimal `permissions:`. **Cloud Run:** webhook source + GCP project/region + signature verification header. |
| **MCP servers** | Remote **streamable HTTP** `https://` endpoints only (local stdio servers are ineligible). `name` must be strictly lowercase `^[a-z0-9_-]+$`. |
| **Credentials & egress allowlist** | Prefer Gemini Managed Credential IDs attached to `environment.network.allowlist` (or `environment.env` with `trusted_domains`). Avoid inline `transform` headers. Ensure every domain the agent needs (repo host, APIs, MCP URL) is covered. |

### Stage 3 — Plain-Language Draft Table & Approval

Present a compact Markdown table before writing artifacts or calling mutating APIs:

| Draft field | Planned configuration |
| --- | --- |
| Agent ID & description | `<id>` — plain-language purpose |
| Base agent & model | `antigravity-preview-09-2026` (`<model>`, locked on save) |
| Trigger mode & config | `cron` (schedule + IANA zone) / `github-actions` (events) / `cloud-run` (source + region) |
| Sources & repo scope | Git repos, GCS buckets, or inline `.agents/` files |
| Tools & remote MCP | Built-in tools + any remote HTTPS MCP servers |
| Credentials & allowlist | Credential IDs + egress domains (no secret values) |
| Instructions summary | Behavior & expected output / persistent `/workspace/` state |
| Artifacts to generate | `automations/<agent-id>/provision.py`, `automation.json`, plus any bridge files |
| Manual follow-ups | Missing credentials, GitHub/Secret Manager secrets, or webhook registration |

Ask for approval and whether to **provision live after dry-run/test** or **generate files only**.

### Stage 4 — Generate Python Script & Bridge Artifacts

Use [templates.md](./references/templates.md) and [provision_managed_agent.py](./scripts/provision_managed_agent.py):

1. Copy [provision_managed_agent.py](./scripts/provision_managed_agent.py) to `automations/<agent-id>/provision.py` (keep executable bit `chmod +x`).
2. Write `automations/<agent-id>/automation.json` (or embed it into `INLINE_SPEC` inside `provision.py` if the user wants a single portable file).
3. If `trigger_mode == "github-actions"`: write `.github/workflows/<agent-id>.yml` using canonical `runs-on: ubuntu-latest`, minimal `permissions:`, `concurrency:`, and `astral-sh/setup-uv`.
4. If `trigger_mode == "cloud-run"`: scaffold `automations/<agent-id>/cloud_run/` (`main.py`, `pyproject.toml`, `Procfile`, `.gcloudignore`).

### Stage 5 — Verification Loop

Run these steps in order:

1. **Validate & Preview (`dry-run`)** — Offline, no secrets required:
   ```sh
   uv run automations/<agent-id>/provision.py --config automations/<agent-id>/automation.json validate
   uv run automations/<agent-id>/provision.py --config automations/<agent-id>/automation.json dry-run
   ```
   When `gemini-api` is installed, also preview agent creation with `gemini-api agent create --body @agent.json --dry-run`. Show the user a concise summary of the redacted payloads.
2. **Verify Credentials & Allowlist** — Run `gemini-api credentials list -o json` (or let `provision` check automatically). If any referenced credential ID is missing, print the exact safe `jq -n --arg ... | gemini-api credentials create --body @-` command reading from an env var (see [api-and-cli.md](./references/api-and-cli.md)) and wait for the user to create it.
3. **Optional One-Shot Test Interaction** *(Recommended)* — Before activating recurring execution, run:
   ```sh
   uv run automations/<agent-id>/provision.py --config automations/<agent-id>/automation.json test
   ```
   Confirm `status: "completed"` and verify sources, credentials, allowlist, and output quality. Fix any issues before proceeding.
4. **Provision (after explicit confirmation)**:
   - Provision the managed agent via `gemini-api agent create` (or `uv run ... provision`).
   - For **cron-only**, create the trigger via `uv run automations/<agent-id>/provision.py --config automations/<agent-id>/automation.json provision` (pass `--paused` if the user wants it created paused first; `--update` updates an existing agent via REST `PATCH /v1beta/agents/{id}` and skips creating a duplicate cron trigger unless `--create-trigger` is passed).
   - For **github-actions**, note that the user must add `GEMINI_API_KEY` to repository secrets before pushing the workflow.
   - For **cloud-run**, provide or run (with confirmation) the Secret Manager + `gcloud run deploy` commands from [templates.md](./references/templates.md), then verify `/healthz`.
5. **Live Verification & Final Report**:
   - Verify live state: `gemini-api agent get <agent-id> -o json` and (for cron) `gemini-api triggers get <trigger-id> -o json`.
   - Optionally trigger a live smoke test with `gemini-api triggers run <trigger-id>` and inspect `gemini-api triggers list-executions <trigger-id>`.
   - Report clearly:
     - All generated file paths.
     - Live `agent.id` (and `trigger.id`, `status`, `next_run_time` with timezone for cron).
     - Any remaining manual steps (secret setup, webhook registration).
     - Day-2 commands using either `gemini-api` or `automations/<agent-id>/provision.py` (`status`, `run-now`, `pause`, `resume`, `delete`).

## References

- [api-and-cli.md](./references/api-and-cli.md) — Gemini Managed Agents `v1beta` schemas, reserved prefixes, models, `gemini-api` CLI commands, and v0.7.0 `triggers create` caveat.
- [templates.md](./references/templates.md) — Sample `automation.json` specs, GitHub Actions workflow bridge, and Cloud Run webhook receiver bridge.
- [provision_managed_agent.py](./scripts/provision_managed_agent.py) — Standalone PEP 723 Python provisioning, validation, dry-run, test, and lifecycle script.
