---
name: erpai-api
description: Use when calling the ERP AI (app-builder) REST API directly — querying / filtering / counting / bulk-updating records in a table, reading tables / columns / schema, or hitting the engine from a code node or custom integration instead of through a build-* / manage-* task. The front door to auth + the efficient (server-side, paginated) call patterns, and the index into the references/*.md reference.
argument-hint: [what you need to do against the API — e.g. "get active subscriptions", "count orders over $1000", "bulk-update status by filter"]
allowed-tools: Read, Bash(curl *), Bash(jq *)
---

# ERP AI (app-builder) REST API

The ERP AI / Deskera platform REST API — apps, tables, columns, records, filtering, formulas, SQL, permissions, documents. This skill is the **front door**: it fixes auth and the *efficient* way to call the API, then points you at the deep per-surface reference in `references/*.md`. Load a specific `references/<topic>.md` only for the surface you're touching — don't read all of them.

> **Prefer a task skill when one fits.** To build/modify structure use `build-app` / `build-tables` / `build-columns` / `build-workflows`; to operate data use `manage-records` / `manage-documents`. Use *this* skill when you're calling the API **directly** — from a `code.executor` node (see build-workflows `references/code-node.md`), a custom integration, or an ad-hoc query — and need the exact wire shapes and the efficient patterns.

## Auth

> **Skill updates — once per session, not per prompt:** the first time an ERP AI skill is used in a session, compare `~/.Codex/skills/.erpai-skills-manifest.json` with <https://apps.erp.ai/api/skills.json?release=external-apps-20261017-v1>; if they differ, re-run `curl -fsSL 'https://apps.erp.ai/api/install?release=external-apps-20261017-v1' | bash` and reload skills. Skip if already checked this session or offline.

Same as every other erpai-builder skill — nothing new here. Set it up **once from `references/authentication.md`** (the single source of truth for the base URL, the PAT, headers, and the `{ success, data }` envelope). In short: a `erp_pat_live_…` PAT as `Authorization: Bearer …`, `appId` in the query string. This skill does **not** restate the key or base URL, so there's one place to change if auth ever moves.

## The one rule: let the engine do the work (server-side)

**Never GET a whole table and filter / scan / count / aggregate it client-side.** Records are filtered, counted, aggregated, paginated, and bulk-changed **on the server** — push the work down. This is faster, cheaper, and correct at any table size. Fetch-all-then-loop is the anti-pattern; the calls below replace it.

## Records — the calls you actually need

| Need | Call | Notes |
|---|---|---|
| **Read matching rows** | `POST /v1/app-builder/table/{tableId}/paged-record?appId=…&pageNo=1&pageSize=200` + filter body | `pageNo` **1-based**, `pageSize` max **500**. Page and stop; loop pages only if you truly need every match. |
| **Count matching** | `POST …/table/{tableId}/record/count` + filter | Don't fetch rows to count them. |
| **Sum / group / stats** | `POST …/table/{tableId}/record/aggregate` + filter | Supports `conditions` + `filterGroups`. |
| **One record** | `GET …/table/{tableId}/record/{recordId}?appId=…` | |
| **Many by id** | `POST …/table/{tableId}/record-bulk-get` | For a known id list. |
| **Create / update / delete** | `POST` / `PUT` / `DELETE …/table/{tableId}/record[-bulk]` | Bulk for N rows in one call. |
| **Change every matching row** | `PUT …/record-bulk-update-by-filter` · `POST …/record-bulk-delete-by-filter` + filter | One call — never fetch → loop → per-row write. |

**Verified filtered read** (Subscription Status = Active → 6 of 8 rows, server-side):
```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/paged-record?appId=$APP_ID&pageNo=1&pageSize=200" "${auth[@]}" \
  -d '{ "conditions": [ {"colId":"8biz","opr":"eq","value":[1],"type":"select"} ], "logicalOperator":"and" }'
# → { "totalCount":6, "pageNo":1, "pageSize":200, "data":[ {"_id":"…","cells":{ "<colId>": <value> }} ] }
```
> **Response gotcha:** rows come back **column-id-keyed under `cells`** — read `record.cells["<colId>"]`, NOT the display name. Get `colId`s from the table schema (`GET …/table/{tableId}` or `references/tables.md` / `references/columns.md`) — never guess.

**Speed knobs** (query params — refs are raw **ids** by default; expansion is an extra fetch *per ref, per row*, so opt in only when you need display values): `fetchAllRef=true` expands **every** ref (slow — avoid); `colIdsToFetchRef=a,b` expands only those; `maxFetchRefLevel=1` (default) caps depth (`2` = refs-of-refs); `skipRelatedRef=true` skips the server's default **reverse related-ref** lookups. Filter first — every ref cost is per-row, so fewer rows wins most.

## Filtering (used by paged-record, count, aggregate, *-by-filter, layouts)

Shape — `references/filtering.md` is the full spec:
```json
{ "conditions": [ {"colId":"<id>", "opr":"<op>", "value":<v>, "type":"<colType>"} ],
  "logicalOperator": "and" }
```
- **Operators:** `eq`/`neq`/`c`/`nc`/`sw`/`ew`/`gt`/`lt`/`gte`/`lte`/`emp`/`nemp`/`in`/`nin` (`emp`/`nemp` take no value; `in`/`nin` take an array).
- **Values by column type:** `select`/`multi-select` → the option **id** in an array (`"value":[1],"type":"select"`); `reference`/`user` → the record/user **id**; number/date/text → the literal (dates as ISO `…Z`).
- **Mixed AND/OR:** use `filterGroups: [ {logicalOperator, conditions:[…]}, … ]` for `(A OR B) AND C`.

This is the exact filter the workflow `erpaiNode`'s `dynamicFilters` compiles to server-side — so inside a workflow, prefer that node (build-workflows §7.3.3); use this API directly from code / integrations.

## Reference index — load only what you touch

| File | Covers |
|---|---|
| `references/authentication.md` | PAT auth, base URL, headers, response envelope |
| `references/apps.md` | list / get / create apps |
| `references/tables.md` · `references/columns.md` · `references/column-types.md` | table + column schema, the 20+ column types |
| `references/records.md` | full record CRUD, paged-record, count, aggregate, bulk, by-filter |
| `references/filtering.md` | filter conditions, operators, value formats, filterGroups |
| `references/cell-values.md` · `references/formulas.md` | cell value formats per type, formula/rollup fields |
| `references/attachments.md` | private record-file upload, canonical attachment cells, download verification |
| `references/sql.md` | SQL query endpoint (ClickHouse) for analytics |
| `references/permissions.md` · `references/layouts.md` · `references/entry-forms.md` · `references/table-widgets.md` · `references/home-pages.md` | roles/permissions, views/layouts, forms, insights widgets, home pages |
| `references/documents.md` · `references/catalog-publishing.md` | document designer, catalog publishing |
| `references/workflows.md` | (workflows are proto-engine — for building them use the `build-workflows` skill) |

## Related skills
`build-app` · `build-tables` · `build-columns` · `manage-records` · `manage-documents` (task skills) · `build-workflows` (`references/code-node.md` for calling this API from a code node).
