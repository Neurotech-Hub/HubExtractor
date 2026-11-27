#!/usr/bin/env python3
import argparse, time, csv, json, re, hashlib, sys
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) MailchimpFetcher/1.1"

def sess():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"})
    r = Retry(total=5, backoff_factor=0.6, status_forcelist=[429,500,502,503,504], allowed_methods={"GET","HEAD"})
    s.mount("http://", HTTPAdapter(max_retries=r))
    s.mount("https://", HTTPAdapter(max_retries=r))
    return s

def fetch(s, url, timeout=20):
    r = s.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.url, r.text

def sanitize(name: str) -> str:
    name = re.sub(r"\s+", "_", name.strip())
    name = re.sub(r"[^\w\-\.]+", "", name)
    return name[:128] or None

def slug_for(url: str, title: str | None) -> str:
    if title:
        base = sanitize(title)
        if base: return base.lower()
    return "eep_" + hashlib.sha256(url.encode()).hexdigest()[:16]

# Mailchimp public-archive chrome (share bar, translate menu, CAN-SPAM bar)
ARCHIVE_CHROME_SELECTORS = (
    "#awesomewrap",
    "#awesomeshare",
    "#awesomebar",
    "#canspamBar",
    "#canspamBarWrapper",
)

# Lines that are archive UI / browser chrome, not newsletter body
_CHROME_LINES = {
    "campaign url",
    "copy",
    "twitter",
    "tweets",
    "subscribe",
    "past issues",
    "rss",
    "translate",
    "view this email in your browser",
    "why did i get this?",
    "unsubscribe from this list",
    "update subscription preferences",
    "<<email address>>",
}

_FOOTER_STARTS = (
    "this email was sent to",
    "why did i get this?",
    "were you forwarded this email?",
    "copyright (c)",
    "copyright ©",
)

def _is_chrome_line(line: str) -> bool:
    low = line.lower().strip()
    if low in _CHROME_LINES:
        return True
    if low.isdigit():  # share counts like "0"
        return True
    if re.fullmatch(r"\d+\s+tweets?", low):
        return True
    if low.startswith("view this email"):
        return True
    return False

def clean_newsletter_lines(lines: list[str]) -> list[str]:
    """Drop archive chrome and CAN-SPAM / signup footer from extracted lines."""
    # Fallback if #awesomewrap text leaked: Campaign URL … languages … View this email…
    if lines and lines[0].lower() == "campaign url":
        vies = next(
            (i for i, ln in enumerate(lines) if ln.lower().startswith("view this email")),
            None,
        )
        if vies is not None:
            lines = lines[vies + 1 :]
        else:
            # No browser link: skip share-bar lines, then ~70 translate languages after Translate
            i = 0
            while i < len(lines) and _is_chrome_line(lines[i]):
                i += 1
            if i > 0 and i < len(lines) and lines[i - 1].lower() == "translate":
                i = min(len(lines), i + 70)
            lines = lines[i:]

    out: list[str] = []
    for ln in lines:
        if _is_chrome_line(ln):
            continue
        low = ln.lower()
        if any(low.startswith(p) for p in _FOOTER_STARTS):
            break
        out.append(ln)
    return out

# Invisible Mailchimp preheader padding (ZWSP / ZWNJ / CGJ / soft hyphen / figure space, etc.)
_INVISIBLE_RE = re.compile(r"[\u00ad\u034f\u2007\u200b\u200c\u200d\u2060\ufeff]+")

def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    for sel in ARCHIVE_CHROME_SELECTORS:
        for el in soup.select(sel):
            el.decompose()
    # Keep .mcnPreviewText (subject/preheader copy); drop spacer-only hidden nodes
    for el in list(soup.select("*[style*='display:none'], *[style*='display: none']")):
        classes = {c.lower() for c in (el.get("class") or [])}
        if "mcnpreviewtext" in classes or "mc-preview-text" in classes:
            continue
        raw = _INVISIBLE_RE.sub("", el.get_text(" ", strip=True)).strip()
        if not raw or not re.search(r"[A-Za-z0-9]", raw):
            el.decompose()
    content = (
        soup.select_one("#templateBody")
        or soup.select_one("table.nth-body")
        or soup.select_one(".mcnTextContent")
        or soup.body
        or soup
    )
    text = content.get_text("\n", strip=True)
    text = _INVISIBLE_RE.sub("", text)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and re.search(r"[A-Za-z0-9]", ln)]
    lines = clean_newsletter_lines(lines)
    return "\n".join(lines)

def discover_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string: return soup.title.string.strip()
    h1 = soup.find(["h1","h2"])
    return h1.get_text(strip=True) if h1 else None

def is_campaign_link(href: str) -> bool:
    if not href: return False
    netloc = urlparse(href).netloc.lower()
    return any(d in netloc for d in ["eepurl.com","campaign-archive.com","mailchi.mp"])

def parse_archive_date(raw: str) -> str | None:
    """Parse Mailchimp archive dates like '11/13/2026' to ISO-8601 UTC midnight."""
    raw = (raw or "").strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", raw)
    if not m:
        return None
    month, day, year = map(int, m.groups())
    try:
        return f"{year:04d}-{month:02d}-{day:02d}T00:00:00Z"
    except ValueError:
        return None

def extract_archive_campaigns(archive_html: str, base_url: str) -> list[dict]:
    """Return [{url, title, pubDate}] from #archive-list (date text precedes each link)."""
    soup = BeautifulSoup(archive_html, "html.parser")
    campaigns = []
    archive_list = soup.find(id="archive-list")
    if not archive_list:
        return campaigns

    for li in archive_list.select("li.campaign"):
        a = li.find("a", href=True)
        if not a:
            continue
        url = urljoin(base_url, a["href"])
        if not is_campaign_link(url):
            continue
        # Text is typically: "11/13/2026 - Title"
        li_text = li.get_text(" ", strip=True)
        date_m = re.match(r"^(\d{1,2}/\d{1,2}/\d{4})\s*-", li_text)
        pub_date = parse_archive_date(date_m.group(1)) if date_m else None
        title = (a.get("title") or a.get_text(strip=True) or "").strip()
        campaigns.append({"url": url, "title": title, "pubDate": pub_date or ""})

    # de-dupe by url, preserve order
    seen, out = set(), []
    for c in campaigns:
        if c["url"] not in seen:
            out.append(c)
            seen.add(c["url"])
    return out

def save_page(outdir: Path, slug: str, html: str, meta: dict):
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"{slug}.html").write_text(html, encoding="utf-8")
    (outdir / f"{slug}.txt").write_text(extract_text(html), encoding="utf-8")
    (outdir / f"{slug}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

def run(archive_url: str, outdir: Path, delay: float):
    s = sess()
    final_archive_url, archive_html = fetch(s, archive_url)
    campaigns = extract_archive_campaigns(archive_html, final_archive_url)
    
    # Remove the newsletters directory before each new run
    if outdir.exists():
        import shutil
        shutil.rmtree(outdir)
        print(f"Removed existing directory: {outdir}")
    
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "urls.txt").write_text("\n".join(c["url"] for c in campaigns) + "\n", encoding="utf-8")
    rows = []
    for i, camp in enumerate(campaigns, 1):
        u = camp["url"]
        try:
            final_u, html = fetch(s, u)
            title = discover_title(html) or camp.get("title")
            slug = slug_for(final_u, title)
            meta = {
                "source_url": u,
                "final_url": final_u,
                "title": title,
                "slug": slug,
                "pubDate": camp.get("pubDate") or "",
            }
            save_page(outdir, slug, html, meta)
            rows.append({
                "source_url": u,
                "final_url": final_u,
                "title": title or "",
                "slug": slug,
                "pubDate": meta["pubDate"],
                "status": "OK",
            })
            print(f"[{i}/{len(campaigns)}] OK  {final_u} -> {slug}.html ({meta['pubDate'] or 'no date'})")
        except Exception as e:
            rows.append({
                "source_url": u,
                "final_url": "",
                "title": camp.get("title") or "",
                "slug": "",
                "pubDate": camp.get("pubDate") or "",
                "status": f"ERR: {e}",
            })
            print(f"[{i}/{len(campaigns)}] ERR {u}: {e}", file=sys.stderr)
        time.sleep(delay)
    with open(outdir / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source_url","final_url","title","slug","pubDate","status"])
        w.writeheader(); w.writerows(rows)
    (outdir / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Archive URLs: {len(campaigns)} | Saved to {outdir}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Extract Mailchimp campaign URLs from an archive and download each HTML.")
    ap.add_argument("--archive", default="https://us5.campaign-archive.com/home/?u=6391f76836f7cfd6d42fd5c61&id=084d57d977", help="Campaign archive URL (e.g., https://us5.campaign-archive.com/home/?u=...&id=...)")
    ap.add_argument("-o","--outdir", default="out/newsletter", help="Output directory")
    ap.add_argument("--delay", type=float, default=0.6, help="Delay between requests (s)")
    args = ap.parse_args()
    run(args.archive, Path(args.outdir), args.delay)