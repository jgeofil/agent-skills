# Filtering Reference

Filters are used in paged-record requests, bulk update/delete by filter, and layout configs.

## Filter Structure

```json
{
  "conditions": [
    {"colId": "COLUMN_ID", "opr": "OPERATOR", "value": VALUE}
  ],
  "logicalOperator": "and"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `conditions` | array | Array of filter rules |
| `logicalOperator` | string | `"and"` or `"or"` — how conditions combine |

Each condition:
| Field | Type | Description |
|-------|------|-------------|
| `colId` | string | Column ID to filter on |
| `opr` | string | Filter operator (see table below) |
| `value` | any | Value to compare against (format depends on column type) |
| `type` | string | Optional — column type hint (`"select"`, `"number"`, etc.) |

## Filter Operators

| Operator | Alias | Description | Works with |
|----------|-------|-------------|------------|
| `eq` | `is` | Equals | all types |
| `neq` | `isnt` | Not equals | all types |
| `c` | — | Contains (substring) | text, long_text |
| `nc` | — | Does not contain | text, long_text |
| `sw` | — | Starts with | text |
| `ew` | — | Ends with | text |
| `gt` | — | Greater than | number, date |
| `lt` | — | Less than | number, date |
| `gte` | — | Greater than or equal | number, date |
| `lte` | — | Less than or equal | number, date |
| `emp` | — | Is empty / null | all types |
| `nemp` | — | Is not empty | all types |
| `in` | — | In list | select, multi-select, text |
| `nin` | — | Not in list | select, multi-select, text |

## Examples

### Filter by select column (Status = Active)
```json
{
  "conditions": [{"colId": "col_status", "opr": "eq", "value": [2], "type": "select"}],
  "logicalOperator": "and"
}
```

### Filter by number range (Amount between 1000 and 5000)
```json
{
  "conditions": [
    {"colId": "col_amount", "opr": "gte", "value": 1000},
    {"colId": "col_amount", "opr": "lte", "value": 5000}
  ],
  "logicalOperator": "and"
}
```

### Filter by date (Created after Jan 2026)
```json
{
  "conditions": [{"colId": "CTDT", "opr": "gt", "value": "2026-01-01T00:00:00.000Z"}],
  "logicalOperator": "and"
}
```

### Filter by text contains
```json
{
  "conditions": [{"colId": "col_name", "opr": "c", "value": "Acme"}],
  "logicalOperator": "and"
}
```

### OR filter (Status is Draft OR Pending)
```json
{
  "conditions": [
    {"colId": "col_status", "opr": "eq", "value": [1], "type": "select"},
    {"colId": "col_status", "opr": "eq", "value": [2], "type": "select"}
  ],
  "logicalOperator": "or"
}
```

### Filter on empty/non-empty
```json
{
  "conditions": [{"colId": "col_notes", "opr": "nemp"}],
  "logicalOperator": "and"
}
```

## Using Filters in paged-record

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/paged-record?appId=$APP_ID&pageNo=1&pageSize=50" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "conditions": [
      {"colId": "col_status", "opr": "eq", "value": [2], "type": "select"},
      {"colId": "col_amount", "opr": "gt", "value": 1000}
    ],
    "logicalOperator": "and"
  }'
```

## Special Column IDs for Filtering

| ID | Meaning |
|----|---------|
| `CTDT` | Created date |
| `UTDT` | Updated date |
| `CTBY` | Created by (user ID) |
| `UTBY` | Updated by (user ID) |

## Gotchas

- Select filter values are **1-indexed arrays**: `[1]` for first option, not `[0]`
- Date values must be ISO 8601 strings
- `emp` and `nemp` operators don't need a `value` field
- The `type` field in conditions is optional but helps with proper comparison
- `in` operator takes an array value: `{"opr": "in", "value": [1, 2, 3]}`
- For ranges, send two conditions with `gte` and `lte`; the backend does not have a raw `between` operator.
- The Page Kit SDK accepts legacy aliases like `id`/`operator` and sends the backend-native `colId`/`opr` shape.
