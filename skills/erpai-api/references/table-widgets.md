# Table Widgets API (Insights Strip)

HTML widgets displayed above a table — compact stat bars, badges, mini charts.

Base path: `/v1/agent/app/table-html-widgets`

## Get Widget for a Table

```bash
curl -s "$BASE_URL/v1/agent/app/table-html-widgets/table/$TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## List All Widgets

```bash
curl -s "$BASE_URL/v1/agent/app/table-html-widgets?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Create / Update Widget (Upsert)

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/table-html-widgets?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "tableId": "'$TABLE_ID'",
    "html": "<div class=\"widget-flex\"><div class=\"widget-stat\"><div class=\"widget-stat-value\">156</div><div class=\"widget-stat-label\">Total Orders</div></div><div class=\"widget-stat\"><div class=\"widget-stat-value\">$45,200</div><div class=\"widget-stat-label\">Revenue</div></div></div>"
  }'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `tableId` | string | Which table to display this widget above |
| `html` | string | HTML content (rendered in sandboxed iframe) |

## Update Widget

```bash
curl -s -X PUT "$BASE_URL/v1/agent/app/table-html-widgets/$WIDGET_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"html": "<div>Updated widget HTML</div>"}'
```

## Delete Widget

```bash
curl -s -X DELETE "$BASE_URL/v1/agent/app/table-html-widgets/$WIDGET_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Available CSS Classes

The widget iframe has built-in CSS classes:

| Class | Purpose |
|-------|---------|
| `widget-flex` | Flex row container |
| `widget-grid` | CSS grid container |
| `widget-card` | Card with border and padding |
| `widget-stat` | Stat block (value + label) |
| `widget-stat-value` | Large stat number |
| `widget-stat-label` | Muted label under stat |
| `widget-badge` | Pill badge |
| `widget-bar` | Progress bar |

Plus the full ERPAI design system CSS variables: `--foreground`, `--muted-foreground`, `--border`, `--primary`, `--destructive`, `--chart-1` through `--chart-5`.

## Design Guidelines

- Target height: **50-70px** for simple stats, max **120px** for charts
- 3-5 data points is ideal
- Use `hsl(var(--muted-foreground))` for labels
- Use `hsl(var(--foreground))` for values
- Keep it compact — this sits above the table, not a dashboard

## Getting Data for Widgets

Use ClickHouse SQL queries to compute stats (see [sql.md](sql.md)):

```bash
# Get counts by status
curl -s -X POST "$BASE_URL/v1/agent/app/sql/execute" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"appId": "'$APP_ID'", "sqlQuery": "SELECT status, COUNT(*) as cnt FROM v_abc12_orders GROUP BY status"}'
```

## Gotchas

- Widgets render in a sandboxed iframe with `allow-scripts`
- No external JS libraries — only inline HTML/CSS/JS
- One widget per table (upsert behavior — POST replaces existing)
- Keep HTML small — this is a compact strip, not a full page
- Use `POST /record/aggregate` for simple one-table totals/groups. Use the SQL endpoint only for joins or calculations aggregate cannot express.
