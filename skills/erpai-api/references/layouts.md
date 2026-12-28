# Layouts API

Layouts are saved views for tables — tabular, kanban, calendar, gallery, gantt.

## List Layouts for a Table

```bash
curl -s "$BASE_URL/v1/app-builder/layout?tableId=$TABLE_ID&appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, layoutType}'
```

## Get Layout by ID

```bash
curl -s "$BASE_URL/v1/app-builder/layout/$LAYOUT_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Create Layout

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/layout?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{...}' | jq .body._id
```

### Must-have (all layout types)
| Param | Type | Why |
|-------|------|-----|
| `tableId` | string | Which table this view is for |
| `name` | string | View name shown in tabs ("Active Orders", "Q1 Pipeline") |
| `layoutType` | string | `tabular`, `kanban`, `calendar`, `gallery`, `timeline` |
| `config` | object | Type-specific configuration (see below) |

### Optional
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `default` | boolean | `false` | Make this the default view for the table |

---

## Layout Type: Tabular (List View)

Standard spreadsheet-like table.

```json
{
  "tableId": "TABLE_ID",
  "name": "All Orders",
  "layoutType": "tabular",
  "config": {
    "columns": ["col_name", "col_status", "col_amount", "col_date"],
    "sorting": [{"colId": "col_date", "direction": "desc"}]
  }
}
```

| Config field | Required | Description |
|-------------|----------|-------------|
| `columns` | Yes | Column IDs to display (in order) |
| `sorting` | No | Default sort: `[{colId, direction: "asc"|"desc"}]` |
| `filters` | No | Filter criteria (see [filtering.md](filtering.md)) |

---

## Layout Type: Kanban (Board)

Cards grouped by a select/status column.

```json
{
  "tableId": "TABLE_ID",
  "name": "Order Pipeline",
  "layoutType": "kanban",
  "config": {
    "selectedColumn": "col_status",
    "boardColsToBeDisplayed": ["1", "2", "3"],
    "selectedDisplayColumns": ["col_name", "col_amount", "col_date"],
    "selectedCardSize": "medium",
    "showColumnTitle": true
  }
}
```

| Config field | Required | Description |
|-------------|----------|-------------|
| `selectedColumn` | Yes | Column ID to group by (must be `select` or `ref` type) |
| `boardColsToBeDisplayed` | Yes | Option IDs to show as board columns (as strings) |
| `selectedDisplayColumns` | Yes | Column IDs to show on each card |
| `selectedCardSize` | No | `"small"`, `"medium"`, `"large"` (default: `"medium"`) |
| `showColumnTitle` | No | Show column headers (default: `true`) |
| `columns` | No | Additional visible columns |
| `sorting` | No | Sort within each lane |
| `filters` | No | Filter criteria |

**Finding boardColsToBeDisplayed**: These are the option IDs (as strings) from the select column. Get the column to see its options:
```bash
curl -s "$BASE_URL/v1/app-builder/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  | jq '.body.columnsMetaData[] | select(.id == "col_status") | .options'
```

---

## Layout Type: Calendar

Events displayed on a calendar grid.

```json
{
  "tableId": "TABLE_ID",
  "name": "Delivery Schedule",
  "layoutType": "calendar",
  "config": {
    "dateField": "col_delivery_date",
    "titleField": "col_name",
    "colorColumn": "col_status"
  }
}
```

| Config field | Required | Description |
|-------------|----------|-------------|
| `dateField` | Yes | Column ID of the date field (must be `date` type) |
| `titleField` | Yes | Column ID for event title (usually `text` type, often the Name column) |
| `colorColumn` | No | Column ID for event color coding (usually `select` type) |
| `columns` | No | Additional columns to show in event popover |
| `sorting` | No | Sort order |
| `filters` | No | Filter criteria |

---

## Layout Type: Gallery (Cards)

Visual card grid showing records as cards.

```json
{
  "tableId": "TABLE_ID",
  "name": "Product Catalog",
  "layoutType": "gallery",
  "config": {
    "columns": ["col_name", "col_image", "col_price", "col_category"]
  }
}
```

| Config field | Required | Description |
|-------------|----------|-------------|
| `columns` | Yes | Column IDs to display on each card |
| `sorting` | No | Sort order |
| `filters` | No | Filter criteria |

---

## Layout Type: Timeline / Gantt

Date-range timeline view.

```json
{
  "tableId": "TABLE_ID",
  "name": "Project Timeline",
  "layoutType": "timeline",
  "config": {
    "fromDateColumn": "col_start_date",
    "toDateColumn": "col_end_date",
    "columns": ["col_name", "col_status", "col_assignee"]
  }
}
```

| Config field | Required | Description |
|-------------|----------|-------------|
| `fromDateColumn` | Yes | Column ID for start date |
| `toDateColumn` | Yes | Column ID for end date |
| `columns` | Yes | Column IDs to display alongside the timeline bar |
| `sorting` | No | Sort order |
| `filters` | No | Filter criteria |

---

## Update Layout

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/layout/$LAYOUT_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Updated View Name", "config": {...}}'
```

## Delete Layout

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/layout/$LAYOUT_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Gotchas

- `layoutType` values are lowercase: `tabular`, `kanban`, `calendar`, `gallery`, `timeline`
- Kanban `boardColsToBeDisplayed` are option IDs as **strings** (e.g., `["1", "2", "3"]`), not numbers
- Calendar requires both `dateField` and `titleField` — it won't render without them
- Gantt/timeline requires both `fromDateColumn` and `toDateColumn`
- `columns` in config refers to column IDs, not column names
- A table can have multiple layouts — users switch between them via tabs
- Set `default: true` to make a layout the default view when opening the table
