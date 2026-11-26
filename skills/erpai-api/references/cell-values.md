# Cell Value Formats

When creating or updating records, each cell value must match its column type.

## Quick Reference

| Column Type | Cell Value Format | Example |
|-------------|------------------|---------|
| `text` | string | `"Acme Corp"` |
| `long_text` | string | `"Multi-line\ntext here"` |
| `number` | number | `1500` or `45.99` |
| `date` | ISO 8601 string | `"2026-04-15T00:00:00.000Z"` |
| `email` | string | `"john@acme.com"` |
| `url` | string | `"https://acme.com"` |
| `phone` | string | `"+1-555-0123"` |
| `boolean` (checkbox) | array | `[1]` = checked, `[]` = unchecked |
| `rating` | number | `4` (1-5 scale) |
| `select` | array of option IDs | `[1]` (1-indexed) |
| `multi-select` | array of option IDs | `[1, 3]` (1-indexed) |
| `ref` | array of record IDs | `["64a1b2c3d4e5f6"]` |
| `ref` (multiple) | array of record IDs | `["id1", "id2", "id3"]` |
| `user` | array of user IDs | `["user_abc123"]` |
| `user_array` | array of user IDs | `["user_1", "user_2"]` |
| `file` | array of attachment objects | `[{"path": "...", "title": "doc.pdf", "type": "application/pdf", "isProtected": true}]` |
| `address` | object | `{"street": "123 Main", "city": "NYC", "state": "NY", "zip": "10001", "country": "US"}` |
| `json` | any valid JSON | `{"key": "value"}` |
| `auto_seq` | (read-only) | Auto-generated, don't set |
| `formula` | (read-only) | Computed, don't set |
| `rollup` | (read-only) | Computed, don't set |

## Select / Multi-Select Details

Options are **1-indexed** — the first option defined on the column is ID `1`, second is `2`, etc.

If a column has options: `[{name: "Draft"}, {name: "Active"}, {name: "Closed"}]`
- Set to "Draft": `[1]`
- Set to "Active": `[2]`
- Set to "Closed": `[3]`
- Set to "Active" AND "Closed" (multi-select): `[2, 3]`
- Clear selection: `[]`

**Common mistake**: Using `[0]` or `"Draft"` instead of `[1]`. Always use the 1-based numeric ID.

## Reference Details

Reference values are arrays of record IDs from the linked table.

```json
{
  "col_customer_ref": ["64a1b2c3d4e5f6a7b8c9d0e1"]
}
```

For multi-record references:
```json
{
  "col_tags_ref": ["id1", "id2", "id3"]
}
```

To find valid record IDs, fetch records from the target table first.

## Date Details

Always use ISO 8601 format with timezone:
- Date only: `"2026-04-15T00:00:00.000Z"`
- Date + time: `"2026-04-15T14:30:00.000Z"`

## Checkbox Details

Checkboxes use an array format, not boolean:
- Checked: `[1]`
- Unchecked: `[]` or `[0]`

## File Details

Upload private business files through the attachment service, then store an array of attachment objects. Supported keys are `path`, `url`, `title`, `type`, `tags`, `isProtected`, `fileSize`, and `extension`; at least `path` or `url` is required. Do not use unsupported keys such as `name` or `size`.

See [attachments.md](attachments.md) for the CLI upload flow and canonical payload.

**Common mistake**: Using `true`/`false` instead of `[1]`/`[]`.

## Example: Creating a Full Record

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/record?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "cells": {
      "col_abc123": "Acme Corp",
      "col_def456": [2],
      "col_ghi789": 15000,
      "col_jkl012": "2026-04-15T00:00:00.000Z",
      "col_mno345": [1],
      "col_pqr678": ["64a1b2c3d4e5f6a7b8c9d0e1"],
      "col_stu901": "john@acme.com"
    }
  }'
```

## Finding Column IDs

To know which column ID corresponds to which field:

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  | jq '.body.columnsMetaData[] | {id, name, type}'
```

This gives you the mapping: `{id: "col_abc123", name: "Company Name", type: "text"}`.
