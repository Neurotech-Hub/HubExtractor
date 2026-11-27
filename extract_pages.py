#!/usr/bin/env python3
import argparse, hashlib, sys, time, csv, json, re
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) Python/requests WebsiteCrawler/1.0"

def session_with_retries():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"})
    retry = Retry(total=5, backoff_factor=0.6, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET", "HEAD"])
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s

def sanitize_filename(name: str) -> str:
    name = re.sub(r"\s+", "_", name.strip())
    name = re.sub(r"[^\w\-\.]+", "", name)
    return name[:128] if name else None

def make_slug(url: str, title: str | None) -> str:
    if title:
        base = sanitize_filename(title)
        if base: return base.lower()
    h = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"page_{h}"

def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]): tag.decompose()
    # Focus on main content areas
    content = soup.select_one("main") or soup.select_one("#content") or soup.select_one(".content") or soup.body or soup
    text = content.get_text("\n", strip=True)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join([ln for ln in lines if ln])

def fetch_html(s: requests.Session, url: str, timeout: float = 20.0):
    r = s.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    final_url = r.url
    html = r.text
    return final_url, r.status_code, html

def scrub_secrets(text: str) -> str:
    """Remove scraped third-party API keys (e.g. Mapbox in Jetpack maps)."""
    from sanitize_secrets import scrub_text

    return scrub_text(text)

def save_outputs(outdir: Path, slug: str, html: str, meta: dict):
    outdir.mkdir(parents=True, exist_ok=True)
    html_path = outdir / f"{slug}.html"
    txt_path = outdir / f"{slug}.txt"
    meta_path = outdir / f"{slug}.json"
    html = scrub_secrets(html)
    html_path.write_text(html, encoding="utf-8")
    text = scrub_secrets(extract_text(html))
    txt_path.write_text(text, encoding="utf-8")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return html_path, txt_path, meta_path

def discover_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    t = soup.title.string.strip() if soup.title and soup.title.string else None
    if t: return t
    h1 = soup.find(["h1","h2"])
    return h1.get_text(strip=True) if h1 else None

def load_urls_from_json(json_file: str) -> list[dict]:
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("pages", [])

def main():
    p = argparse.ArgumentParser(description="Crawl website pages from JSON file and download HTML + extracted text.")
    p.add_argument("-j", "--json", default="website_urls.json", help="JSON file with URLs to crawl")
    p.add_argument("-o", "--outdir", default="out/website", help="Output directory")
    p.add_argument("--csv", default="index.csv", help="CSV index filename (inside outdir)")
    p.add_argument("--delay", type=float, default=1.0, help="Delay between requests (s)")
    args = p.parse_args()

    try:
        pages = load_urls_from_json(args.json)
    except Exception as e:
        print(f"Error loading JSON file: {e}", file=sys.stderr)
        sys.exit(1)

    if not pages:
        print("No pages found in JSON file.", file=sys.stderr)
        sys.exit(1)

    outdir = Path(args.outdir)
    
    # Remove the website directory before each new run
    if outdir.exists():
        import shutil
        shutil.rmtree(outdir)
        print(f"Removed existing directory: {outdir}")
    
    s = session_with_retries()
    rows = []
    
    for i, page in enumerate(pages, 1):
        url = page["url"]
        title = page.get("title", "")
        description = page.get("description", "")
        
        try:
            final_url, status, html = fetch_html(s, url)
            discovered_title = discover_title(html)
            slug = make_slug(final_url, discovered_title or title)
            meta = {
                "source_url": url,
                "final_url": final_url,
                "status": status,
                "title": discovered_title or title,
                "description": description,
                "slug": slug,
            }
            html_p, txt_p, meta_p = save_outputs(outdir, slug, html, meta)
            rows.append({
                "source_url": url,
                "final_url": final_url,
                "status": status,
                "title": discovered_title or title or "",
                "description": description,
                "slug": slug,
                "html_path": str(html_p),
                "text_path": str(txt_p),
                "meta_path": str(meta_p),
            })
            print(f"[{i}/{len(pages)}] OK  {final_url} -> {html_p.name}")
        except Exception as e:
            rows.append({
                "source_url": url,
                "final_url": "",
                "status": "ERROR",
                "title": title,
                "description": description,
                "slug": "",
                "html_path": "",
                "text_path": "",
                "meta_path": "",
                "error": str(e),
            })
            print(f"[{i}/{len(pages)}] ERR {url}: {e}", file=sys.stderr)
        time.sleep(args.delay)

    csv_path = outdir / args.csv
    fieldnames = ["source_url","final_url","status","title","description","slug","html_path","text_path","meta_path","error"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            if "error" not in r: r["error"] = ""
            w.writerow(r)
    (outdir / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {csv_path} and index.json")

if __name__ == "__main__":
    main() 