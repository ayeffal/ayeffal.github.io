import tempfile
import unittest
from pathlib import Path

from checks import postrender as pr

LEDGER = "# h\n/\n/papers/\n/papers/doe-2024-a/\n/papers/doe-2020-old/\n"
PAPER = ('<html><head><meta name="citation_title" content="T">'
         '<meta name="citation_author" content="Doe, J">'
         '<meta name="citation_publication_date" content="2024"></head></html>')
TOMB = '<html><body><div data-tombstone="true">Withdrawn</div></body></html>'
HOME = "<html><body>Last updated 2026-12-01</body></html>"
SITEMAP = ('<urlset>' + "".join(f"<url><loc>https://ayeffal.github.io/{p}</loc></url>" for p in (
    "index.html", "papers/index.html", "papers/doe-2024-a/index.html")) + "</urlset>")


class Site(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.site = Path(self._tmp.name)
        self.put("index.html", HOME)
        self.put("papers/index.html", "<html></html>")
        self.put("papers/doe-2024-a/index.html", PAPER)
        self.put("papers/doe-2020-old/index.html", TOMB)
        self.put("sitemap.xml", SITEMAP)

    def put(self, rel, text):
        p = self.site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def errors(self, ledger=LEDGER):
        return pr.check_site(self.site, ledger)

    def test_good_site_passes(self):
        self.assertEqual(self.errors(), [])

    def test_ledger_page_not_built(self):
        self.assertEqual(self.errors(LEDGER + "/talks/\n"), ["/talks/: in the ledger but not built"])

    def test_tombstone_counts_as_built_and_needs_no_tags_or_sitemap(self):
        self.assertEqual(self.errors(), [])

    def test_missing_citation_tags(self):
        self.put("papers/doe-2024-a/index.html", "<html></html>")
        errs = self.errors()
        self.assertEqual(len(errs), 3)

    def test_duplicate_citation_title(self):
        self.put("papers/doe-2024-a/index.html", PAPER.replace(
            "</head>", '<meta name="citation_title" content="U"></head>'))
        self.assertEqual(self.errors(),
                         ["papers/doe-2024-a/index.html: needs exactly one citation_title"])

    def test_sitemap_either_form(self):
        self.put("sitemap.xml", SITEMAP.replace("papers/doe-2024-a/index.html", "papers/doe-2024-a/"))
        self.assertEqual(self.errors(), [])

    def test_page_missing_from_sitemap(self):
        self.put("sitemap.xml", SITEMAP.replace(
            "<url><loc>https://ayeffal.github.io/papers/doe-2024-a/index.html</loc></url>", ""))
        self.assertEqual(self.errors(), ["papers/doe-2024-a/index.html: not in sitemap.xml"])

    def test_no_sitemap(self):
        (self.site / "sitemap.xml").unlink()
        self.assertEqual(self.errors(), ["sitemap.xml: not found"])

    def test_last_updated_missing(self):
        self.put("index.html", "<html>Last updated local preview</html>")
        self.assertEqual(self.errors(), ["index.html: no 'Last updated YYYY-MM-DD' line"])

    def test_source_folder_copied(self):
        self.put("authored/home.md", "x")
        self.assertIn("authored: a source folder must not be in the site", self.errors())
        self.assertIn("authored/home.md: a source folder must not be in the site", self.errors())

    def test_third_party_script_style_font(self):
        for tag in ('<script src="https://cdn.example.org/a.js"></script>',
                    '<script src="//cdn.example.org/a.js"></script>',
                    '<link rel="stylesheet" href="https://fonts.example.org/css">',
                    '<link rel="preload" as="font" href="https://fonts.example.org/f.woff2">'):
            self.put("index.html", HOME.replace("<body>", "<head>" + tag + "</head><body>"))
            self.assertEqual(self.errors(),
                             ["index.html: loads a script, style or font from another site"], tag)

    def test_links_and_own_host_are_allowed(self):
        self.put("index.html", HOME.replace(
            "<body>", '<body><a href="https://orcid.org/x">o</a>'
            '<script src="https://ayeffal.github.io/a.js"></script>'
            '<link rel="stylesheet" href="site_libs/a.css">'))
        self.assertEqual(self.errors(), [])

    def test_css_import_and_url(self):
        self.put("site_libs/a.css", '@import "https://fonts.example.org/x.css";')
        self.assertEqual(self.errors(), ["site_libs/a.css: CSS loads from another site"])
        self.put("site_libs/a.css", "a{background:url(https://img.example.org/x.png)}")
        self.assertEqual(self.errors(), ["site_libs/a.css: CSS loads from another site"])
        self.put("site_libs/a.css", "a{background:url(data:image/png;base64,AAAA)}")
        self.assertEqual(self.errors(), [])

    def test_inline_style(self):
        self.put("index.html", HOME.replace(
            "<body>", '<head><style>@import url("https://f.example.org/x.css");</style></head><body>'))
        self.assertEqual(self.errors(), ["index.html: CSS loads from another site"])

    def test_site_libs_pages_are_not_pages(self):
        self.put("site_libs/x/index.html", "<html></html>")
        self.assertEqual(self.errors(), [])


if __name__ == "__main__":
    unittest.main()
