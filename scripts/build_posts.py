#!/usr/bin/env python3
"""Sync Medium posts into the site.

1. Fetch the Medium RSS feed and refresh posts.json (kept as-is if the fetch fails).
2. Render the newest posts into index.html between the POSTS markers.

Usage:
  python scripts/build_posts.py          # fetch + render
  python scripts/build_posts.py --render # render only, from posts.json
"""
import html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEED = "https://karetech.medium.com/feed"
MAX_SHOWN = 6
SERIES = "Lakehouse Chronicles"
START, END = "<!-- POSTS:START -->", "<!-- POSTS:END -->"


def fetch_posts():
    req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0 (site-sync)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    ns = {"c": "http://purl.org/rss/1.0/modules/content/"}
    posts = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").split("?")[0]
        pub = item.findtext("pubDate")
        if not (title and link and pub):
            continue
        body = item.findtext("c:encoded", namespaces=ns) or item.findtext("description") or ""
        imgs = [u for u in re.findall(r'<img[^>]+src="([^"]+)"', body) if "/_/stat" not in u]
        m = imgs[0] if imgs else None
        posts.append({
            "title": title,
            "url": link,
            "date": parsedate_to_datetime(pub).date().isoformat(),
            "image": m or "",
        })
    return posts


def tag_and_title(p):
    t = p["title"]
    if t.startswith(SERIES + ":"):
        return SERIES, t.split(":", 1)[1].strip()
    if "/towards-data-engineering/" in p["url"]:
        return "Towards Data Engineering", t
    return "Medium", t


def render_cards(posts):
    out = []
    for p in posts[:MAX_SHOWN]:
        tag, title = tag_and_title(p)
        d = datetime.fromisoformat(p["date"])
        label = d.strftime("%b %d, %Y").replace(" 0", " ")
        img = ""
        if p.get("image"):
            img = f'<img src="{html.escape(p["image"], quote=True)}" alt="" loading="lazy" decoding="async" onerror="this.remove()">'
        out.append(
            f'      <a class="post" href="{html.escape(p["url"], quote=True)}">\n'
            f'        <span class="post-img">{img}</span>\n'
            f'        <span class="post-meta"><span class="post-tag">{html.escape(tag)}</span>'
            f'<time datetime="{p["date"]}">{label}</time></span>\n'
            f'        <h3>{html.escape(title)}</h3>\n'
            f'        <span class="more">Read article <span aria-hidden="true">&rarr;</span></span>\n'
            f'      </a>'
        )
    return "\n".join(out)


def main():
    pj = ROOT / "posts.json"
    posts = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else []
    if "--render" not in sys.argv:
        try:
            fresh = fetch_posts()
            if fresh:
                posts = sorted(fresh, key=lambda p: p["date"], reverse=True)
                pj.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception as e:  # keep the last good list
            print(f"::warning::Medium feed fetch failed, keeping posts.json ({e})")
    idx = ROOT / "index.html"
    src = idx.read_text(encoding="utf-8")
    if START not in src or END not in src or src.index(START) > src.index(END):
        sys.exit("POSTS markers missing or out of order in index.html")
    a, b = src.index(START) + len(START), src.index(END)
    new = src[:a] + "\n" + render_cards(posts) + "\n      " + src[b:]
    if new != src:
        idx.write_text(new, encoding="utf-8")
        print("index.html updated")
    else:
        print("no changes")


if __name__ == "__main__":
    main()
