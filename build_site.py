#!/usr/bin/env python3
"""Build a static agent API + GitHub Pages frontend into docs/ from out/."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
DOCS = ROOT / "docs"
API = DOCS / "api" / "v1"
SITE_SRC = ROOT / "site_src"

CATEGORIES = ("newsletter", "blog", "website")

# Absolute base for agent-facing api_url / endpoint fields on GitHub Pages
PAGES_BASE = "https://neurotech-hub.github.io/HubExtractor/"


def abs_url(path: str) -> str:
    """Join a site-relative path onto PAGES_BASE."""
    path = path.lstrip("./")
    return urljoin(PAGES_BASE, path)


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\n\s*\n", "\n\n", text)
    return text.strip()


def load_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def snippet(text: str, n: int = 240) -> str:
    text = (text or "").strip()
    if len(text) <= n:
        return text
    return text[: n - 1].rsplit(" ", 1)[0] + "…"


def normalize_pub_date(value: str | None) -> str:
    """Normalize RSS / archive dates to ISO-8601 UTC (YYYY-MM-DDTHH:MM:SSZ)."""
    value = (value or "").strip()
    if not value:
        return ""

    # Already ISO-8601-ish
    if re.match(r"^\d{4}-\d{2}-\d{2}T", value):
        if value.endswith("Z") or re.search(r"[+-]\d{2}:\d{2}$", value):
            # Normalize to Zulu when possible
            try:
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
                return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                return value
        return value
    if re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        return f"{value}T00:00:00Z"

    # Mailchimp archive: MM/DD/YYYY
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", value)
    if m:
        month, day, year = map(int, m.groups())
        return f"{year:04d}-{month:02d}-{day:02d}T00:00:00Z"

    # RSS RFC 2822
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, IndexError):
        return value


def load_items(category: str) -> list[dict]:
    """Prefer per-file extracts; fall back to content_index.json."""
    cat_dir = OUT / category
    items: list[dict] = []

    if cat_dir.is_dir():
        for txt_file in sorted(cat_dir.glob("*.txt")):
            if txt_file.stem in {"urls", "index"}:
                continue
            meta = load_json(txt_file.with_suffix(".json")) or {}
            if not isinstance(meta, dict):
                meta = {}
            raw = txt_file.read_text(encoding="utf-8", errors="replace")
            body = clean_text(raw)
            item_id = txt_file.stem
            pub_raw = meta.get("pubDate") or meta.get("date") or meta.get("pub_date") or ""
            items.append(
                {
                    "id": item_id,
                    "category": category,
                    "title": meta.get("title") or item_id.replace("_", " "),
                    "source_url": meta.get("source_url") or meta.get("link") or "",
                    "final_url": meta.get("final_url") or meta.get("link") or "",
                    "pub_date": normalize_pub_date(pub_raw),
                    "author": meta.get("author") or "",
                    "content": body,
                    "content_chars": len(body),
                    "snippet": snippet(body),
                    "paths": {
                        "text": f"out/{category}/{item_id}.txt",
                        "html": f"out/{category}/{item_id}.html",
                        "meta": f"out/{category}/{item_id}.json",
                    },
                    "metadata": meta,
                }
            )

    if items:
        return items

    # Fallback: master index
    master = load_json(OUT / "content_index.json") or {}
    cat = (master.get("categories") or {}).get(category) or {}
    for entry in cat.get("content") or []:
        body = clean_text(entry.get("content") or "")
        item_id = entry.get("id") or "unknown"
        meta = entry.get("metadata") or {}
        pub_raw = meta.get("pubDate") or meta.get("date") or ""
        items.append(
            {
                "id": item_id,
                "category": category,
                "title": entry.get("title") or item_id,
                "source_url": entry.get("source_url") or "",
                "final_url": entry.get("final_url") or "",
                "pub_date": normalize_pub_date(pub_raw),
                "author": meta.get("author") or "",
                "content": body,
                "content_chars": len(body),
                "snippet": snippet(body),
                "paths": {},
                "metadata": meta,
            }
        )
    return items


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def summary_card(item: dict) -> dict:
    """List/index representation without full body."""
    return {
        "id": item["id"],
        "category": item["category"],
        "title": item["title"],
        "source_url": item["source_url"],
        "final_url": item["final_url"],
        "pub_date": item["pub_date"],
        "author": item["author"],
        "content_chars": item["content_chars"],
        "snippet": item["snippet"],
        "api_url": abs_url(f"api/v1/{item['category']}/{item['id']}.json"),
    }


def openapi_document(description: str) -> dict:
    item_summary = {
        "type": "object",
        "required": ["id", "category", "title", "api_url"],
        "properties": {
            "id": {"type": "string", "description": "Stable slug id"},
            "category": {"type": "string", "enum": list(CATEGORIES)},
            "title": {"type": "string"},
            "source_url": {"type": "string", "format": "uri"},
            "final_url": {"type": "string", "format": "uri"},
            "pub_date": {
                "type": "string",
                "description": "ISO-8601 UTC timestamp when known; empty string otherwise",
                "examples": ["2026-11-13T00:00:00Z", ""],
            },
            "author": {"type": "string"},
            "content_chars": {"type": "integer"},
            "snippet": {"type": "string"},
            "api_url": {
                "type": "string",
                "format": "uri",
                "description": "Absolute URL of the full item JSON",
            },
        },
    }
    item = {
        "allOf": [
            {"$ref": "#/components/schemas/ItemSummary"},
            {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Full extracted plain text"},
                    "paths": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "html": {"type": "string"},
                            "meta": {"type": "string"},
                        },
                    },
                    "metadata": {"type": "object", "additionalProperties": True},
                },
            },
        ]
    }
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Neurotech Hub Content API",
            "version": "1.0.0",
            "description": description,
        },
        "servers": [{"url": PAGES_BASE.rstrip("/")}],
        "paths": {
            "/api/v1/index.json": {
                "get": {
                    "summary": "API catalog",
                    "operationId": "getCatalog",
                    "responses": {
                        "200": {
                            "description": "Catalog",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Catalog"}
                                }
                            },
                        }
                    },
                }
            },
            "/api/v1/{category}/index.json": {
                "get": {
                    "summary": "List items in a category",
                    "operationId": "listCategory",
                    "parameters": [
                        {
                            "name": "category",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string", "enum": list(CATEGORIES)},
                        }
                    ],
                    "responses": {
                        "200": {
                            "description": "Category index",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/CategoryIndex"}
                                }
                            },
                        }
                    },
                }
            },
            "/api/v1/{category}/{id}.json": {
                "get": {
                    "summary": "Fetch one item (full text)",
                    "operationId": "getItem",
                    "parameters": [
                        {
                            "name": "category",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string", "enum": list(CATEGORIES)},
                        },
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "Full item",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Item"}
                                }
                            },
                        }
                    },
                }
            },
            "/api/v1/search-index.json": {
                "get": {
                    "summary": "Flat search index for client-side / agent filtering",
                    "operationId": "getSearchIndex",
                    "responses": {
                        "200": {
                            "description": "Search index",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/SearchIndex"}
                                }
                            },
                        }
                    },
                }
            },
        },
        "components": {
            "schemas": {
                "ItemSummary": item_summary,
                "Item": item,
                "CategoryIndex": {
                    "type": "object",
                    "required": ["category", "count", "items"],
                    "properties": {
                        "category": {"type": "string", "enum": list(CATEGORIES)},
                        "count": {"type": "integer"},
                        "generated_at": {"type": "string", "format": "date-time"},
                        "items": {
                            "type": "array",
                            "items": {"$ref": "#/components/schemas/ItemSummary"},
                        },
                    },
                },
                "Catalog": {
                    "type": "object",
                    "required": ["name", "version", "generated_at", "categories", "total_items"],
                    "properties": {
                        "name": {"type": "string"},
                        "version": {"type": "string"},
                        "generated_at": {"type": "string", "format": "date-time"},
                        "description": {"type": "string"},
                        "endpoints": {
                            "type": "object",
                            "additionalProperties": {"type": "string", "format": "uri"},
                        },
                        "categories": {
                            "type": "object",
                            "additionalProperties": {
                                "type": "object",
                                "properties": {
                                    "count": {"type": "integer"},
                                    "index": {"type": "string", "format": "uri"},
                                },
                            },
                        },
                        "total_items": {"type": "integer"},
                    },
                },
                "SearchIndex": {
                    "type": "object",
                    "required": ["generated_at", "count", "items"],
                    "properties": {
                        "generated_at": {"type": "string", "format": "date-time"},
                        "count": {"type": "integer"},
                        "items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "category": {"type": "string"},
                                    "title": {"type": "string"},
                                    "pub_date": {"type": "string"},
                                    "snippet": {"type": "string"},
                                    "api_url": {"type": "string", "format": "uri"},
                                },
                            },
                        },
                    },
                },
            }
        },
    }


def build_api(all_items: dict[str, list[dict]]) -> dict:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    catalog = {
        "name": "Neurotech Hub Content API",
        "version": "1.0",
        "generated_at": generated_at,
        "description": (
            "Static JSON API over extracted Neurotech Hub newsletters, "
            "blog posts, and website pages. Designed for agents and browsers."
        ),
        "endpoints": {
            "catalog": abs_url("api/v1/index.json"),
            "category": abs_url("api/v1/{category}/index.json"),
            "item": abs_url("api/v1/{category}/{id}.json"),
            "search_index": abs_url("api/v1/search-index.json"),
            "openapi": abs_url("api/v1/openapi.json"),
        },
        "categories": {},
        "total_items": 0,
    }

    search_rows = []
    for category in CATEGORIES:
        items = all_items.get(category, [])
        cards = [summary_card(i) for i in items]
        catalog["categories"][category] = {
            "count": len(items),
            "index": abs_url(f"api/v1/{category}/index.json"),
        }
        catalog["total_items"] += len(items)

        write_json(
            API / category / "index.json",
            {
                "category": category,
                "count": len(items),
                "generated_at": generated_at,
                "items": cards,
            },
        )

        for item in items:
            # Full item also carries absolute api_url for convenience
            full = {**item, "api_url": abs_url(f"api/v1/{category}/{item['id']}.json")}
            write_json(API / category / f"{item['id']}.json", full)
            search_rows.append(
                {
                    "id": item["id"],
                    "category": category,
                    "title": item["title"],
                    "pub_date": item["pub_date"],
                    "snippet": item["snippet"],
                    "api_url": abs_url(f"api/v1/{category}/{item['id']}.json"),
                }
            )

    write_json(API / "index.json", catalog)
    write_json(
        API / "search-index.json",
        {
            "generated_at": generated_at,
            "count": len(search_rows),
            "items": search_rows,
        },
    )
    write_json(API / "openapi.json", openapi_document(catalog["description"]))
    return catalog


def copy_frontend() -> None:
    if not SITE_SRC.exists():
        raise SystemExit(f"Missing frontend source: {SITE_SRC}")
    for path in SITE_SRC.rglob("*"):
        if path.is_file():
            rel = path.relative_to(SITE_SRC)
            dest = DOCS / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)


def main() -> None:
    if not OUT.exists():
        raise SystemExit("No out/ directory. Run the extraction pipeline first.")

    # Ensure scraped secrets are not published via Pages/API
    from sanitize_secrets import scrub_tree

    scrubbed = scrub_tree(OUT)
    if scrubbed:
        print(f"scrubbed {len(scrubbed)} secret-bearing file(s) under out/")

    if DOCS.exists():
        shutil.rmtree(DOCS)
    DOCS.mkdir(parents=True)

    all_items = {cat: load_items(cat) for cat in CATEGORIES}
    catalog = build_api(all_items)
    copy_frontend()

    # Helpful root pointer for agents landing on the Pages site
    write_json(
        DOCS / "api.json",
        {
            "api": abs_url("api/v1/index.json"),
            "openapi": abs_url("api/v1/openapi.json"),
            "ui": abs_url("index.html"),
            "total_items": catalog["total_items"],
            "generated_at": catalog["generated_at"],
        },
    )

    print(f"Built {DOCS}")
    print(f"  items: {catalog['total_items']}")
    for cat, meta in catalog["categories"].items():
        print(f"  {cat}: {meta['count']}")


if __name__ == "__main__":
    main()
