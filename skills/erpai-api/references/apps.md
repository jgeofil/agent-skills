# Apps API

App = a workspace containing tables, columns, records, views, workflows, etc.

## List Apps

```bash
curl -s "$BASE_URL/v1/app-builder/app?pageSize=30&pageNo=1&sortCol=UTDT&sortDir=-1" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, description}'
```

Query params: `q` (search), `pageSize`, `pageNo`, `sortCol`, `sortDir`, `appStatus`, `includeRoles` (boolean).

## Get App by ID

```bash
curl -s "$BASE_URL/v1/app-builder/app/$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

## Create App

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Procurement Hub",
    "description": "Track purchase orders, vendors, and inventory",
    "currency": "USD",
    "dateFormat": "MM/DD/YYYY",
    "timeZone": "America/New_York"
  }' | jq .body._id
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | App name shown in sidebar and header |

### Recommended
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `description` | string | — | Helps users understand the app's purpose |
| `currency` | string | `"USD"` | Default currency for number columns with currency formatting |
| `dateFormat` | string | `"MM/DD/YYYY"` | Options: `DD/MM/YYYY`, `YYYY-MM-DD`, `MM/DD/YYYY` |
| `timeZone` | string | — | IANA timezone (e.g. `America/New_York`) |
| `multiCurrency` | boolean | `false` | Enable multi-currency support |
| `country` | string | — | ISO country code |

### Response
```json
{
  "success": true,
  "body": {
    "_id": "abc123",
    "name": "Procurement Hub",
    "tenantId": "...",
    "createdAt": "...",
    "updatedAt": "..."
  }
}
```

## Update App

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/app/$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Procurement Hub v2", "description": "Updated description"}'
```

Also supports `theme`:
```json
{ "theme": { "name": "custom", "customBackground": "#1a1a2e", "customAccent": "#e94560" } }
```

## Delete App

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/app/$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Clear All Records (keep structure)

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/app/$APP_ID/clean-all-records" \
  -H "Authorization: Bearer $API_KEY"
```

## Gotchas

- `_id` in the response is the `appId` you use everywhere else
- Deleting an app is permanent — no undo
- `clean-all-records` deletes data but keeps tables, columns, views intact
