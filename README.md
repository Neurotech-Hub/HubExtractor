# Neurotech Hub Content Extraction Pipeline

Repo: [neurotech-hub/HubExtractor](https://github.com/neurotech-hub/HubExtractor)  
**GitHub Pages:** [https://neurotech-hub.github.io/HubExtractor/](https://neurotech-hub.github.io/HubExtractor/)

Extracts Neurotech Hub newsletters, website pages, and blog posts into a structured archive (`out/`), then exposes that archive as:

1. **A static JSON API** for agents (GitHub Pages)
2. **A minimal browse UI** for humans
3. **A local FastAPI server** with the same routes

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Extract content

```bash
python main.py
```

`main.py` always finishes by running `build_site.py`, so a content refresh also rebuilds the public API/UI.

Outputs land in `out/`:

| Path | Contents |
|------|----------|
| `out/newsletter/` | Monthly newsletters (html / json / txt) |
| `out/blog/` | Blog posts |
| `out/website/` | Static site pages |
| `out/content_index.json` | Master index with full text |

## Build the public API + Pages UI

Usually unnecessary after `python main.py`. To rebuild alone:

```bash
python build_site.py
```

This writes `docs/` (gitignored; also built in CI):

| Path | Purpose |
|------|---------|
| `docs/index.html` | Human browse UI |
| `docs/api.json` | Pointer file for agents |
| `docs/api/v1/index.json` | API catalog |
| `docs/api/v1/{category}/index.json` | Category listing |
| `docs/api/v1/{category}/{id}.json` | Full item (includes `content`) |
| `docs/api/v1/search-index.json` | Flat title/snippet index |
| `docs/api/v1/openapi.json` | OpenAPI stub |

### Agent usage (static / Pages)

Live base: [https://neurotech-hub.github.io/HubExtractor/](https://neurotech-hub.github.io/HubExtractor/)

```text
GET https://neurotech-hub.github.io/HubExtractor/api.json
GET https://neurotech-hub.github.io/HubExtractor/api/v1/index.json
GET https://neurotech-hub.github.io/HubExtractor/api/v1/newsletter/index.json
GET https://neurotech-hub.github.io/HubExtractor/api/v1/newsletter/{id}.json
GET https://neurotech-hub.github.io/HubExtractor/api/v1/search-index.json
```

Categories: `newsletter`, `blog`, `website`.

### Local API for agents

```bash
python serve_api.py
# → http://127.0.0.1:8000
# UI:  http://127.0.0.1:8000/
# API: http://127.0.0.1:8000/api/v1/
# Docs: http://127.0.0.1:8000/docs  (Swagger)
```

`GET /api/v1/search?q=hublink` filters the search index server-side.

## GitHub Pages

Public site: [https://neurotech-hub.github.io/HubExtractor/](https://neurotech-hub.github.io/HubExtractor/)

A workflow at `.github/workflows/pages.yml` builds `docs/` and deploys on every push to `main`. If the site is not live yet, set **Settings → Pages → Source: GitHub Actions** in [the repo](https://github.com/neurotech-hub/HubExtractor).

## Individual extractors

- `extract_newsletters.py` — Mailchimp archive
- `extract_pages.py` — static website pages
- `extract_posts.py` — blog RSS
- `create_content_index.py` — master `out/content_index.json`
