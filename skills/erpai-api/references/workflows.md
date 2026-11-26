# Workflows API (Auto-Builder)

Workflows are automations that trigger on events or schedules and execute a chain of nodes.

Base path: `/v1/auto-builder`. Every response is a `{success, data}` envelope unless noted — read `.data`, never the root.

This page is the quick reference. The full endpoint catalogue (per-node testing, run data, webhooks, run-all, locks, trash) is `../../build-workflows/references/api-endpoints.md`, and the build procedure is the `build-workflows` skill.

## List Workflows

```bash
curl -s "$BASE_URL/v1/auto-builder/workflows?appId=$APP_ID&view=list&pageSize=50" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {id, name, active}'
```

- `view=list` returns slim rows without node graphs. Without it every row carries its full graph, and an app with dozens of workflows can take over a minute to list.
- Other query params: `search` (name contains), `active=true|false`, `page` (1-based) + `pageSize` (alias `limit`, default 100), `sortBy`, `sortOrder`.
- `appId` and `scope` are mutually exclusive.

## Get Workflow

```bash
curl -s "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data'
```

Returns the full workflow: `id`, `name`, `nodes`, `connections`, `settings`, `active`, `rev`. Keep `.data` — the envelope itself is not a workflow.

## Create Workflow

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "New Order Notification",
    "description": "Send email when a new order is created",
    "nodes": [...],
    "connections": {...},
    "settings": {}
  }' | jq '.data.id'
```

Returns `201` with the created workflow under `.data`. A missing `name` or `nodes` returns `400 MISSING_PARAMETER`.

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Workflow name |
| `nodes` | array | Array of node definitions |
| `connections` | object | Node connection map |

### Node structure
```json
{
  "id": "trigger",
  "name": "Platform Trigger",
  "type": "appEventTrigger",
  "typeVersion": 2,
  "parameters": {
    "eventType": "record_created",
    "tableId": "TABLE_ID"
  },
  "position": [0, 0]
}
```

Resolve `tableId` and every other dropdown value through the dynamic-options endpoint below — never type display names.

### Connection structure
Keys are node **ids**:
```json
{
  "trigger": {
    "main": [[{"node": "action", "type": "main", "index": 0}]]
  }
}
```

## Update Workflow

Change one node with a surgical PATCH (keeps every other node and all connections):

```bash
curl -s -X PATCH "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/nodes/$NODE_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"set": {"parameters.code": "return { ok: true };"}, "ifRev": 7}'
```

Replace the whole graph with PUT — the `nodes` you send **become** the workflow, so always send the complete graph read from `GET` (`.data`), edited in full:

```bash
curl -s -X PUT "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/wf.json
```

Send `"ifRev": <rev>` with either; a stale revision returns `409 STALE_REV`. Rename only: `PATCH /workflows/$WORKFLOW_ID/name` with `{"name": "…"}`.

There is no draft/publish step: `PUT /workflows/:id/draft` and `POST /workflows/:id/publish` do not exist (404). Saving is `PUT`/`PATCH`; going live is `activate`.

## Validate

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/validate" \
  -H "Authorization: Bearer $API_KEY" | jq '.data'
```

Returns `{valid, issues:[…], cyclePath:[…]}` for the saved graph. Nothing is changed.

## Delete / Restore

```bash
curl -s -X DELETE "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID" -H "Authorization: Bearer $API_KEY"
curl -s "$BASE_URL/v1/auto-builder/workflows/trash?appId=$APP_ID" -H "Authorization: Bearer $API_KEY" | jq '.data[] | {id, name}'
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/restore" -H "Authorization: Bearer $API_KEY"
```

Delete is a soft delete; the workflow moves to the trash and restores as **inactive**.

## Activate / Deactivate

```bash
# Activate
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/activate" \
  -H "Authorization: Bearer $API_KEY"

# Deactivate
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/deactivate" \
  -H "Authorization: Bearer $API_KEY"
```

## Execute Manually

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/execute" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}' | jq '.data.id'
```

The execution id is at `.data.id`. Runs are real: every node's side effects happen.

## Get Available Node Types

```bash
curl -s "$BASE_URL/v1/auto-builder/nodes" \
  -H "Authorization: Bearer $API_KEY" | jq -r '.data[].name'
```

`name` is the on-wire `type` to put in a node. `GET /nodes/<type>` returns the full definition (properties, defaults, outputs, credentials).

## Get Node Parameter Options (dynamic)

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/nodes/$NODE_TYPE/parameters/$PARAM_NAME/options" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"appId": "'"$APP_ID"'", "tableId": "…", "operation": "…"}' | jq '.data'
```

The body is **flat**: pass the node's already-set parameters at the top level (not nested under `currentParameters`). Pick a returned `value`.

## Executions

### List Executions

```bash
curl -s "$BASE_URL/v1/auto-builder/executions/workflow/$WORKFLOW_ID?page=1&pageSize=10" \
  -H "Authorization: Bearer $API_KEY" | jq '.data.executions[] | {id, status, startTime}'
```

`pageSize` (legacy alias `limit`) defaults to 20 and is capped at 100; `status` filters. There is no workflow-independent `GET /executions` list.

### Get Execution Details

```bash
curl -s "$BASE_URL/v1/auto-builder/executions/$EXECUTION_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data'
curl -s "$BASE_URL/v1/auto-builder/workflows/$WORKFLOW_ID/runs/$EXECUTION_ID/summary" \
  -H "Authorization: Bearer $API_KEY" | jq '.data'
```

### Stop Execution

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/executions/$EXECUTION_ID/stop" \
  -H "Authorization: Bearer $API_KEY"
```

## Credentials

### List Credentials

```bash
curl -s "$BASE_URL/v1/auto-builder/credentials?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

### Create Credential

```bash
curl -s -X POST "$BASE_URL/v1/auto-builder/credentials" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "SMTP Creds",
    "type": "smtp",
    "data": {"host": "smtp.gmail.com", "port": 587, "user": "...", "password": "..."}
  }'
```

List real type names with `GET /credentials/types`. Test before use: `POST /credentials/$CRED_ID/test`.

## Gotchas

- Workflow API is on `/v1/auto-builder/`, not `/v1/app-builder/`
- `appId` is a query param for list/create, not needed for get/update/delete (workflow ID is sufficient)
- Nodes have specific `type` values — use `GET /nodes` (`.data[].name`) to discover available types
- Dynamic parameter options take the node's current parameters as a flat body
- There is no draft/publish flow — save with `PUT`/`PATCH`, go live with `activate`
- API keys are rate limited per minute; a burst returns `429 {"message":"API key rate limit exceeded","retryAfterSec":N}` — wait `retryAfterSec`, then retry
- Credentials should NEVER be hardcoded — always create credential objects and reference by ID
- See the `build-workflows/` skill directory for detailed node catalog, data flow, and examples
