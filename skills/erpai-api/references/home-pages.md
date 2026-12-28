# Home Pages & Custom Pages API

Home pages and custom HTML pages served within the ERPAI app.

Base path: `/v1/agent/app/custom-pages`

## Custom Pages

### List Pages

```bash
curl -s "$BASE_URL/v1/agent/app/custom-pages?appId=$APP_ID&limit=50" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, slug, category}'
```

### Get Page by Slug

```bash
curl -s "$BASE_URL/v1/agent/app/custom-pages/slug/$SLUG?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

### Get Hydrated Page (with pre-fetched data)

```bash
curl -s "$BASE_URL/v1/agent/app/custom-pages/slug/$SLUG/hydrated?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

### Create Page

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/custom-pages?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Order Dashboard",
    "slug": "order-dashboard",
    "html": "<!DOCTYPE html><html>...</html>",
    "description": "Real-time order metrics and charts",
    "icon": "BarChart3",
    "category": "Analytics"
  }'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Page name shown in sidebar |
| `slug` | string | URL slug (lowercase, hyphens) |
| `html` | string | Full HTML content |

### Optional
| Param | Type | Notes |
|-------|------|-------|
| `description` | string | Page description |
| `icon` | string | Lucide icon name |
| `category` | string | Sidebar category group |

### Update Page

```bash
curl -s -X PUT "$BASE_URL/v1/agent/app/custom-pages/$PAGE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"html": "<!DOCTYPE html>...", "name": "Updated Dashboard"}'
```

### Delete Page

```bash
curl -s -X DELETE "$BASE_URL/v1/agent/app/custom-pages/$PAGE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

### Reorder Pages

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/custom-pages/reorder?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"pageIds": ["page_id_1", "page_id_2", "page_id_3"]}'
```

## Home Page Config

Home pages are special custom pages with `pageType: "home"`. They support role-based configs.

### Resolve Home (get the active home config for current user)

```bash
curl -s "$BASE_URL/v1/agent/app/custom-pages/home/resolve?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

Optional: `roleId` query param to get home for a specific role.

### Create Home Config

```bash
curl -s -X POST "$BASE_URL/v1/agent/app/custom-pages?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Home",
    "pageType": "home",
    "config": {
      "greeting": "Welcome back",
      "sections": [
        {
          "type": "quickActions",
          "title": "Quick Actions",
          "actions": [
            {"label": "New Order", "icon": "Plus", "target": "create-record", "tableId": "TABLE_ID"},
            {"label": "View Pipeline", "icon": "Kanban", "target": "open-table", "tableId": "TABLE_ID"}
          ]
        },
        {
          "type": "recentRecords",
          "title": "Recent Orders",
          "tableId": "TABLE_ID",
          "limit": 5
        },
        {
          "type": "html",
          "title": "Announcements",
          "html": "<p>Q2 goals are live!</p>"
        }
      ]
    }
  }'
```

### Home Section Types

| Type | Description | Key fields |
|------|-------------|------------|
| `quickActions` | Button grid for common actions | `actions[]` with `label`, `icon`, `target`, `tableId` |
| `recentRecords` | Last N records from a table | `tableId`, `limit` |
| `html` | Custom HTML content | `html` string |
| `aiDigest` | AI-generated briefing | Pre-computed, stored in MongoDB |

### Quick Action Targets

| Target | Description | Required fields |
|--------|-------------|----------------|
| `create-record` | Open record creation form | `tableId` |
| `open-table` | Navigate to table | `tableId` |
| `navigate` | Go to a URL | `url` |
| `open-report` | Open a report | `reportId` |
| `run-workflow` | Execute a workflow | `workflowId` |
| `open-page` | Open a custom page | `pageSlug` |
| `external-link` | Open external URL | `url` |

### Update Home Config

```bash
curl -s -X PUT "$BASE_URL/v1/agent/app/custom-pages/$PAGE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"config": {...}}'
```

## Gotchas

- Custom pages use `/v1/agent/app/custom-pages` (this is NOT an agent API — it's served by the same Express server)
- Home pages have `pageType: "home"` to distinguish from regular custom pages
- Pages are served in iframes within the ERPAI app — use `window.ERPAI` for runtime config
- The `slug` must be unique within the app — lowercase, hyphens only
- HTML content should use the ERPAI runtime SDK, not hardcoded API keys
- Home configs can be role-specific — pass `roleId` to resolve for a specific role
