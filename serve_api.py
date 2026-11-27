#!/usr/bin/env python3
"""Local FastAPI server mirroring the static docs/api/v1 routes for agents.

Usage:
  pip install -r requirements.txt
  python serve_api.py           # builds docs/ if needed, then http://127.0.0.1:8000
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
API_DIR = DOCS / "api" / "v1"
CATEGORIES = ("newsletter", "blog", "website")


def ensure_docs() -> None:
    if not (API_DIR / "index.json").exists():
        from build_site import main as build

        build()


def read_json(path: Path) -> Any:
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Not found: {path.name}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def create_app() -> FastAPI:
    ensure_docs()

    app = FastAPI(
        title="Neurotech Hub Content API",
        version="1.0.0",
        description=(
            "Local agent API over extracted Neurotech Hub content. "
            "Same shapes as the static GitHub Pages JSON under docs/api/v1/."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.get("/api/v1")
    @app.get("/api/v1/")
    @app.get("/api/v1/index.json")
    def catalog():
        return read_json(API_DIR / "index.json")

    @app.get("/api/v1/search-index.json")
    @app.get("/api/v1/search")
    def search_index(
        q: str | None = Query(default=None, description="Optional substring filter"),
    ):
        data = read_json(API_DIR / "search-index.json")
        if q:
            needle = q.lower()
            data = {
                **data,
                "items": [
                    item
                    for item in data.get("items", [])
                    if needle
                    in f"{item.get('title', '')} {item.get('snippet', '')} {item.get('category', '')}".lower()
                ],
            }
            data["count"] = len(data["items"])
            data["query"] = q
        return data

    @app.get("/api/v1/openapi.json")
    def openapi_static():
        return read_json(API_DIR / "openapi.json")

    @app.get("/api/v1/{category}")
    @app.get("/api/v1/{category}/")
    @app.get("/api/v1/{category}/index.json")
    def category_index(category: str):
        if category not in CATEGORIES:
            raise HTTPException(status_code=404, detail=f"Unknown category: {category}")
        return read_json(API_DIR / category / "index.json")

    @app.get("/api/v1/{category}/{item_id}")
    @app.get("/api/v1/{category}/{item_id}.json")
    def item_detail(category: str, item_id: str):
        if category not in CATEGORIES:
            raise HTTPException(status_code=404, detail=f"Unknown category: {category}")
        item_id = item_id.removesuffix(".json")
        return read_json(API_DIR / category / f"{item_id}.json")

    @app.get("/api.json")
    def api_pointer():
        return read_json(DOCS / "api.json")

    @app.get("/")
    def root():
        index = DOCS / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse({"api": "/api/v1/", "hint": "Run python build_site.py"})

    # Frontend assets for the same UI as GitHub Pages
    if (DOCS / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(DOCS / "assets")), name="assets")

    return app


app = create_app()


def main() -> None:
    import uvicorn

    ensure_docs()
    uvicorn.run("serve_api:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
