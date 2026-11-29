"""Checks on the built site, run in CI after `quarto render`.

python -m checks.postrender _site

Reads data/ledger.txt from the repo root. Messages name a built path and the
problem, never page text.
"""

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from sync.files import at_repo_root

OWN_HOST = "ayeffal.github.io"
FORBIDDEN_TOP = ("design", "docs", "data", "authored", "sync", "checks")
ABSOLUTE = re.compile(r"^(?:https?:)?//([^/:?#]+)", re.IGNORECASE)
CSS_REFS = re.compile(r"""@import\s+(?:url\()?\s*['"]?([^'")\s;]+)|url\(\s*['"]?([^'")\s]+)""",
                      re.IGNORECASE)
LAST_UPDATED = re.compile(r"Last updated \d{4}-\d{2}-\d{2}")
SITE_LIBS = "site_libs"


class _Page(HTMLParser):
    """Collects what the checks need from one HTML file."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = []        # names of <meta name=...>
        self.requests = []    # URLs of scripts, stylesheets and fonts
        self.styles = []      # text of inline <style> blocks
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name"):
            self.meta.append(a["name"])
        elif tag == "script" and a.get("src"):
            self.requests.append(a["src"])
        elif tag == "link" and a.get("href"):
            rel = (a.get("rel") or "").lower().split()
            if "stylesheet" in rel or (a.get("as") or "").lower() in ("font", "style", "script"):
                self.requests.append(a["href"])
        elif tag == "style":
            self._in_style = True

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.styles.append(data)


def _parse(html):
    page = _Page()
    page.feed(html)
    return page


def _third_party(url):
    m = ABSOLUTE.match(url.strip())
    return m.group(1).lower() if m and m.group(1).lower() != OWN_HOST else None


def _page_path(rel):
    """`papers/x/index.html` -> `/papers/x/`."""
    return "/" + rel[:-len("index.html")]


def ledger_paths(text):
    return [ln.strip() for ln in text.split("\n")
            if ln.strip() and not ln.startswith("#")]


def check_site(site, ledger_text):
    """Errors for the built folder `site` against the ledger's text."""
    site = Path(site)
    errors = []
    pages = {p.relative_to(site).as_posix(): p for p in site.rglob("index.html")
             if SITE_LIBS not in p.relative_to(site).parts}
    html = {rel: p.read_text(encoding="utf-8") for rel, p in pages.items()}
    tombstone = {rel for rel, text in html.items() if "data-tombstone" in text}

    # 1. Every ledger path is a page or a tombstone.
    for url in ledger_paths(ledger_text):
        rel = url.lstrip("/") + "index.html"
        if rel not in pages:
            errors.append(f"{url}: in the ledger but not built")

    # 2. Paper pages carry the citation tags.
    for rel in sorted(pages):
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == "papers" and rel not in tombstone:
            names = _parse(html[rel]).meta
            if names.count("citation_title") != 1:
                errors.append(f"{rel}: needs exactly one citation_title")
            if "citation_author" not in names:
                errors.append(f"{rel}: needs at least one citation_author")
            if names.count("citation_publication_date") != 1:
                errors.append(f"{rel}: needs exactly one citation_publication_date")

    # 3. The sitemap lists every built page except tombstones.
    sitemap = site / "sitemap.xml"
    if not sitemap.is_file():
        errors.append("sitemap.xml: not found")
    else:
        listed = set()
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sitemap.read_text(encoding="utf-8")):
            path = re.sub(r"^https?://[^/]+", "", loc)
            listed.add(path[:-len("index.html")] if path.endswith("index.html") else path)
        for rel in sorted(set(pages) - tombstone):
            if _page_path(rel) not in listed:
                errors.append(f"{rel}: not in sitemap.xml")

    # 4. The home page shows the update date.
    if "index.html" not in pages:
        errors.append("index.html: not built")
    elif not LAST_UPDATED.search(html["index.html"]):
        errors.append("index.html: no 'Last updated YYYY-MM-DD' line")

    # 5. Nothing from the source folders was copied into the site.
    for p in sorted(site.rglob("*")):
        rel = p.relative_to(site).as_posix()
        if rel.split("/")[0] in FORBIDDEN_TOP:
            errors.append(f"{rel}: a source folder must not be in the site")

    # 6. No script, stylesheet or font from another site.
    for rel in sorted(pages):
        page = _parse(html[rel])
        for url in page.requests:
            if _third_party(url):
                errors.append(f"{rel}: loads a script, style or font from another site")
        for block in page.styles:
            errors += _css_errors(rel, block)
    for p in sorted(site.rglob("*.css")):
        errors += _css_errors(p.relative_to(site).as_posix(), p.read_text(encoding="utf-8"))
    return list(dict.fromkeys(errors))


def _css_errors(name, css):
    return [f"{name}: CSS loads from another site"
            for a, b in CSS_REFS.findall(css) if _third_party(a or b)][:1]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m checks.postrender _site")
        return 1
    if not at_repo_root():
        print("run this from the repo root")
        return 1
    ledger = Path("data/ledger.txt")
    errors = check_site(argv[0], ledger.read_text(encoding="utf-8") if ledger.is_file() else "")
    print("\n".join(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
