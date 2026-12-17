# Tables API

Tables hold the schema (columns) and data (records) for an app.

## List Tables

```bash
curl -s "$BASE_URL/v1/app-builder/table?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, category, icon}'
```

Query params: `q` (search), `pageSize`, `pageNo`, `sortCol`, `sortDir`, `objectTypes`, `includeFilters`.

## Get Table by ID

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

Returns full table metadata including `columnsMetaData` (all column definitions).

## List Tables by Object Type

```bash
curl -s "$BASE_URL/v1/app-builder/table/by-object-type?appId=$APP_ID&objectTypes=TABLE" \
  -H "Authorization: Bearer $API_KEY"
```

Object types: `TABLE` (most common), `VIEW`, `DOCUMENTS`, `PIPELINE`, `STAGE`, `DEAL`, `ACCOUNT`, `CONTACT`.

## Create Table

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Purchase Orders",
    "objectType": "TABLE",
    "category": "Procurement",
    "icon": "ShoppingCart",
    "description": "Track all purchase orders and their approval status"
  }' | jq '{id: .body._id, name: .body.name}'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Table name — use Title Case, plural ("Purchase Orders", not "purchase_order") |
| `appId` | query param | Which app this table belongs to |

### Recommended
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `objectType` | string | `"TABLE"` | Almost always `TABLE`. Others are for CRM pipelines etc. |
| `category` | string | — | Groups tables in sidebar. Use meaningful names: "Sales", "HR", "Finance", "Operations" |
| `icon` | string | — | Lucide icon in PascalCase: `ShoppingCart`, `Users`, `Package`, `FileText`, `DollarSign`, `Building`, `ClipboardList`, `Truck`, `Calendar`, `BarChart3` |
| `description` | string | — | Shown as tooltip in the UI |

### Response
```json
{
  "success": true,
  "body": {
    "_id": "tableId123",
    "name": "Purchase Orders",
    "columnsMetaData": [
      { "id": "col1", "name": "Name", "type": "text", "columnCode": "NAME", "systemField": false }
    ]
  }
}
```

### What happens on create
- A default **"Name"** text column is auto-created — this is the primary/display column
- An **"Id"** auto_seq column is auto-created
- You must add all other columns separately via the columns API

## Update Table

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Purchase Orders v2", "category": "Procurement", "icon": "FileText"}'
```

Updatable fields: `name`, `description`, `category`, `icon`.

## Delete Table

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Clone Table

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/clone?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Purchase Orders (Copy)"}'
```

## Table Categories

Categories group tables in the sidebar. They're stored at the app level.

### Get Categories

```bash
curl -s "$BASE_URL/v1/app-builder/app/$APP_ID/get-categories" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

### Update Category Order

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app/$APP_ID/update-categories-order" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"categories": [{"name": "Sales", "order": 0}, {"name": "HR", "order": 1}]}'
```

### Rename a Category

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app/$APP_ID/update-categories" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"oldName": "Sales", "newName": "Revenue"}'
```

## Record Count

```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID/count?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Gotchas

- Table names should be **plural, Title Case**: "Purchase Orders", "Employees", "Product Catalog"
- `category` must match exactly across tables for proper grouping — "Sales" != "sales"
- `icon` is a Lucide React icon name in **PascalCase** — check lucide.dev for names
- After creating a table, immediately add columns — a table with only "Name" and "Id" is useless
- The `_id` in the response is the `TABLE_ID` you use for all column/record operations
- `objectType: "TABLE"` is what you want 99% of the time
