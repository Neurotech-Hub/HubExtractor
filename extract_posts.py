#!/usr/bin/env python3
import argparse, hashlib, sys, time, csv, json, re
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

UA = "Mozilla/5.0 (X11; Linux x86_64) Python/requests RSSExtractor/1.0"

def session_with_retries():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/rss+xml,application/xml,text/xml,*/*;q=0.8"})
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
    return f"post_{h}"

def clean_text(text: str) -> str:
    """Clean HTML content from RSS feed"""
    soup = BeautifulSoup(text, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]): tag.decompose()
    text = soup.get_text("\n", strip=True)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join([ln for ln in lines if ln])

def fetch_rss_feed(s: requests.Session, url: str, timeout: float = 20.0):
    r = s.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.url, r.status_code, r.text

def parse_rss_feed(xml_content: str) -> list[dict]:
    """Parse RSS feed and extract all items"""
    try:
        root = ET.fromstring(xml_content)
        items = []
        
        # Handle different RSS namespaces - use the correct namespace mapping
        namespaces = {
            'content': 'http://purl.org/rss/1.0/modules/content/',
            'dc': 'http://purl.org/dc/elements/1.1/',
            'atom': 'http://www.w3.org/2005/Atom'
        }
        
        for item in root.findall('.//item'):
            post = {}
            
            # Extract basic fields
            title_elem = item.find('title')
            if title_elem is not None:
                post['title'] = title_elem.text.strip()
            
            link_elem = item.find('link')
            if link_elem is not None:
                post['link'] = link_elem.text.strip()
            
            pub_date_elem = item.find('pubDate')
            if pub_date_elem is not None:
                post['pubDate'] = pub_date_elem.text.strip()
            
            # Extract content (prefer content:encoded, fallback to description)
            content_elem = item.find('.//content:encoded', namespaces)
            if content_elem is not None and content_elem.text:
                post['content'] = content_elem.text.strip()
            else:
                desc_elem = item.find('description')
                if desc_elem is not None and desc_elem.text:
                    post['content'] = desc_elem.text.strip()
            
            # Extract additional metadata
            guid_elem = item.find('guid')
            if guid_elem is not None:
                post['guid'] = guid_elem.text.strip()
            
            author_elem = item.find('.//dc:creator', namespaces)
            if author_elem is not None:
                post['author'] = author_elem.text.strip()
            
            category_elem = item.find('category')
            if category_elem is not None:
                post['category'] = category_elem.text.strip()
            
            if post.get('title') and post.get('link'):
                items.append(post)
        
        return items
    except ET.ParseError as e:
        print(f"Error parsing RSS feed: {e}", file=sys.stderr)
        return []

def save_post(outdir: Path, slug: str, post: dict):
    """Save a blog post to files"""
    outdir.mkdir(parents=True, exist_ok=True)
    
    # Save HTML content
    html_path = outdir / f"{slug}.html"
    if post.get('content'):
        html_path.write_text(post['content'], encoding="utf-8")
    
    # Save cleaned text
    txt_path = outdir / f"{slug}.txt"
    if post.get('content'):
        cleaned_text = clean_text(post['content'])
        txt_path.write_text(cleaned_text, encoding="utf-8")
    
    # Save metadata
    meta_path = outdir / f"{slug}.json"
    meta = {
        "title": post.get('title', ''),
        "link": post.get('link', ''),
        "pubDate": post.get('pubDate', ''),
        "guid": post.get('guid', ''),
        "author": post.get('author', ''),
        "category": post.get('category', ''),
        "slug": slug,
        "content_type": "blog_post"
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    
    return html_path, txt_path, meta_path

def extract_all_posts(base_url: str, outdir: Path, delay: float):
    """Extract all posts from all RSS feed pages"""
    s = session_with_retries()
    all_posts = []
    seen_guids = set()
    page = 1
    
    while True:
        # Construct feed URL
        if page == 1:
            feed_url = base_url
        else:
            feed_url = f"{base_url}?paged={page}"
        
        print(f"Fetching RSS feed page {page}: {feed_url}")
        
        try:
            final_url, status, xml_content = fetch_rss_feed(s, feed_url)
            posts = parse_rss_feed(xml_content)
            
            if not posts:
                print(f"No posts found on page {page}, stopping.")
                break
            
            # Check for duplicates and add new posts
            new_posts = 0
            for post in posts:
                guid = post.get('guid', post.get('link', ''))
                if guid not in seen_guids:
                    seen_guids.add(guid)
                    all_posts.append(post)
                    new_posts += 1
            
            print(f"Found {len(posts)} posts on page {page}, {new_posts} new")
            
            if new_posts == 0:
                print("No new posts found, stopping.")
                break
            
            page += 1
            time.sleep(delay)
            
        except Exception as e:
            print(f"Error fetching page {page}: {e}", file=sys.stderr)
            break
    
    return all_posts

def main():
    p = argparse.ArgumentParser(description="Extract all blog posts from RSS feed pages.")
    p.add_argument("--feed", default="https://neurotechhub.wustl.edu/feed/", help="Base RSS feed URL")
    p.add_argument("-o", "--outdir", default="out/blog", help="Output directory")
    p.add_argument("--csv", default="index.csv", help="CSV index filename (inside outdir)")
    p.add_argument("--delay", type=float, default=1.0, help="Delay between requests (s)")
    args = p.parse_args()

    outdir = Path(args.outdir)
    
    # Remove the blog directory before each new run
    if outdir.exists():
        import shutil
        shutil.rmtree(outdir)
        print(f"Removed existing directory: {outdir}")
    
    print(f"Extracting posts from: {args.feed}")
    posts = extract_all_posts(args.feed, outdir, args.delay)
    
    if not posts:
        print("No posts found.")
        return
    
    print(f"\nProcessing {len(posts)} posts...")
    rows = []
    
    for i, post in enumerate(posts, 1):
        try:
            slug = make_slug(post['link'], post.get('title'))
            html_p, txt_p, meta_p = save_post(outdir, slug, post)
            
            rows.append({
                "title": post.get('title', ''),
                "link": post.get('link', ''),
                "pubDate": post.get('pubDate', ''),
                "author": post.get('author', ''),
                "category": post.get('category', ''),
                "slug": slug,
                "html_path": str(html_p),
                "text_path": str(txt_p),
                "meta_path": str(meta_p),
                "status": "OK"
            })
            
            print(f"[{i}/{len(posts)}] OK  {post.get('title', 'Unknown')} -> {html_p.name}")
            
        except Exception as e:
            rows.append({
                "title": post.get('title', ''),
                "link": post.get('link', ''),
                "pubDate": post.get('pubDate', ''),
                "author": post.get('author', ''),
                "category": post.get('category', ''),
                "slug": "",
                "html_path": "",
                "text_path": "",
                "meta_path": "",
                "status": f"ERROR: {e}"
            })
            print(f"[{i}/{len(posts)}] ERR {post.get('link', 'Unknown')}: {e}", file=sys.stderr)

    # Save index files
    csv_path = outdir / args.csv
    fieldnames = ["title","link","pubDate","author","category","slug","html_path","text_path","meta_path","status"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    
    (outdir / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {csv_path} and index.json")
    print(f"Total posts extracted: {len(posts)}")

if __name__ == "__main__":
    main() 