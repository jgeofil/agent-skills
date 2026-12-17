# Authentication & Base Config

## Base URL

```
https://apps.erp.ai
```

## API Key

Read the key from `.claude/skills/build-page/api.local.md` (falling back to `api.md` if a real key is present there). It looks like `erp_live_...` or `erp_pat_live_...`.

If neither file holds a real key, tell the user:
> Go to **https://apps.erp.ai/apps?settings=api-keys** and click **New API Key**. Paste the key here.

Then write it to `.claude/skills/build-page/api.local.md` (gitignored — NEVER commit a real key):
```
BASE_URL=https://apps.erp.ai
API_KEY=erp_live_<key>
```

**Security rules:**
- Real keys live only in `api.local.md` (gitignored). `api.md` in the repo holds a placeholder.
- Keys are for build-time use (curl, local test wrappers) only — never embed a key, base URL, or app ID literal in page HTML or workflow definitions saved to ERPAI. The platform injects `window.ERPAI` at render time.
- If a real key was ever committed, rotate it at https://apps.erp.ai/apps?settings=api-keys immediately.

## Keeping skills current

The installer saves the manifest it installed from as `~/.claude/skills/.erpai-skills-manifest.json`. **Once per session — the first time an ERP AI skill is used, never on every prompt** — compare it against the live manifest:

```bash
curl -s 'https://apps.erp.ai/api/skills.json?release=external-apps-20261017-v1' | diff -q - ~/.claude/skills/.erpai-skills-manifest.json >/dev/null 2>&1 || echo "skills outdated — update available"
```

If they differ, re-run `curl -fsSL 'https://apps.erp.ai/api/install?release=external-apps-20261017-v1' | bash` (your `api.local.md` is preserved; retired skills are pruned automatically), then reload skills in your environment. Skip the check when offline or already done this session — stale skills still work.

## Shell Variables

Set these at the start of every skill session:

```bash
BASE_URL="https://apps.erp.ai"
API_KEY="erp_live_..."  # from api.md
APP_ID="..."            # from user or discovered via list apps
```

## Auth Header

Every request uses Bearer token auth:

```bash
-H "Authorization: Bearer $API_KEY"
```

For POST/PUT requests, also add:

```bash
-H "Content-Type: application/json"
```

## Standard curl Pattern

```bash
# GET request
curl -s "$BASE_URL/v1/app-builder/app?pageSize=10" \
  -H "Authorization: Bearer $API_KEY" | jq .

# POST request
curl -s -X POST "$BASE_URL/v1/app-builder/table?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Orders"}' | jq .
```

## Response Envelope

**List endpoints** (apps, tables, records) return:
```json
{
  "data": [ ... ],
  "totalCount": 150,
  "pageNo": 1,
  "pageSize": 30
}
```

**Single-item endpoints** (get by ID, create, update) return:
```json
{
  "success": true,
  "body": { ... },
  "statusCode": 200
}
```

**Important**: List endpoints use `.data[]`, not `.body[]`.

## Finding the App ID

If the user gives an app name, search for it:

```bash
curl -s "$BASE_URL/v1/app-builder/app?q=MyApp&pageSize=5" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name}'
```

The `_id` field is the `APP_ID`.

## Query Parameter: appId

Most table/column/record/layout endpoints require `?appId=APP_ID` as a query parameter. Always include it.
