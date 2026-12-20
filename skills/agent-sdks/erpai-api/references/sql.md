# SQL API (ClickHouse)

Run SELECT queries against your app's data via ClickHouse. Used for analytics, charts, dashboards, and the `ask` skill.

## Discover Schema

```bash
curl -s "$BASE_URL/v1/agent/app/sql/tables?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.[] | {tableName, columns: [.columns[] | {columnName, dataType}]}'
```

Returns all available views (tables) with their columns and data types.

### View naming convention
Views are named: `v_{shortAppId}_{table_name_snake_case}`

Example: App ID `f7af6...` with table "Purchase Orders" → `v_f7af6_purchase_orders`

### Common data types
| ClickHouse Type | Meaning |
|-----------------|---------|
| `String` | Text |
| `Int64` | Integer |
| `Float64` | Decimal number |
| `DateTime` | Date/time |
| `Nullable(String)` | Nullable text |

## Execute SQL

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/sql/execute" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "'$APP_ID'",
    "sqlQuery": "SELECT status, COUNT(*) as cnt, SUM(amount) as total FROM v_f7af6_orders GROUP BY status ORDER BY total DESC",
    "limit": 100
  }'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `appId` | string | Scopes queries to app's tables only |
| `sqlQuery` | string | SELECT query (no INSERT/UPDATE/DELETE) |

### Optional
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `limit` | number | — | Max rows to return |

### Response
```json
{
  "rows": [
    {"status": "Active", "cnt": 45, "total": 125000},
    {"status": "Closed", "cnt": 32, "total": 89000}
  ],
  "fields": [
    {"name": "status", "type": "String"},
    {"name": "cnt", "type": "UInt64"},
    {"name": "total", "type": "Float64"}
  ],
  "rowCount": 2
}
```

## Generate SQL from Natural Language

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/sql/generate" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "'$APP_ID'",
    "prompt": "Total revenue by product category for this quarter"
  }'
```

Returns: `{"query": "SELECT ...", "columns": [...]}`

You can then execute the generated SQL with the execute endpoint.

## Get Full Schema Brain

```bash
curl -s "$BASE_URL/v1/agent/app/sql/brain?appId=$APP_ID&brainMode=simplified" \
  -H "Authorization: Bearer $API_KEY"
```

Returns structured schema with relationships — useful for understanding the data model.

## ClickHouse SQL Tips

### Aggregation functions
- `COUNT(*)` — row count
- `countIf(condition)` — conditional count: `countIf(status = 'Active')`
- `SUM(amount)` — sum
- `sumIf(amount, condition)` — conditional sum
- `AVG(amount)` — average
- `MIN(amount)`, `MAX(amount)`
- `uniq(column)` — distinct count (approximate)
- `uniqExact(column)` — exact distinct count

### Date functions
- `toDate(column)` — extract date from datetime
- `toStartOfMonth(column)` — first day of month
- `toStartOfWeek(column)` — first day of week
- `toYear(column)`, `toMonth(column)`, `toDayOfWeek(column)`
- `dateDiff('day', start, end)` — difference between dates
- `now()` — current timestamp
- `today()` — current date
- `subtractMonths(today(), 3)` — 3 months ago

### Null handling
- `ifNull(column, default)` — replace NULL with default
- `isNull(column)` — check if NULL
- `coalesce(a, b, c)` — first non-null

### String functions
- `lower(column)`, `upper(column)`
- `like(column, '%pattern%')`
- `toString(number_column)` — convert to string

### Common query patterns

**Count by category:**
```sql
SELECT category, COUNT(*) as cnt
FROM v_abc12_products
GROUP BY category
ORDER BY cnt DESC
```

**Monthly trend:**
```sql
SELECT toStartOfMonth(created_at) as month, COUNT(*) as orders, SUM(amount) as revenue
FROM v_abc12_orders
GROUP BY month
ORDER BY month
```

**Percentage breakdown:**
```sql
SELECT status,
  COUNT(*) as cnt,
  ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM v_abc12_orders), 1) as pct
FROM v_abc12_orders
GROUP BY status
```

**Top N:**
```sql
SELECT customer_name, SUM(amount) as total
FROM v_abc12_orders
GROUP BY customer_name
ORDER BY total DESC
LIMIT 10
```

**Conditional aggregation:**
```sql
SELECT
  countIf(status = 'Active') as active,
  countIf(status = 'Closed') as closed,
  sumIf(amount, status = 'Active') as active_revenue
FROM v_abc12_orders
```

## Security Rules

- **SELECT only** — INSERT, UPDATE, DELETE, DROP, ALTER are all blocked
- **App-scoped** — can only query views belonging to your app
- **No system tables** — information_schema, pg_catalog, etc. are blocked
- **No mutations** — even via function calls

## Gotchas

- View names use the first 5 chars of the app ID: `v_{first5}_{snake_case_table_name}`
- Column names in views are snake_case versions of the original column names
- `created_at`, `updated_at` are always available as datetime columns
- NULL values are common — use `ifNull()` to handle them
- ClickHouse syntax differs slightly from PostgreSQL — use ClickHouse-specific functions
- Results are limited by the `limit` param — large result sets need pagination or aggregation
- The `generate` endpoint uses an LLM to create SQL — the result may need manual adjustment
