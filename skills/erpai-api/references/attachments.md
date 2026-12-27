# Private Record Attachments

Use this flow for source files that belong on records: invoices, receipts, contracts, scans, spreadsheets, images, and other private business documents. Do not use the public catalog-image endpoint for record files.

## Upload from a CLI or coding agent

The simplest non-browser path is the authenticated server-side upload endpoint. It accepts multipart form data and returns a storage-relative path.

```bash
FILE_PATH="/absolute/path/to/invoice.pdf"

UPLOAD_JSON=$(curl -sS -X POST \
  "$BASE_URL/v1/attachment/file-upload?appId=$APP_ID" \
  -H "Authorization: Bearer $API_KEY" \
  -F "file=@$FILE_PATH" \
  -F "file-entity=APP_BUILDER_ATTACHMENT_RECORD")

ATTACHMENT_PATH=$(jq -r '.relativePath // .path // .url // empty' <<<"$UPLOAD_JSON")
test -n "$ATTACHMENT_PATH"
```

Do not set `Content-Type: application/json` on multipart requests; `curl -F` supplies the boundary. Treat a missing path or a non-2xx response as a failed upload and do not save a dangling file cell.

For very large files, a client may use the presign → storage `PUT` → verify flow implemented by `erpai.uploadFile()`. Prefer the server-side endpoint above from a CLI because it is one authenticated request and works when direct storage hosts are blocked.

## File cell value

A `file` column accepts an array of attachment objects. Only use the supported keys shown below; arbitrary keys such as `name` or `size` fail validation.

```json
[
  {
    "path": "app-builder/attachments/.../invoice.pdf",
    "url": "app-builder/attachments/.../invoice.pdf",
    "title": "invoice.pdf",
    "type": "application/pdf",
    "tags": ["source"],
    "isProtected": true,
    "fileSize": 48213,
    "extension": "pdf"
  }
]
```

Allowed attachment keys: `path`, `url`, `title`, `type`, `tags`, `isProtected`, `fileSize`, `extension`. `path` or `url` is required. The other fields are optional.

Send the array directly as the cell value in current public record APIs:

```json
{
  "cells": {
    "<file-column-id>": [
      {
        "path": "<ATTACHMENT_PATH>",
        "title": "invoice.pdf",
        "type": "application/pdf",
        "tags": ["source"],
        "isProtected": true,
        "fileSize": 48213,
        "extension": "pdf"
      }
    ]
  }
}
```

## Resolve for download

Protected paths are not public URLs. Resolve one to a temporary download URL when needed:

```bash
curl -sS --get "$BASE_URL/v1/attachment/file-download" \
  -H "Authorization: Bearer $API_KEY" \
  --data-urlencode "appId=$APP_ID" \
  --data-urlencode "file=$ATTACHMENT_PATH"
```

Saved records should retain the protected relative path, not the temporary download URL.

## Browser/custom-page path

Inside an ERP AI custom page, use `erpai.uploadFile(file)` and save `result.attachment`. The runtime handles upload, verification, and canonical attachment construction. For durable parsing or OCR initiated by a page, pass the returned file metadata to a Proto workflow; see `build-page/references/workflow-pages.md`.

## Verification

After creating or updating the record:

1. Fetch the saved record by ID.
2. Confirm the file cell contains the expected protected path.
3. Resolve the path through `file-download` when end-to-end file availability matters.

Do not report the source as saved when extraction succeeded but the record write or attachment verification failed.
