# Documents API

Rich-text documents stored within an app. Supports folders for organization.

## List Documents

```bash
curl -s "$BASE_URL/v1/app-builder/app-document?appId=$APP_ID&pageNo=1&pageSize=30" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, emoji}'
```

Query params: `q` (search), `folderId`, `pageNo`, `pageSize`.

## Get Document

```bash
curl -s "$BASE_URL/v1/app-builder/app-document/$DOC_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq .body
```

Returns full document including `content` (BlockNote JSON format).

## Create Document

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app-document?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Q1 Sales Review",
    "emoji": "📊",
    "content": [],
    "isDraft": false
  }'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Document title |

### Optional
| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `content` | array | `[]` | BlockNote content blocks |
| `emoji` | string | — | Emoji icon for the document |
| `coverImage` | string | — | Cover image URL |
| `folderId` | string | — | Folder to place document in |
| `isDraft` | boolean | `false` | Save as draft |

## Update Document

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/app-document/$DOC_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Q1 Sales Review - Final", "content": [...]}'
```

## Delete Document

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/app-document/$DOC_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Duplicate Document

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app-document/$DOC_ID/duplicate?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"title": "Q1 Sales Review (Copy)"}'
```

## Folders

### List Folders

```bash
curl -s "$BASE_URL/v1/app-builder/app-document-folder?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

### Create Folder

```bash
curl -s -X POST "$BASE_URL/v1/app-builder/app-document-folder?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Policies"}'
```

### Update Folder

```bash
curl -s -X PUT "$BASE_URL/v1/app-builder/app-document-folder/$FOLDER_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Company Policies"}'
```

### Delete Folder

```bash
curl -s -X DELETE "$BASE_URL/v1/app-builder/app-document-folder/$FOLDER_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Gotchas

- Document `content` is in BlockNote JSON format — an array of block objects
- Documents are app-scoped via the `appId` query param
- Folders are flat (no nesting) — use folder names to organize
- Deleting a folder does NOT delete its documents
