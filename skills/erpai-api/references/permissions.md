# Permissions API

Roles, user assignments, and invitations. These use the **permission service** (`/v1/permission/...`), not the app-builder API.

## Roles

### List Roles

```bash
curl -s "$BASE_URL/v1/permission/role?moduleRef=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, name, code}'
```

### Create Role

```bash
curl -s -X POST "$BASE_URL/v1/permission/role" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Sales Manager",
    "code": "sales_manager",
    "moduleRef": "'$APP_ID'",
    "description": "Can manage sales tables and view reports",
    "permissions": {
      "data": [
        {"subModule": "'$TABLE_ID_ORDERS'", "permissions": ["read", "create", "update", "delete"]},
        {"subModule": "'$TABLE_ID_PRODUCTS'", "permissions": ["read"]},
        {"subModule": "'$TABLE_ID_REPORTS'", "permissions": ["read"]}
      ]
    }
  }'
```

### Must-have
| Param | Type | Why |
|-------|------|-----|
| `name` | string | Role name ("Admin", "Sales Manager", "Viewer") |
| `moduleRef` | string | App ID this role belongs to |
| `permissions.data` | array | Table-level permission grants |

### Permission values
- `read` — View records
- `create` — Create new records
- `update` — Edit existing records
- `delete` — Delete records

Each entry in `permissions.data`:
- `subModule`: Table ID
- `permissions`: Array of permission strings

### Update Role

```bash
curl -s -X PATCH "$BASE_URL/v1/permission/role/$ROLE_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Senior Sales Manager", "permissions": {"data": [...]}}'
```

### Delete Role

```bash
curl -s -X DELETE "$BASE_URL/v1/permission/role/$ROLE_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## User-Role Mappings

### List App Users with Roles

```bash
curl -s "$BASE_URL/v1/permission/user-role-mapping/app-users?moduleRef=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {iamUserId, email, roles}'
```

### Assign Roles to Users

```bash
curl -s -X PATCH "$BASE_URL/v1/permission/user-role-mapping" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "module": "APP",
    "moduleRef": "'$APP_ID'",
    "data": [
      {"iamUserId": "user_abc123", "roleIds": ["role_id_1", "role_id_2"]}
    ]
  }'
```

### Remove User from App

```bash
curl -s -X DELETE "$BASE_URL/v1/permission/user-role-mapping" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "module": "APP",
    "moduleRef": "'$APP_ID'",
    "data": [{"iamUserId": "user_abc123"}]
  }'
```

## Invitations

### Invite User

```bash
curl -s -X POST "$BASE_URL/v1/permission/user-invite/invite-to-org" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "'$APP_ID'",
    "invites": [
      {"email": "john@company.com", "roleIds": ["role_id_1"], "message": "Welcome to the team!"}
    ]
  }'
```

### Bulk Invite

```bash
curl -s -X POST "$BASE_URL/v1/permission/user-invite/multi-app-batch" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "'$APP_ID'",
    "invites": [
      {"email": "alice@company.com", "roleIds": ["role_id_1"]},
      {"email": "bob@company.com", "roleIds": ["role_id_2"]},
      {"email": "carol@company.com", "roleIds": ["role_id_1"]}
    ],
    "defaultMessage": "You have been invited to our app"
  }'
```

### List Pending Invites

```bash
curl -s "$BASE_URL/v1/permission/user-invite?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" | jq '.data[] | {_id, email, status}'
```

### Cancel Invite

```bash
curl -s -X DELETE "$BASE_URL/v1/permission/user-invite/$INVITE_ID?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY"
```

## Common Role Patterns

| Role | Typical Permissions |
|------|-------------------|
| Admin | All tables: read, create, update, delete |
| Manager | Most tables: read, create, update. Some: delete |
| Staff / User | Assigned tables: read, create, update |
| Viewer | All tables: read only |
| External | Specific tables: read only |

## Gotchas

- `moduleRef` is the app ID — this is what scopes roles to an app
- Permission `subModule` is the table ID — permissions are table-level
- Role IDs come from the create response `body._id`
- User IDs (`iamUserId`) come from the user-role-mapping list or invite responses
- Invites send an email — the user must accept before they appear in the app
- The permission API is a separate service from app-builder, but uses the same auth token
