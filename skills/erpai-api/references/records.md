# Records API

Records are rows of data in a table. Each record has `cells` — an object keyed by column ID.

## Get Records (paginated)

This is a **POST** request (not GET) because it supports filter bodies.

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/paged-record?appId=$APP_ID&pageNo=1&pageSize=25" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}' | jq '{totalCount: .totalCount, records: [.data[] | {_id, cells}]}'
```

### Query params
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `pageNo` | number | 1 | **1-based** (not 0-based!) |
| `pageSize` | number | 30 | Max 500 |
| `sortCol` | string | `CTDT` | Column ID to sort by. `CTDT` = created date, `UTDT` = updated date |
| `sortDir` | number | `-1` | `1` = ascending, `-1` = descending |
| `q` | string | — | Full-text search across all text columns |
| `fetchAllRef` | boolean | `false` | Expand reference columns to include linked record data |

### With filter (POST body)

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/paged-record?appId=$APP_ID&pageNo=1&pageSize=50" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "conditions": [
      {"colId": "COLUMN_ID", "opr": "eq", "value": "Active", "type": "select"}
    ],
    "logicalOperator": "and"
  }'
```

See [filtering.md](filtering.md) for the full filter specification.

### Response shape
```json
{
  "data": [
    {
      "_id": "recordId",
      "cells": {
        "col_name": "Acme Corp",
        "col_status": [1],
        "col_amount": 5000,
        "col_date": "2026-01-15T00:00:00.000Z"
      },
      "createdAt": "...",
      "updatedAt": "...",
      "createdBy": "userId"
    }
  ],
  "totalCount": 150
}
```

## Get Single Record

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID/record/$RECORD_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Aggregate Records

Use this for one-table KPIs and grouped summaries instead of fetching all records into a custom page.

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record/aggregate?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "aggregations": [
      {"op": "count", "alias": "total"},
      {"op": "sum", "columnId": "col_amount", "alias": "amountTotal"}
    ],
    "groupBy": ["col_status"],
    "filter": {
      "conditions": [{"colId": "col_date", "opr": "gte", "value": "2026-01-01T00:00:00.000Z"}],
      "logicalOperator": "and"
    }
  }'
```

Response:

```json
{
  "rows": [
    {"group": {"col_status": [1]}, "values": {"total": 42, "amountTotal": 12345.67}}
  ]
}
```

Supported aggregate ops: `count`, `sum`, `avg`, `min`, `max`. `sum` and `avg` require numeric or money columns. Grouped aggregate responses are capped server-side to 10,000 groups.

Aggregate filters support `conditions` and `filterGroups`. They do not support `ids` filters; use paged records or record-bulk-get when filtering by a specific record-id list.

## Filtered Count

Use this when a page only needs a matching row count.

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record/count?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "filter": {
      "conditions": [{"colId": "col_status", "opr": "eq", "value": [1]}],
      "logicalOperator": "and"
    }
  }'
```

Response:

```json
{"count": 42}
```

Count filters support `conditions` and `filterGroups`. They do not support `ids` filters.

## Create Record

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "cells": {
      "col_name": "New Order",
      "col_status": [1],
      "col_amount": 1500,
      "col_date": "2026-04-15T00:00:00.000Z"
    }
  }' | jq .body._id
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `cells` | object | Key = column ID, value = cell value (see [cell-values.md](cell-values.md)) |

See [cell-values.md](cell-values.md) for how to format values for each column type.

## Update Record

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/record/$RECORD_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "cells": {
      "col_status": [2],
      "col_amount": 2000
    }
  }'
```

Only include the cells you want to update — other cells remain unchanged.

## Delete Record

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/table/$TABLE_ID/record/$RECORD_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Bulk Create Records

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "arr": [
      {"cells": {"col_name": "Order 1", "col_amount": 100}},
      {"cells": {"col_name": "Order 2", "col_amount": 200}},
      {"cells": {"col_name": "Order 3", "col_amount": 300}}
    ]
  }'
```

## Bulk Update Records

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "arr": [
      {"_id": "recordId1", "cells": {"col_status": [2]}},
      {"_id": "recordId2", "cells": {"col_status": [3]}}
    ]
  }'
```

## Bulk Upsert Records

Bulk upsert is useful after the caller has already resolved each input to either an existing record ID or a new record. Items with `_id` are updated; items without `_id` are created.

```bash
curl -s -X PATCH "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk-upsert?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "arr": [
      {"cells": {"col_name": "New Order", "col_amount": 100}},
      {"_id": "existingRecordId", "cells": {"col_amount": 250}}
    ]
  }'
```

`record-bulk-upsert` does not discover a business key for you. For idempotent ingestion, first query by a stable import key or natural business key, attach the matching `_id` to updates, and leave `_id` absent only for genuinely new records.

## Bulk Delete Records

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/table/$TABLE_ID/record?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '["recordId1", "recordId2", "recordId3"]'
```

## Bulk Update by Filter

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk-update-by-filter?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "filter": {
      "conditions": [{"colId": "col_status", "opr": "eq", "value": [1]}],
      "logicalOperator": "and"
    },
    "cells": {"col_status": [2]}
  }'
```

## Bulk Delete by Filter

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk-delete-by-filter?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "filter": {
      "conditions": [{"colId": "col_status", "opr": "eq", "value": [3]}],
      "logicalOperator": "and"
    }
  }'
```

## Get Records by IDs

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record-bulk-get?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"arr": ["recordId1", "recordId2"]}'
```

## Gotchas

- **pageNo is 1-based** — page 1 is the first page, NOT page 0
- **paged-record is a POST** — not GET, because it accepts filter body
- Cell values must match the column type — see [cell-values.md](cell-values.md)
- Select values are **1-indexed arrays**: first option is `[1]`, not `[0]` or `"Draft"`
- Bulk operations use `arr` as the body key (not `records`)
- Bulk upsert only distinguishes create/update by `_id`; resolve duplicates before calling it
- `sortCol` uses column IDs, plus special values: `CTDT` (created), `UTDT` (updated)
- `fetchAllRef=true` expands references but makes the response much larger
- Max `pageSize` is 500
