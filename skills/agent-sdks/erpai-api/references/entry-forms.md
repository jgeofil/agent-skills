# Entry Forms API

Entry forms control the record creation/editing form layout for a table. They define which fields appear, their order, grouping into sections, and embedded line-item tables.

## Get Entry Form for a Table

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Get All Entry Forms in an App

```bash
curl -s "$BASE_URL/v1/app-builder/app/$APP_ID/entry-form" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Create / Update Entry Form

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Order Entry",
    "fields": [
      {"_id": "col_name", "title": "Order Name", "type": "column_view", "required": true, "index": 0, "uiVisible": true, "readOnly": false, "placeHolder": "", "defaultValue": null, "style": {"width": "full"}},
      {"_id": "col_date", "title": "Order Date", "type": "column_view", "required": false, "index": 1, "uiVisible": true, "readOnly": false, "placeHolder": "", "defaultValue": null, "style": {"width": "half"}},
      {"_id": "col_status", "title": "Status", "type": "column_view", "required": false, "index": 2, "uiVisible": true, "readOnly": false, "placeHolder": "", "defaultValue": null, "style": {"width": "half"}},
      {
        "_id": "LINE_ITEM_TABLE_ID",
        "title": "Order Lines",
        "type": "table",
        "required": false,
        "index": 3,
        "uiVisible": true,
        "readOnly": false,
        "placeHolder": "",
        "defaultValue": null,
        "style": {"width": "full"},
        "settings": {
          "appearance": {
            "viewType": "table",
            "deleteOnParentRemove": true
          }
        }
      }
    ]
  }'
```

### Field Types

| Type | Value | Description |
|------|-------|-------------|
| Column | `"column_view"` | A regular column field |
| Section | `"section"` | A collapsible section grouping multiple fields |
| Line Item | `"table"` | An embedded child table displayed as inline grid or cards |

### Field Properties (IEntryFormField)

| Prop | Type | Required | Description |
|------|------|----------|-------------|
| `_id` | string | Yes | Column ID (for `column_view`) or **child table ID** (for `table`) |
| `title` | string | Yes | Display label |
| `type` | string | Yes | `"column_view"`, `"section"`, or `"table"` |
| `required` | boolean | Yes | Whether field is mandatory |
| `index` | number | Yes | Position in form (0-based) |
| `uiVisible` | boolean | Yes | Whether field is visible in the form |
| `readOnly` | boolean | Yes | Show field but prevent editing |
| `placeHolder` | string | No | Placeholder text |
| `defaultValue` | any | No | Default value for new records |
| `style` | object | No | `{"width": "full"}` or `{"width": "half"}` for layout |
| `settings` | object | No | Additional settings (for `table` type — see below) |
| `groupFields` | array | No | Child fields (for `section` type) |
| `sectionFields` | array | No | Child fields (for `section` type) |
| `refTable` | object | No | Reference table config (for ref column_view fields) |
| `fields` | array | No | Line ref sub-fields (legacy) |

## Line Item (Inline Table) Settings

When `type` is `"table"`, the `settings.appearance` object controls how the child table is displayed:

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `viewType` | string | `"table"` | `"table"` = spreadsheet grid, `"card"` = card layout |
| `style` | string | — | Card style: `"minimal"` or `"modern"` (only for `viewType: "card"`) |
| `mainField` | string | — | Column ID for card header (only for `viewType: "card"`) |
| `fieldOrder` | string[] | — | Column IDs in display order (only for `viewType: "card"`) |
| `groupByField` | string | — | Column ID to group by (only for `viewType: "table"`) |
| `hideEmptyFields` | boolean | — | Hide empty fields in card view |
| `deleteOnParentRemove` | boolean | `true` | If `true`, delete child records when parent is deleted. If `false`, just clear the parent reference. |

## Adding a Line Item Table to an Existing Entry Form

1. **Get the current entry form**:
```bash
curl -s "$BASE_URL/v1/app-builder/table/$PARENT_TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

2. **Add a `table` field** to the `fields` array, where `_id` = the child table's ID:
```json
{
  "_id": "CHILD_TABLE_ID",
  "title": "Line Items",
  "type": "table",
  "required": false,
  "index": 10,
  "uiVisible": true,
  "readOnly": false,
  "placeHolder": "",
  "defaultValue": null,
  "style": {"width": "full"},
  "settings": {
    "appearance": {
      "viewType": "table",
      "deleteOnParentRemove": true
    }
  }
}
```

3. **PUT the updated entry form**:
```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$PARENT_TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"title": "Form Title", "fields": [... all fields including the new table field ...]}'
```

## Creating Records with Line Items

When inserting a record on the parent table, include child records in a `lineItems` key:

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$PARENT_TABLE_ID/record?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "cells": {
      "col_name": "PO-001",
      "col_date": "2026-04-15T00:00:00.000Z"
    },
    "lineItems": {
      "CHILD_TABLE_ID": [
        {"cells": {"col_item": "Widget A", "col_qty": 10, "col_price": 25.00}},
        {"cells": {"col_item": "Widget B", "col_qty": 5, "col_price": 50.00}}
      ]
    }
  }'
```

## Update Entry Form (PUT)

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"title": "Updated Form", "fields": [...]}'
```

## Partial Update (PATCH)

```bash
curl -s -X PATCH "$BASE_URL/v1/app-builder/table/$TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"formSetting": {"showHeader": true}}'
```

## Delete Entry Form

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/table/$TABLE_ID/entry-form?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Gotchas

- Entry forms are per-table — one form per table
- POST creates or replaces the entire form (upsert behavior)
- The `fields` array defines the complete form layout — omitted columns won't appear
- Field types are **lowercase**: `"column_view"`, `"section"`, `"table"` (NOT uppercase)
- For line items, `_id` must be the **child table's ID**, not a column ID
- Line item `_id` = child table ID — the system uses this to find/create the parent-child relationship
- If no entry form exists, the UI shows all columns in default order
- Removing a `table` field from the entry form unlinks the line item (but does NOT delete the child table)
- `deleteOnParentRemove` defaults to `true` — set to `false` if child records should survive parent deletion
- To unlink a line item: fetch the form, remove the `table` field, PUT the updated form
