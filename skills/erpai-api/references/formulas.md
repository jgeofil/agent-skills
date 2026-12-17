# Formula Columns Reference

Comprehensive guide to formula expressions, `variablePath`, supported functions, and verification. Read this end-to-end before creating any formula column — the syntax has subtle rules that the API does NOT forgive.

## How formulas are evaluated (backend reality)

The backend evaluation pipeline (see `app-builder-api/src/utils/formula-expression.ts`):

1. **Variable substitution** — every `${VariableName}` in the expression is replaced with the record's cell value. The regex used is `\$\{VariableName\}` — the `$` prefix is MANDATORY.
2. **Function prefixing** — recognized function names (`SUM`, `IF`, `CONCATENATE`, …) are prefixed with `formulajs.` so they resolve against the `@formulajs/formulajs` package.
3. **Custom functions** — `DATEDIF`, `EXCHANGE_RATE`, `ADD_DAYS` are resolved separately by the server before eval.
4. **JavaScript eval** — the final string is run as a JS expression.

> **Because of step 1**, writing `PRODUCT({Quantity}, {Price})` will NOT substitute anything — you get raw identifiers that throw `Quantity is not defined`. You MUST write `PRODUCT(${Quantity}, ${Price})`.

## The four pieces of a formula payload

```json
{
  "name": "Line Total",
  "type": "formula",
  "formula": {
    "expression": "${Quantity} * ${Unit Price}",
    "variablePath": {
      "Quantity":   ["QUANTITY_COL_ID"],
      "Unit Price": ["PRICE_COL_ID"]
    },
    "outputType": "number"
  }
}
```

| Field | Required | Rule |
|-------|----------|------|
| `expression` | Yes | Every variable reference wrapped as `${ExactColumnName}`. Every function UPPERCASE. |
| `variablePath` | Yes | One entry per unique `${...}` in the expression. Key = the exact name inside the braces. Value = array of column IDs (see "Paths" below). |
| `outputType` | Yes | `"number" \| "text" \| "long_text" \| "date" \| "boolean" \| "object" \| "object_array" \| "text_array"`. Pick from the return type — see "Output type inference". |
| `editable` | No | Usually `false` (formula columns shouldn't be hand-edited). |

**Critical**: every key in `variablePath` MUST appear verbatim inside a `${…}` in the expression, and every `${…}` in the expression MUST appear as a key in `variablePath`. Any mismatch = silent wrong value at evaluation.

## Syntax rules

- **Variable wrapping**: `${Column Name}` — with `$`. Preserve spaces and punctuation exactly as the column is named. Case-sensitive.
- **Functions**: UPPERCASE only (`SUM`, `IF`, `CONCATENATE`, `ROUND`, `DATEDIF`, …). Lowercase won't resolve.
- **Strings**: wrap in double quotes: `"Active"`, `"Yes"`. Not single quotes.
- **Operators**:
  - Arithmetic: `+ - * / ^`
  - Comparison: `==` `!=` `>` `<` `>=` `<=`  (use `==`, NOT `=`)
  - Logical: `&&` (or `AND(...)`), `||` (or `OR(...)`), `!` (or `NOT(...)`)
- **No JS semicolons, no variable declarations, no lambdas.** It's an expression, not a statement.
- **Constants are allowed**: `100`, `"OK"`, `true`, `TODAY()`.

## FORBIDDEN patterns (these silently break)

These are the mistakes that look right but DO NOT work:

| Wrong | Why it breaks | Right |
|-------|---------------|-------|
| `{Quantity} * {Price}` | No `$` prefix → not substituted → raw identifier throws | `${Quantity} * ${Price}` |
| `{VAR1} - {VAR2}` | Placeholder syntax, no such columns exist | Use real column names: `${Revenue} - ${Cost}` |
| `[Quantity] * [Price]` | Square brackets are not variable syntax | `${Quantity} * ${Price}` |
| `<Qty> + <Tax>` | Angle brackets aren't variable syntax | `${Qty} + ${Tax}` |
| `Quantity * Price` (unwrapped) | Bare identifiers throw at eval | `${Quantity} * ${Price}` |
| `sum(${A}, ${B})` | Lowercase function → not prefixed with `formulajs.` | `SUM(${A}, ${B})` |
| `${status} == 'Active'` | Single quotes | `${Status} == "Active"` |
| `${Price} = 100` | Single `=` is assignment in JS, you need comparison | `${Price} == 100` |
| `DAYDIF(${Start}, ${End})` | Not a real function | `DATEDIF(${Start}, ${End}, "D")` |
| Missing a key in `variablePath` for a `${Foo}` in expression | Backend can't resolve → formula errors | Add `"Foo": ["colId"]` to `variablePath` |

## Paths (the array in `variablePath`)

The value for each `variablePath` entry is ALWAYS an array. Shape depends on what the variable refers to:

| Variable type | Expression | `variablePath` value |
|---------------|-----------|----------------------|
| Same-table column | `${Quantity}` | `["COLUMN_ID"]` — one ID, the column on this table |
| Reference lookup | `${Customer->Name}` | `["REF_COL_ID", "TARGET_COL_ID"]` — the ref column on this table, then the column on the referenced table |
| Current user field | `${Current User->Email}` | `["$USER", "USER_FIELD_COL_ID"]` — literal `"$USER"` then the column on the users table |
| Rollup aggregation | `SUM(${Amount})` (on a rollup col) | `["BACKLINK_COL_ID", "CHILD_VALUE_COL_ID"]` — the `related_ref` ID (equals THIS table's ID), then the column on the child table |

For reference lookups you can also chain: `${Order->Customer->Email}` → `["ORDER_REF_ID", "CUSTOMER_REF_ID", "EMAIL_ID"]`.

## Supported functions

### formula.js (UPPERCASE, use directly)

- **Math**: `ABS CEILING FLOOR INT LN LOG LOG10 MOD POWER PRODUCT QUOTIENT ROUND ROUNDDOWN ROUNDUP SIGN SQRT SUM SUMIF SUMIFS SUMPRODUCT TRUNC RAND RANDBETWEEN MROUND`
- **Logical**: `AND FALSE IF IFS IFERROR IFNA NOT OR SWITCH TRUE XOR LOOKUP MATCH INDEX`
- **Date**: `DATE DATEVALUE DAY DAYS DAYS360 EDATE EOMONTH HOUR MINUTE ISOWEEKNUM MONTH NETWORKDAYS NOW SECOND TIME TIMEVALUE TODAY WEEKDAY YEAR WEEKNUM WORKDAY YEARFRAC`
- **Text**: `CHAR CLEAN CODE CONCATENATE EXACT FIND LEFT LEN LOWER MID NUMBERVALUE PROPER REGEXEXTRACT REGEXMATCH REGEXREPLACE REPLACE REPT RIGHT ROMAN SEARCH SPLIT SUBSTITUTE T TRIM TEXTJOIN UNICHAR UNICODE UPPER TEXT`
- **Statistical**: `AVEDEV AVERAGE AVERAGEA AVERAGEIF AVERAGEIFS CORREL COUNT COUNTA COUNTBLANK COUNTIF COUNTIFS COUNTUNIQUE GEOMEAN HARMEAN LARGE MAX MAXA MEDIAN MIN MINA PERCENTILEINC PERCENTRANKINC PERMUT QUARTILEINC RANKAVG RANKEQ SMALL STANDARDIZE STDEVS TRIMMEAN`
- **Financial**: `ACCRINT CUMIPMT CUMPRINC DB DDB EFFECT FV FVSCHEDULE IPMT IRR ISPMT MIRR NOMINAL NPER NPV PDURATION PMT PPMT PV RATE`
- **Engineering/conversions**: `BIN2DEC BIN2HEX BIN2OCT BITAND BITLSHIFT BITOR BITRSHIFT BITXOR CONVERT DEC2BIN DEC2HEX DEC2OCT DELTA GESTEP HEX2BIN HEX2DEC HEX2OCT OCT2BIN OCT2DEC OCT2HEX`

### Custom functions (not in formula.js — implemented server-side)

| Function | Signature | Notes |
|----------|-----------|-------|
| `DATEDIF(start, end, unit)` | unit ∈ `"Y" "M" "D" "MD" "YM" "YD" "H" "MIN" "S" "MS"` | Prefer over `DAYS` when you need non-day units |
| `EXCHANGE_RATE(currencyCode, date)` | e.g. `EXCHANGE_RATE("USD", TODAY())` | Returns exchange rate for that day |
| `ADD_DAYS(date, n)` | Adds `n` days to `date` | Returns a date |

## Output type inference

Pick `outputType` from what the TOP-LEVEL expression returns:

| Return shape | `outputType` |
|--------------|--------------|
| Arithmetic, `SUM`, `COUNT`, `AVERAGE`, `LEN`, `ROUND`, `DATEDIF`, financial funcs | `"number"` |
| `CONCATENATE`, `LEFT`, `RIGHT`, `MID`, `UPPER`, `LOWER`, `TRIM`, `SUBSTITUTE`, `TEXT`, `TEXTJOIN` | `"text"` |
| `DATE`, `TODAY`, `NOW`, `EDATE`, `EOMONTH`, `WORKDAY`, `ADD_DAYS` | `"date"` |
| `AND`, `OR`, `NOT`, `EXACT`, `ISEVEN`, `ISODD`, `REGEXMATCH`, comparisons | `"boolean"` |

For `IF` / `IFS` / `SWITCH` / `IFERROR`, infer from the RETURN branches:
- `IF(${x} > 0, "yes", "no")` → `"text"`
- `IF(${x} > 0, 1, 0)` → `"number"`
- `IF(${x} > 0, TODAY(), NULL)` → `"date"`

## Canonical examples

### Arithmetic on same-table columns
```json
"formula": {
  "expression": "${Quantity} * ${Unit Price}",
  "variablePath": {
    "Quantity":   ["q_col_id"],
    "Unit Price": ["p_col_id"]
  },
  "outputType": "number"
}
```

### Conditional with string output
```json
"formula": {
  "expression": "IF(${Amount} > 1000, \"High\", \"Low\")",
  "variablePath": {"Amount": ["amt_col_id"]},
  "outputType": "text"
}
```
> Note the `\"` escaping inside JSON strings.

### Days between two dates
```json
"formula": {
  "expression": "DATEDIF(${Start Date}, ${End Date}, \"D\")",
  "variablePath": {
    "Start Date": ["start_col_id"],
    "End Date":   ["end_col_id"]
  },
  "outputType": "number"
}
```

### Concatenate first and last name
```json
"formula": {
  "expression": "CONCATENATE(${First Name}, \" \", ${Last Name})",
  "variablePath": {
    "First Name": ["first_col_id"],
    "Last Name":  ["last_col_id"]
  },
  "outputType": "text"
}
```

### Reference lookup (pull a field from the referenced table)
```json
"formula": {
  "expression": "${Customer->Email}",
  "variablePath": {
    "Customer->Email": ["customer_ref_col_id", "email_col_id_on_customers_table"]
  },
  "outputType": "text"
}
```

### Current user field
```json
"formula": {
  "expression": "${Current User->Email}",
  "variablePath": {
    "Current User->Email": ["$USER", "email_col_id_on_users_table"]
  },
  "outputType": "text"
}
```

### Rollup (SUM of child table's Amount)
```json
"formula": {
  "expression": "SUM(${Amount})",
  "variablePath": {
    "Amount": ["backlink_col_id_on_child", "amount_col_id_on_child"]
  }
}
```

### Percent-of-total (rounded)
```json
"formula": {
  "expression": "ROUND(${Total} * 0.1, 2)",
  "variablePath": {"Total": ["total_col_id"]},
  "outputType": "number"
}
```

### Constant default
```json
"formula": {
  "expression": "100",
  "variablePath": {},
  "outputType": "number"
}
```

## REQUIRED verification step — test with real values

The moment you create a formula column, verify it computes correctly. There are two supported ways:

### Option A — `formula/preview` (no record needed, fastest)

Simulate cell values and ask the backend to evaluate. Ideal for smoke-testing right after creation.

```bash
# 1. Create the formula column and capture its ID
FORMULA_COL_ID=$(curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/column?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Line Total",
    "type": "formula",
    "formula": {
      "expression": "${Quantity} * ${Unit Price}",
      "variablePath": {
        "Quantity":   ["QUANTITY_COL_ID"],
        "Unit Price": ["PRICE_COL_ID"]
      },
      "outputType": "number"
    }
  }' | jq -r '.body.id // .id')

# 2. Preview with mock cell values (keys are column IDs of the referenced columns)
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/formula/preview?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "formulaColumnIds": ["'$FORMULA_COL_ID'"],
    "cells": {
      "QUANTITY_COL_ID": 3,
      "PRICE_COL_ID": 25
    }
  }' | jq
# Expected: response.response["<FORMULA_COL_ID>"] == 75
```

If the returned value is `null`, `NaN`, an error string, or disagrees with hand math — the formula is wrong. Fix the expression / `variablePath` and retry.

### Option B — evaluate over existing records

If the table already has records, re-run the formula across them and spot-check:

```bash
# Recompute the formula for every existing record
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/evaluate/$FORMULA_COL_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" -H "Content-Type: application/json" -d '{}'

# Fetch a small page and verify the computed value
curl -s -X POST "$BASE_URL/v1/app-builder/table/$TABLE_ID/paged-record?appId=$APP_ID&pageNo=1&pageSize=3" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}' \
  | jq '.data[] | {id: ._id, computed: .cells["'$FORMULA_COL_ID'"]}'
```

Do the math yourself on at least one record's inputs and confirm the computed value matches. If it doesn't match, the formula — not the record — is wrong.

### What counts as "tested"

A formula is NOT done until:
1. Creation succeeded (201/200 with a column ID in the response).
2. A preview or record evaluation returned a value of the correct `outputType`.
3. You have manually verified that value against at least one concrete input.

Skipping any of these three is how broken formulas ship.

## Self-check before you POST

Walk this checklist before sending the request. If you can't check every box, fix the expression first.

- [ ] Every identifier is wrapped: `${Name}` not `{Name}` / `[Name]` / `<Name>` / bare `Name`.
- [ ] Every `${Foo}` has a matching `"Foo"` key in `variablePath`, and every key appears as a `${…}`.
- [ ] All column names are copied verbatim from `GET /table/$TABLE_ID` — same spaces, same case.
- [ ] All function names are UPPERCASE and in the supported list (or `DATEDIF` / `EXCHANGE_RATE` / `ADD_DAYS`).
- [ ] `variablePath` values are arrays of strings (column IDs), never bare strings.
- [ ] For ref / user / rollup paths, the array has the correct SHAPE (2+ elements, `$USER` where needed).
- [ ] Strings use `"double quotes"`; comparisons use `==` / `!=`, not `=`.
- [ ] `outputType` matches what the top-level expression actually returns.
- [ ] You have a plan to verify via `formula/preview` or record evaluation right after POST.
