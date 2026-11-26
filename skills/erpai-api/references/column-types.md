# Column Types Reference

Every column type, its `type` value, required config, and example usage.

## Basic Types

### text
Plain text field. Default primary column type.
```json
{"name": "Company Name", "type": "text"}
```

### long_text
Multi-line text / rich text.
```json
{"name": "Description", "type": "long_text"}
```

### number
Numeric value. Supports formatting via column update.
```json
{"name": "Quantity", "type": "number"}
```
With currency formatting:
```json
{"name": "Unit Price", "type": "number", "currency": {"code": "USD", "symbol": "$"}}
```

### date
Date or datetime field.
```json
{"name": "Order Date", "type": "date"}
```

### email
Email address field with validation.
```json
{"name": "Email", "type": "email"}
```

### url
URL field with link rendering.
```json
{"name": "Website", "type": "url"}
```

### phone
Phone number field.
```json
{"name": "Phone", "type": "phone"}
```

### checkbox (boolean)
True/false checkbox.
```json
{"name": "Is Active", "type": "boolean"}
```
Cell value: `[1]` = checked, `[]` or `[0]` = unchecked.

### rating
Star rating (1-5 by default).
```json
{"name": "Priority", "type": "rating"}
```

### file
File attachment field.
```json
{"name": "Attachments", "type": "file"}
```

## Selection Types

### select
Single-select dropdown. **Must include `options`.**
```json
{
  "name": "Status",
  "type": "select",
  "options": [
    {"name": "Draft", "color": "gray"},
    {"name": "Active", "color": "green"},
    {"name": "Archived", "color": "red"}
  ]
}
```
Cell value: `[1]` (1-indexed option ID). First option is ID 1, second is 2, etc.

### multi-select
Multi-select dropdown. **Must include `options`.**
```json
{
  "name": "Tags",
  "type": "multi-select",
  "options": [
    {"name": "Urgent", "color": "red"},
    {"name": "Review", "color": "yellow"},
    {"name": "Complete", "color": "green"}
  ]
}
```
Cell value: `[1, 3]` (array of 1-indexed option IDs).

### Available option colors
`gray`, `red`, `orange`, `yellow`, `green`, `blue`, `purple`, `pink`, `cyan`, `indigo`, `teal`, `lime`

## User Types

### user
Single user selector.
```json
{"name": "Assigned To", "type": "user"}
```
Cell value: `["userId"]`

### user_array
Multiple user selector.
```json
{"name": "Team Members", "type": "user_array"}
```
Cell value: `["userId1", "userId2"]`

## Reference Types

### ref
Links this table to another table (foreign key). **Must include `refTable` config.**

```json
{
  "name": "Customer",
  "type": "ref",
  "refTable": {
    "_id": "TARGET_TABLE_ID",
    "colId": "DISPLAY_COLUMN_ID"
  }
}
```

| refTable field | Required | Description |
|----------------|----------|-------------|
| `_id` | Yes | ID of the target table (MongoDB ObjectId) |
| `colId` | Yes | ID of the column to display from the target table (usually the first text column) |
| `objectType` | No | Usually omitted. Set to `"USERS"` only when referencing the system users table |

**How to find `colId`**: Get the target table's structure and find the primary text column ID:
```bash
curl -s "$BASE_URL/v1/app-builder/table/$TARGET_TABLE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '[.columnsMetaData[] | select(.type == "text")][0].id'
```

**Multi-record references**: To allow selecting multiple records from the target table, add a separate column or use `multi-select`. The `ref` type is always single-record by default. For many-to-many, create ref columns on both tables.

Cell value: `["recordId"]` (single ref) or `["recordId1", "recordId2"]` (multi ref).

### related_ref
Automatically created when you add a `ref` column — it appears on the target table showing backlinks. Don't create these manually. The backlink column's `id` equals the source table's ID (e.g., if Expenses table `abc123` has a ref to Categories, Categories gets a `related_ref` column with `id: "abc123"`).

## Computed Types

### formula
Computed column using FORMULA.JS expressions.

```json
{
  "name": "Total",
  "type": "formula",
  "formula": {
    "expression": "${Quantity} * ${Unit Price}",
    "variablePath": {
      "Quantity":   ["COLUMN_ID_FOR_QUANTITY"],
      "Unit Price": ["COLUMN_ID_FOR_UNIT_PRICE"]
    },
    "outputType": "number"
  }
}
```

| formula field | Required | Description |
|---------------|----------|-------------|
| `expression` | Yes | FORMULA.JS expression. Wrap column refs as `${ExactColumnName}` — the `$` prefix is MANDATORY, plain `{Name}` is NOT substituted. |
| `variablePath` | Yes | Every `${Name}` in the expression must have a matching `"Name"` key here, mapped to a column-ID array. |
| `outputType` | Yes | `number`, `text`, `long_text`, `date`, `boolean`, `object`, `object_array`, or `text_array`. |

**Full reference (syntax, all functions, paths for refs / user / rollups, testing)**: [formulas.md](formulas.md). Do not write a formula without reading it — the syntax rules are strict and silent failures are common.

Common formulas (all use `${…}` — note the `$`):
- `${Qty} * ${Price}` — multiplication (prefer `*` over `PRODUCT` for two operands)
- `SUM(${A}, ${B}, ${C})` — addition
- `IF(${Status} == "Active", "Yes", "No")` — conditional (`==`, not `=`; double quotes for strings)
- `CONCATENATE(${First}, " ", ${Last})` — string join
- `DATEDIF(${Start}, ${End}, "D")` — date difference in days (uppercase unit)
- `ROUND(${Total} * 0.1, 2)` — percentage calculation

**Never use placeholder syntax** like `{VAR1}`, `[field]`, `<col>`, `COLUMN_NAME` — the transformer cannot resolve these and the formula will silently fail. Always use real column names from `GET /table/$TABLE_ID`.

### rollup
Aggregates data from a linked (child/referenced) table. Rollups use `refTable` + `formula` — there is NO `rollupConfig` field.

**Example: SUM of child table's Amount column**
```json
{
  "name": "Total Order Value",
  "type": "rollup",
  "refTable": {
    "_id": "CHILD_TABLE_ID"
  },
  "formula": {
    "expression": "SUM(${Id})",
    "variablePath": {
      "Id": ["BACKLINK_COL_ID", "SOURCE_VALUE_COL_ID"]
    }
  }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `refTable._id` | Yes | ID of the child/source table to aggregate FROM |
| `formula.expression` | Yes | Aggregate expression: `SUM(${Id})`, `COUNTA(${Id})`, `AVERAGE(${Id})`, `MIN(${Id})`, `MAX(${Id})`, `MEDIAN(${Id})`, `MODE(${Id})` |
| `formula.variablePath` | Yes | Map with one entry: `{"Id": ["backlinkColId", "sourceValueColId"]}` |

**variablePath explained**: The array `["backlinkColId", "sourceValueColId"]` contains:
1. `backlinkColId` — The `related_ref` column on the CHILD table that links back to THIS table. Its `id` equals THIS table's ID.
2. `sourceValueColId` — The column on the CHILD table whose values are aggregated (e.g., an Amount number column).

**Shorthand for COUNT**: To just count linked records, set `typeOptions`:
```json
{
  "name": "Item Count",
  "type": "rollup",
  "refTable": {"_id": "CHILD_TABLE_ID"},
  "typeOptions": {"isCount": true}
}
```

**Supported aggregate functions**: `SUM`, `COUNTA`, `COUNT`, `AVERAGE`, `AVG`, `MIN`, `MAX`, `MEDIAN`, `MODE`

**How rollups connect to backlinks**: When you create a `ref` on Table A (child) pointing to Table B (parent), Table B gets an auto-created `related_ref` column whose `id` equals Table A's table ID. Use:
- `refTable._id` = Table A's ID (the child table)
- `backlinkColId` in variablePath = Table A's table ID (same as `related_ref` column ID on Table B)
- `sourceValueColId` in variablePath = column ID on Table A to aggregate

**Example**: Expenses table (`abc123`) has a ref to Expense Reports. Expense Reports gets a `related_ref` with `id: "abc123"`. To add a SUM rollup of Expenses.Amount (`BCid`) on Expense Reports:
```json
{
  "name": "Total Amount",
  "type": "rollup",
  "refTable": {"_id": "abc123"},
  "formula": {
    "expression": "SUM(${Id})",
    "variablePath": {"Id": ["abc123", "BCid"]}
  }
}
```

### auto_fill
Auto-populates values from an **unrelated** source table by filter-matching. Different from `ref` (no relationship needed) and from `ai_column` (no LLM involved). See [build-autofill-columns/SKILL.md](../../build-autofill-columns/SKILL.md) for the full workflow.

```json
{
  "name": "Catalog Price",
  "type": "auto_fill",
  "autoFillConfig": {
    "sourceTableId": "<SOURCE_TABLE_ID>",
    "displayColumn": "<SOURCE_DISPLAY_COL_ID>",
    "returnColumns": ["<SOURCE_DISPLAY_COL_ID>", "<SOURCE_PRICE_COL_ID>"],
    "filters": {
      "conditions": [{
        "colId": "<SOURCE_SKU_COL_ID>",
        "opr": "eq",
        "formula": {
          "expression": "${SKU}",
          "variablePath": {"SKU": ["<CURRENT_SKU_COL_ID>"]}
        }
      }],
      "logicalOperator": "and"
    },
    "outputColumns": [
      {"columnId": "<TARGET_PRICE_COL_ID>", "outputColumnId": "<SOURCE_PRICE_COL_ID>"}
    ],
    "triggerColumns": ["<CURRENT_SKU_COL_ID>"],
    "maxRecords": 1,
    "mode": "fill"
  }
}
```

`filters` follows the standard filter shape (see [filtering.md](filtering.md)) with one extension: a condition's `value` may be replaced by a `formula` payload that resolves against the current record at evaluation time.

### ai_column
LLM-generated content based on a prompt that references other columns by ID.

```json
{
  "name": "Summary",
  "type": "ai_column",
  "aiConfig": {
    "prompt": "Summarize this record: Name is {{COLUMN_ID_NAME}}, Status is {{COLUMN_ID_STATUS}}",
    "autoUpdate": false,
    "outputType": "text"
  }
}
```

The prompt uses `{{COLUMN_ID}}` placeholders that are replaced with the record's values when the AI runs. `outputType` is `"text"` or `"number"`. Set `autoUpdate: true` to recompute when referenced inputs change.

### auto_seq
Auto-incrementing sequence number. Usually created automatically as the "Id" column.
```json
{"name": "Order #", "type": "auto_seq"}
```

## Specialized Types

### address
Compound address field with subfields (street, city, state, zip, country).
```json
{"name": "Address", "type": "address"}
```

### html
Rich HTML content field.
```json
{"name": "Rich Content", "type": "html"}
```

### json
JSON data field.
```json
{"name": "Metadata", "type": "json"}
```

### currency_code
Currency selector dropdown.
```json
{"name": "Currency", "type": "currency_code"}
```

## Number Formatting

After creating a number column, configure formatting via update:

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/table/$TABLE_ID/column/$COLUMN_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "typeOptions": {
      "format": "decimal",
      "precision": 2,
      "showThousandsSeparator": true,
      "separatorFormat": "comma-period",
      "abbreviation": null,
      "allowNegative": true
    },
    "currency": {"code": "USD", "symbol": "$"}
  }'
```

| Option | Values | Notes |
|--------|--------|-------|
| `format` | `decimal`, `integer` | |
| `precision` | 0-8 | Decimal places |
| `showThousandsSeparator` | boolean | `1,234` vs `1234` |
| `separatorFormat` | `comma-period`, `period-comma`, `space-comma`, `space-period` | Regional format |
| `abbreviation` | `null`, `thousand`, `million`, `billion` | `1.2K`, `3.4M` |
| `currency` | `{code, symbol}` | Prepends symbol |

## Duration Columns

Duration is a number column with sub-type configuration:

```json
{
  "name": "Time Spent",
  "type": "number",
  "subType": "duration",
  "precision": "hours",
  "durationFormat": "h:mm"
}
```

| Param | Values |
|-------|--------|
| `precision` | `hours`, `days` |
| `durationFormat` | `h:mm`, `h:mm:ss` |
