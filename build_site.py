#!/usr/bin/env python3
"""Build a static agent API + GitHub Pages frontend into docs/ from out/."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
DOCS = ROOT / "docs"
API = DOCS / "api" / "v1"
SITE_SRC = ROOT / "site_src"

CATEGORIES = ("newsletter", "blog", "website")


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
            items.append(
                {
                    "id": item_id,
                    "category": category,
                    "title": meta.get("title") or item_id.replace("_", " "),
                    "source_url": meta.get("source_url") or meta.get("link") or "",
                    "final_url": meta.get("final_url") or meta.get("link") or "",
                    "pub_date": meta.get("pubDate") or meta.get("date") or "",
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
        items.append(
            {
                "id": item_id,
                "category": category,
                "title": entry.get("title") or item_id,
                "source_url": entry.get("source_url") or "",
                "final_url": entry.get("final_url") or "",
                "pub_date": "",
                "author": "",
                "content": body,
                "content_chars": len(body),
                "snippet": snippet(body),
                "paths": {},
                "metadata": entry.get("metadata") or {},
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
        "api_url": f"./api/v1/{item['category']}/{item['id']}.json",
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
            "catalog": "./api/v1/index.json",
            "category": "./api/v1/{category}/index.json",
            "item": "./api/v1/{category}/{id}.json",
            "search_index": "./api/v1/search-index.json",
            "openapi": "./api/v1/openapi.json",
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
            "index": f"./api/v1/{category}/index.json",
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
            write_json(API / category / f"{item['id']}.json", item)
            search_rows.append(
                {
                    "id": item["id"],
                    "category": category,
                    "title": item["title"],
                    "pub_date": item["pub_date"],
                    "snippet": item["snippet"],
                    "api_url": f"./api/v1/{category}/{item['id']}.json",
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

    openapi = {
        "openapi": "3.0.3",
        "info": {
            "title": "Neurotech Hub Content API",
            "version": "1.0.0",
            "description": catalog["description"],
        },
        "paths": {
            "/api/v1/index.json": {
                "get": {
                    "summary": "API catalog",
                    "responses": {"200": {"description": "Catalog"}},
                }
            },
            "/api/v1/{category}/index.json": {
                "get": {
                    "summary": "List items in a category",
                    "parameters": [
                        {
                            "name": "category",
                            "in": "path",
                            "required": True,
                            "schema": {
                                "type": "string",
                                "enum": list(CATEGORIES),
                            },
                        }
                    ],
                    "responses": {"200": {"description": "Category index"}},
                }
            },
            "/api/v1/{category}/{id}.json": {
                "get": {
                    "summary": "Fetch one item (full text)",
                    "parameters": [
                        {
                            "name": "category",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                    ],
                    "responses": {"200": {"description": "Full item"}},
                }
            },
            "/api/v1/search-index.json": {
                "get": {
                    "summary": "Flat search index for client-side / agent filtering",
                    "responses": {"200": {"description": "Search index"}},
                }
            },
        },
    }
    write_json(API / "openapi.json", openapi)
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
            "api": "./api/v1/index.json",
            "openapi": "./api/v1/openapi.json",
            "ui": "./index.html",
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
