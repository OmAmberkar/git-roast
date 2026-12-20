"""
Level 1a of the test suite: crawl a website and check its pages.

What it does: visits up to MAX_PAGES pages on the same site, following
internal links breadth-first. It then checks up to MAX_LINKS_CHECKED more
internal links for broken targets. Each HTML page gets basic quality checks:
title, meta description, one h1, html lang, viewport meta, and alt text on
images.

What it does not do: run JavaScript, log in, submit forms, or leave the site.
Links that look like they change state (logout, delete, unsubscribe) are
never followed.

The network work is done by the caller, through a `fetch(path)` function. That
keeps this module free of network code and easy to test. The site scanner in
webscan.py supplies a fetch that applies its SSRF and redirect rules.
"""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

MAX_PAGES = 15
MAX_LINKS_CHECKED = 40
MAX_EXAMPLES = 3
SKIP_WORDS = ("logout", "signout", "sign-out", "delete", "unsubscribe", "remove")
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:")


# ---------- HTML parsing (pure) ----------

class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.description = ""
        self.h1_count = 0
        self.has_lang = False
        self.has_viewport = False
        self.imgs_without_alt = 0
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.has_lang = bool(a.get("lang", "").strip())
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description":
                self.description = a.get("content", "").strip()
            elif name == "viewport":
                self.has_viewport = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img" and "alt" not in a:
            self.imgs_without_alt += 1
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"].strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse_page(html: str) -> dict:
    """Pull out the facts the page checks need. Pure function."""
    parser = _PageParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # HTMLParser is lenient, but never let a bad page break the scan
        pass
    return {
        "has_title": bool(parser.title.strip()),
        "has_description": bool(parser.description),
        "h1_count": parser.h1_count,
        "has_lang": parser.has_lang,
        "has_viewport": parser.has_viewport,
        "imgs_without_alt": parser.imgs_without_alt,
        "links": parser.links,
    }


# ---------- Link handling (pure) ----------

def internal_path(base_url: str, href: str, origin_netloc: str, scheme: str) -> str | None:
    """Turn an href into a same-site path, or None if it points elsewhere or should be skipped."""
    if not href or href.startswith("#") or href.lower().startswith(SKIP_SCHEMES):
        return None
    absolute = urljoin(base_url, href)
    parts = urlsplit(absolute)
    if parts.scheme != scheme or parts.netloc.lower() != origin_netloc.lower():
        return None
    path = parts.path or "/"
    if any(word in path.lower() for word in SKIP_WORDS):
        return None
    return urlunsplit(("", "", path, "", ""))


# ---------- Crawl (takes a fetch function) ----------

def crawl_site(origin: dict, fetch, start_path: str = "/") -> dict:
    """
    origin: {"scheme", "host", "port"} of the site being checked.
    fetch(path) -> {"status", "headers", "body"} or None when the request failed.
    """
    scheme = origin["scheme"]
    netloc = origin["host"] if origin["port"] in (80, 443) else f"{origin['host']}:{origin['port']}"
    base = f"{scheme}://{netloc}"

    statuses: dict[str, int] = {}
    found_on: dict[str, str] = {}   # target path -> first page that links to it
    pages: list[dict] = []
    queue = [start_path]
    queued = {start_path}
    crawled = 0

    while queue and crawled < MAX_PAGES:
        path = queue.pop(0)
        crawled += 1
        resp = fetch(path)
        if resp is None:
            continue
        statuses[path] = resp["status"]
        if resp["status"] != 200:
            continue
        ctype = _header(resp, "content-type")
        if "html" not in ctype:
            continue

        page = parse_page(resp["body"].decode("utf-8", errors="replace"))
        page["path"] = path
        pages.append(page)

        for href in page["links"]:
            target = internal_path(base + path, href, netloc, scheme)
            if target is None:
                continue
            found_on.setdefault(target, path)
            if target not in queued and len(queued) < MAX_PAGES * 4:
                queued.add(target)
                queue.append(target)

    # Check links that were found but not crawled, within the link budget.
    to_check = [t for t in found_on if t not in statuses][:MAX_LINKS_CHECKED]
    for target in to_check:
        resp = fetch(target)
        if resp is not None:
            statuses[target] = resp["status"]

    broken = [
        {"path": t, "status": s, "found_on": found_on.get(t, start_path)}
        for t, s in statuses.items()
        if s >= 400
    ]
    return {
        "pages": pages,
        "pages_checked": crawled,
        "links_checked": len(statuses),
        "broken": broken,
    }


def _header(resp: dict, name: str) -> str:
    for k, v in resp.get("headers", []):
        if k == name:
            return v.lower()
    return ""


# ---------- Findings (pure) ----------

def _examples(paths: list[str]) -> str:
    shown = ", ".join(paths[:MAX_EXAMPLES])
    more = len(paths) - MAX_EXAMPLES
    return shown + (f" and {more} more" if more > 0 else "")


def crawl_findings(result: dict) -> list[dict]:
    """Turn a crawl result into report findings, one per problem type."""
    findings: list[dict] = []
    pages = result["pages"]

    def add(fid, severity, title, paths, suggestion):
        if paths:
            findings.append({
                "id": fid,
                "severity": severity,
                "title": title,
                "evidence": f"{len(paths)} page(s): {_examples(paths)}",
                "suggestion": suggestion,
            })

    add("broken_link", "medium", "Broken internal links",
        [f"{b['path']} ({b['status']}, linked from {b['found_on']})" for b in result["broken"]],
        "Fix or remove internal links that return errors, or add redirects for moved pages.")
    add("page_no_title", "low", "Pages without a title",
        [p["path"] for p in pages if not p["has_title"]],
        "Give every page a unique <title>. Search engines and browser tabs show it.")
    add("page_no_description", "low", "Pages without a meta description",
        [p["path"] for p in pages if not p["has_description"]],
        "Add a <meta name=\"description\"> summary to each page.")
    add("page_no_h1", "low", "Pages without a main heading",
        [p["path"] for p in pages if p["h1_count"] == 0],
        "Give each page one <h1> that says what the page is about.")
    add("page_multiple_h1", "low", "Pages with more than one main heading",
        [p["path"] for p in pages if p["h1_count"] > 1],
        "Use one <h1> per page and smaller headings for the rest.")
    add("html_no_lang", "low", "Pages without a language set",
        [p["path"] for p in pages if not p["has_lang"]],
        "Set lang on the <html> tag, for example <html lang=\"en\">, so screen readers pick the right voice.")
    add("no_viewport", "medium", "Pages without a mobile viewport",
        [p["path"] for p in pages if not p["has_viewport"]],
        "Add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"> so the page scales on phones.")
    add("img_no_alt", "low", "Images without alt text",
        [p["path"] for p in pages if p["imgs_without_alt"] > 0],
        "Add an alt attribute to every <img>. Use alt=\"\" for purely decorative images.")
    return findings
