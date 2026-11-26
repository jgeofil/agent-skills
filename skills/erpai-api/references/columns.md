# Columns API

Columns define the fields/schema of a table. Each column has a `type` that determines what data it holds.

## Get Table Structure (columns)

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.body.columnsMetaData[] | {id, name, type, columnCode}'
```

This returns the full `columnsMetaData` array — every column with its ID, name, type, options, etc.

## Add Single Column

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/column?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Status",
    "type": "select",
    "options": [
      {"name": "Draft", "color": "gray"},
      {"name": "Pending", "color": "yellow"},
      {"name": "Approved", "color": "green"},
      {"name": "Rejected", "color": "red"}
    ]
  }' | jq '.body.id'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Column name in Title Case ("Order Date", "Total Amount") |
| `type` | string | Column type — see [column-types.md](column-types.md) for all values |

### Type-specific required params
| Type | Also required |
|------|--------------|
| `select`, `multi-select` | `options` array with `{id, name, color}` objects (id required for bulk) |
| `ref` | `refTable` object with `{_id, colId}` — see [column-types.md](column-types.md) |
| `formula` | `formula` object with `expression` and `variablePath` |
| `rollup` | `refTable` + `formula` with variablePath — see [column-types.md](column-types.md) |

### Common optional params
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `required` | boolean | `false` | Make field mandatory |
| `hidden` | boolean | `false` | Hide from default view |
| `editable` | boolean | `true` | Allow editing |
| `tooltip` | string | — | Help text shown on hover |
| `columnCode` | string | auto | Unique code for the column |
| `index` | number | auto | Position in column order |
| `width` | number | auto | Column width in pixels |
| `category` | string | — | Group columns into sections in the form |

## Bulk Add Columns

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/column/bulk?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "columns": [
      {"name": "Order Date", "type": "date"},
      {"name": "Quantity", "type": "number"},
      {"name": "Unit Price", "type": "number"},
      {"name": "Notes", "type": "long_text"},
      {"name": "Status", "type": "select", "options": [
        {"name": "Open", "color": "blue"},
        {"name": "Closed", "color": "green"}
      ]}
    ]
  }'
```

This is the preferred way to add multiple columns at once.

## Update Column

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/column/$COLUMN_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Order Status", "required": true}'
```

Updatable: `name`, `required`, `hidden`, `editable`, `tooltip`, `width`, `options`, `columnCode`, `index`, `category`, `defaultValue`, `unique`.

## Bulk Update Columns

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/columns/bulk-update?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "columns": [
      {"id": "col1", "name": "New Name 1", "hidden": false},
      {"id": "col2", "required": true}
    ]
  }'
```

## Delete Column

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/table/$TABLE_ID/column/$COLUMN_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Bulk Delete Columns

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/column/bulk-delete?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"columnIds": ["col1", "col2", "col3"]}'
```

## Reorder Columns

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/save-col-order?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '["col_id_1", "col_name", "col_status", "col_date"]'
```

Pass the full array of column IDs in the desired order.

## Change Primary (Display) Column

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/change-primary-column?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"columnId": "col_order_number"}'
```

The primary column is what's shown as the record "title" in references, search results, etc.

## Evaluate Formula Column

After creating/updating a formula column, trigger evaluation to compute values for existing records:

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/evaluate/$COLUMN_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}'
```

## Gotchas

- Column `id` is auto-generated on creation — capture it from the response
- `type` values are lowercase strings: `text`, `number`, `date`, `select`, `ref`, etc. See [column-types.md](column-types.md)
- Select `options` need `id`, `name`, and `color` (id required for bulk). Colors: `gray`, `red`, `orange`, `yellow`, `green`, `blue`, `purple`, `pink`, `cyan`, `indigo`, `teal`, `lime`
- Reference columns (`ref`) need `refTable: {_id: "targetTableId", colId: "displayColumnId"}` — NOT `refTableId`/`refColumnId`
- Rollup columns need `refTable: {_id: "sourceTableId"}` + `formula` with `variablePath` — NOT `rollupConfig`
- `currency` field on columns is a **boolean** (`true`/`false`), not an object. To set currency formatting, update `typeOptions` after creation.
- After creating a formula column, you may need to call evaluate to compute values for existing records
- The bulk endpoint (`/column/bulk`) is faster and preferred for multiple columns
- You cannot change a column's `type` after creation — delete and recreate instead
