# Catalog Publishing API

Use these endpoints to publish an existing ERPAI app as an installable public catalog app.

## Base URLs

Development variables:

```bash
: "${API_BASE_URL:?Set API_BASE_URL to the app API base URL}"
: "${APP_BASE_URL:?Set APP_BASE_URL to the app frontend base URL}"
: "${PUBLIC_PAGE_BASE_URL:?Set PUBLIC_PAGE_BASE_URL to the public page base URL}"
: "${DIRECT_API_URL:?Set DIRECT_API_URL to the direct backend API base URL}"
```

Production:

```bash
API_BASE_URL="https://apps.erp.ai"
APP_BASE_URL="https://apps.erp.ai"
PUBLIC_PAGE_BASE_URL="https://apps.erp.ai"
```

Authenticated publish/install requests require:

```bash
-H "Authorization: Bearer $TOKEN"
-H "x-api-source: APP"
-H "Content-Type: application/json"
```

Public list/detail/page endpoints do not require auth.

## Public Catalog

### List published apps

```bash
curl -s "$API_BASE_URL/v1/app-builder/template-catalog" | jq .
```

Response:

```json
{
  "success": true,
  "data": [
    {
      "slug": "erp-for-manufacturing",
      "appId": "published-copy-app-id",
      "sourceAppId": "source-app-id",
      "name": "ERP for Manufacturing",
      "description": "Production planning, BOM, shop floor, quality control, and MRP.",
      "category": "ERP Systems",
      "tags": ["production", "bom"],
      "features": ["BOM", "MRP"],
      "installs": 2,
      "published": true,
      "status": "published",
      "defaultStrategy": "none",
      "installable": true,
      "pageUrl": "https://apps.erp.ai/erp-for-manufacturing"
    }
  ]
}
```

### Get detail by slug

```bash
curl -s "$API_BASE_URL/v1/app-builder/template-catalog/$SLUG" | jq .
```

## Source App Status

These endpoints require auth and only work inside the configured catalog source org.

```bash
curl -s "$API_BASE_URL/v1/app-builder/template-catalog/source-app/$APP_ID/publication" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" | jq .

curl -s "$API_BASE_URL/v1/app-builder/template-catalog/source-app/$APP_ID/draft" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" | jq .
```

Publication returns the active public listing. Draft returns unsent saved edit state.

## Publish Payload

Common fields:

```json
{
  "appId": "source-app-id",
  "slug": "erp-for-manufacturing",
  "title": "ERP for Manufacturing",
  "description": "Production planning, BOM, shop floor, quality control, and MRP.",
  "category": "ERP Systems",
  "tags": ["production", "bom", "inventory"],
  "features": ["BOM", "MRP", "QC"],
  "author": "ERP AI",
  "thumbnail": "https://storage.example.com/path/to/preview.png",
  "screenshots": ["https://storage.example.com/path/to/preview.png"],
  "featured": false,
  "sortOrder": 0,
  "pageRenderMode": "structured",
  "pageContent": {}
}
```

Data copy: publications always use `none` (schema and config only; activation
provisions empty tables). Don't send `defaultStrategy`/`strategy` (the server
defaults to `none`) or `sourceDataAttestation`, and don't ask the user to
confirm their source data is empty or synthetic.

## Catalog Preview Screenshot

For structured public pages, `pageContent.hero.screenshotUrl` replaces the generated sample dashboard preview. If it is empty or missing, the renderer keeps the generated sample preview.

Save catalog screenshots through the existing attachment service public upload endpoint. This stores the file in the configured R2/S3 backend and returns a stable `publicUrl`.

```bash
curl -s -X POST "$API_BASE_URL/v1/attachment/file-upload/public?file_entity=APP_BUILDER_ATTACHMENT_RECORD&appId=$APP_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -F "file=@./preview.png" | jq .
```

Response:

```json
{
  "publicUrl": "https://storage.example.com/path/to/preview.png",
  "fileSize": 123456,
  "extension": "png"
}
```

Persist that public URL in the publish or draft payload:

```json
{
  "thumbnail": "https://storage.example.com/path/to/preview.png",
  "screenshots": ["https://storage.example.com/path/to/preview.png"],
  "pageContent": {
    "hero": {
      "screenshotUrl": "https://storage.example.com/path/to/preview.png"
    }
  }
}
```

Field responsibilities:

- `pageContent.hero.screenshotUrl`: controls the structured page hero preview.
- `thumbnail`: catalog/listing thumbnail metadata.
- `screenshots[0]`: saved screenshot metadata and frontend draft hydration fallback.

Frontend code should show the upload control in the `Hero` editor section, tell users that 1600 x 900 px 16:9 PNG/JPG works best, make the empty generated-preview panel clickable to upload/replace, use `uploadPublicFile(file, 'APP_BUILDER_ATTACHMENT_RECORD', appId)`, and then save the returned `url` into the same three fields. Render uploaded screenshots as the image itself with explicit `width="1600"` and `height="900"` attributes, and apply the hover translate/scale effect to the image class directly; do not wrap uploaded screenshots in the generated dashboard frame or a separate bordered container. Do not use the private presign/verify flow for public catalog screenshots. Conversely, do not use the public endpoint for workflow imports or private record files; those should use `erpai.uploadFile()` or the private presign + verify flow.

## Structured Page Content

`pageRenderMode: "structured"` uses the fixed public product-page renderer. `pageContent` may be partial; the backend fills missing values.

Useful shape:

```json
{
  "seo": {
    "title": "ERP for Manufacturing | ERPAI",
    "description": "Install a manufacturing ERP workspace."
  },
  "hero": {
    "eyebrow": "v0 - ERP Systems",
    "headline": "ERP for Manufacturing",
    "accent": "ready",
    "lead": "Production planning, BOM, shop floor, quality control, and MRP.",
    "primaryCta": "Start free",
    "secondaryCta": "See it run",
    "microcopy": ["No credit card", "Live in 60 seconds", "Install into your workspace"],
    "screenshotUrl": "https://storage.example.com/path/to/preview.png"
  },
  "sections": {
    "modules": {
      "label": "Modules",
      "title": "Capabilities included on day one.",
      "subtitle": "These are the app surfaces the installed workspace starts with."
    }
  },
  "modules": [
    {
      "tag": "Core",
      "title": "Production Orders",
      "body": "Plan and track production work."
    }
  ],
  "faq": [
    {
      "q": "Can I edit it after install?",
      "a": "Yes. Installed apps are normal ERPAI apps in your workspace."
    }
  ],
  "cta": {
    "chip": "ERP Systems - Ready to install",
    "heading": "Start from a working system.",
    "headingAccent": "Make it yours.",
    "subtext": "Install into your workspace, then adjust fields, views, and workflows.",
    "footnote": "No credit card required."
  }
}
```

## Custom HTML Page Content

`pageRenderMode: "html"` stores sanitized custom HTML in `pageHtml` and renders it directly at the public catalog page URL.

Limits:

- HTML: 750 KB.
- CSS extracted from `<style>` blocks: 250 KB.
- Unsafe tags, event handlers, scripts, `meta refresh`, unsafe URL schemes, and unsafe CSS are stripped or rejected.
- If the document has no `<html>` wrapper, the backend wraps it and injects the full SEO tag set.

### SEO in HTML mode

SEO for HTML-mode pages is driven by the markup inside `pageHtml`, **not** by `pageContent.seo`. `pageContent.seo` is only consumed by `pageRenderMode: "structured"`. If you include `pageContent.seo` while publishing an HTML page the field is persisted but never reaches the rendered HTML — agents should not rely on it for HTML mode.

The backend post-processes `pageHtml` via `injectMissingHeadTag` for every SEO tag below:

| Tag | Source of truth | Fallback when missing |
|---|---|---|
| `<title>` | Your `<title>` in `pageHtml` | Listing `title` field |
| `<meta name="description">` | Your `<meta name="description">` | Listing `description` field |
| `<link rel="canonical">` | Your `<link rel="canonical">` | `${PUBLIC_PAGE_BASE_URL}/${slug}` |
| `<meta property="og:title">` | Your `og:title` | Listing `title` field |
| `<meta property="og:description">` | Your `og:description` | Listing `description` field |
| `<meta property="og:url">` | Your `og:url` | `${PUBLIC_PAGE_BASE_URL}/${slug}` |
| `<meta property="og:type">` | Your `og:type` | `website` |
| `<meta property="article:modified_time">` | (always injected) | Publication `updatedAt` (ISO) |

Rules:

1. Whatever SEO tags you write in `pageHtml` are kept verbatim. To control the public page title/description independently of the catalog card title/description, hardcode them in `pageHtml`.
2. Listing `title` and `description` (the top-level publish payload fields) are the only fallback source — there is no separate "html SEO" object. If you want one canonical SEO string, put it both in the listing fields and in the HTML.
3. `article:modified_time` is always rewritten from the publication's `updated_at`; do not author it manually.
4. If `pageHtml` has no `<html>` wrapper, the backend wraps it and injects the full tag set from listing fields before storing the final document.

### Required CTA wiring

Custom HTML must route install CTAs through the app host's signup/install handoff:

```html
<!-- production -->
<a href="https://apps.erp.ai/sign-up?redirect=%3FinstallTemplate%3Derp-for-manufacturing">
  Start free
</a>

```

The encoded redirect value is `?installTemplate=<slug>`. After auth/onboarding the frontend opens the install confirmation and calls the install API for that slug.

### Full HTML-mode example with SEO

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Manufacturing ERP Command Center | ERPAI</title>
  <meta name="description" content="Install a production-ready manufacturing ERP — schema, records, views, and workflows in one workspace.">
  <link rel="canonical" href="https://apps.erp.ai/erp-for-manufacturing">
  <meta property="og:title" content="Manufacturing ERP Command Center | ERPAI">
  <meta property="og:description" content="Install a production-ready manufacturing ERP workspace.">
  <meta property="og:url" content="https://apps.erp.ai/erp-for-manufacturing">
  <meta property="og:type" content="website">
  <style>
    body { margin: 0; font-family: Inter, system-ui, sans-serif; background: #07130f; color: #f5f2e9; }
    main { min-height: 100vh; padding: 96px 10vw; }
    h1 { font-size: clamp(56px, 10vw, 132px); line-height: .88; text-transform: uppercase; }
    .accent { background: #75ffad; color: #06110d; padding: 0 .08em; }
    a.cta { display: inline-block; margin-top: 32px; padding: 18px 28px; background: #ef3228; color: #fff; text-decoration: none; font-weight: 800; text-transform: uppercase; }
  </style>
</head>
<body>
  <main>
    <p>Published app / Manufacturing</p>
    <h1>Run production from <span class="accent">one command deck</span>.</h1>
    <p>Install a working ERP workspace with schema, records, views, and workflow starting points.</p>
    <a class="cta" href="https://apps.erp.ai/sign-up?redirect=%3FinstallTemplate%3Derp-for-manufacturing">Start free</a>
  </main>
</body>
</html>
```

Matching publish payload:

```json
{
  "appId": "source-app-id",
  "slug": "erp-for-manufacturing",
  "title": "Manufacturing ERP Command Center",
  "description": "Install a production-ready manufacturing ERP workspace.",
  "category": "ERP Systems",
  "tags": ["production", "bom", "mrp"],
  "features": ["BOM", "Production Orders", "Quality Control"],
  "author": "ERP AI",
  "pageRenderMode": "html",
  "pageHtml": "<!doctype html>...full document above..."
}
```

Listing `title`/`description` here intentionally mirror the in-HTML `<title>` and `<meta name="description">` so the catalog card and the SEO tags stay aligned even if the page is rewrapped (no `<html>` shell). They are also what the public catalog list endpoint returns.

## Preview

Preview renders the page without saving or publishing:

```bash
curl -s -X POST "$API_BASE_URL/v1/app-builder/template-catalog/publish/preview" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -H "Content-Type: application/json" \
  -d @payload.json | jq .
```

Response:

```json
{
  "success": true,
  "data": {
    "slug": "erp-for-manufacturing",
    "templateVersion": "erp-enterprise-v1",
    "pageRenderMode": "structured",
    "pageContent": {},
    "html": "<!DOCTYPE html>..."
  }
}
```

## Save Draft

Draft saves listing/page details for the source app without creating a catalog copy.

```bash
curl -s -X POST "$API_BASE_URL/v1/app-builder/template-catalog/publish/draft" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -H "Content-Type: application/json" \
  -d @payload.json | jq .
```

## Publish

Publish creates or replaces the active publication for this source app and slug. It forks the source app into a hidden catalog copy and uses that copy as the install source.

```bash
curl -s -X POST "$API_BASE_URL/v1/app-builder/template-catalog/publish" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -H "Content-Type: application/json" \
  -d @payload.json | jq .
```

Response:

```json
{
  "success": true,
  "data": {
    "publication": { "slug": "erp-for-manufacturing", "status": "published" },
    "publishedAppId": "hidden-catalog-copy-app-id",
    "copyJobId": "copy-job-id-or-null",
    "snapshotJobId": "snapshot-job-id-or-null"
  }
}
```

## Unpublish

```bash
curl -s -X POST "$API_BASE_URL/v1/app-builder/template-catalog/$SLUG/unpublish" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -H "Content-Type: application/json" | jq .
```

Expected:

```json
{
  "success": true,
  "data": {
    "slug": "erp-for-manufacturing",
    "unpublished": true
  }
}
```

After unpublish:

```bash
curl -i "$DIRECT_API_URL/public/v1/app-builder/catalog-pages/$SLUG"
```

Expected HTTP status: `410 Gone`.

## Install

Installs require an authenticated user with Create App permission in the current org.

```bash
curl -s -X POST "$API_BASE_URL/v1/app-builder/template-catalog/$SLUG/install" \
  -H "Authorization: Bearer $TOKEN" \
  -H "x-api-source: APP" \
  -H "Content-Type: application/json" \
  -d '{"name":"Installed Manufacturing ERP","strategy":"full"}' | jq .
```

Response:

```json
{
  "success": true,
  "data": {
    "newAppId": "new-user-app-id",
    "copyJobId": "copy-job-id-or-null",
    "tableIdRemap": {},
    "remap": {
      "tables": {},
      "columns": {},
      "views": {},
      "forms": {},
      "workflows": {}
    },
    "strategy": "full",
    "template": { "slug": "erp-for-manufacturing" }
  }
}
```

## Public SEO Page

Direct backend render:

```bash
curl -i "$DIRECT_API_URL/public/v1/app-builder/catalog-pages/$SLUG"
```

Dynamic sitemap:

```bash
curl -s "$DIRECT_API_URL/public/v1/app-builder/catalog-pages/sitemap.xml"
```

Through local web-lab:

```bash
curl -i "$PUBLIC_PAGE_BASE_URL/$SLUG/"
curl -s "$PUBLIC_PAGE_BASE_URL/sitemap-catalog.xml"
```

Through production routing:

```bash
curl -i "https://apps.erp.ai/$SLUG"
curl -s "https://apps.erp.ai/sitemap-catalog.xml"
```

Page and sitemap responses use short cache headers: `Cache-Control: public, max-age=60, s-maxage=60`.

## Common Failures

- `403 Only the configured catalog source org...`: switch to the source org configured by `TEMPLATE_SOURCE_ORG_ID`.
- `403 update access`: user lacks update permission on the source app.
- `409 Source app is still being prepared`: wait for the source app copy/preparation status to finish.
- `409 slug exists`: another source app owns the slug.
- `400 reserved slug`: choose a slug that does not shadow a static website/system route.
- `400 pageHtml is required`: HTML mode requires non-empty `pageHtml`.
- `409 Catalog app is still being prepared`: install attempted before the hidden catalog copy finished.
