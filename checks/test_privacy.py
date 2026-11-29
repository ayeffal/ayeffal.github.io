import unittest
from pathlib import Path

from checks import privacy as p

# Fake leaks are built from pieces so no tracked file contains one.
DNI = "12" + "." + "345" + "." + "678"
CUIL = "20" + "-" + "12345678" + "-" + "9"
EMAIL = "someone" + "@" + "example" + ".org"
PHONE_AR = "+54" + " 11 5555 1234"
PHONE_GROUPS = "11" + " 5555" + " 1234"
CPA = "C" + "1425" + "ABC"
WIN = "C" + ":" + "\\" + "Users" + "\\x"
WIN2 = "C" + ":" + "/Users/x"


def kinds(text, **kw):
    return [e.split(": ")[1] for e in p.scan_text(text, "f", **kw)]


class Scan(unittest.TestCase):
    def test_each_kind_is_caught(self):
        self.assertEqual(kinds(DNI), ["DNI"])
        self.assertIn("CUIL", kinds(CUIL))
        self.assertEqual(kinds(EMAIL), ["email"])
        self.assertEqual(kinds(PHONE_AR), ["phone"])
        self.assertEqual(kinds(PHONE_GROUPS), ["phone"])
        self.assertEqual(kinds("vive en la calle Falsa"), ["address word"])
        self.assertEqual(kinds(CPA), ["postal code"])
        self.assertIn("absolute path", kinds(WIN))
        self.assertIn("absolute path", kinds(WIN2))
        self.assertIn("absolute path", kinds("see ~/notes"))
        self.assertIn("absolute path", kinds("/home/x/y"))

    def test_normal_publication_data_is_clean(self):
        for text in ("2024", "pages: 101-110-120-130", "Fake Journal 1234, 101-110",
                     "https://x.org/a", "10.1234/abc.5678.9012",
                     "0000-0002-1825-0097", "2024-12-24", "Doe J, Roe AB"):
            self.assertEqual(kinds(text), [], text)

    def test_record_ids_in_urls_are_not_a_dni(self):
        for url in ("https://zenodo.org/records/12345678",
                    "https://pubmed.ncbi.nlm.nih.gov/38123456/"):
            self.assertEqual(kinds("url: " + url), [], url)

    def test_dni_next_to_a_url_is_still_caught(self):
        self.assertEqual(kinds("see https://x.org/a and " + DNI), ["DNI"])
        self.assertEqual(kinds("12345678"), ["DNI"])

    def test_email_inside_a_url_is_still_caught(self):
        self.assertEqual(kinds("https://x.org/a?mail=" + EMAIL), ["email"])

    def test_pages_line_is_not_a_phone(self):
        self.assertEqual(kinds("pages: 1234-5678-9012"), [])
        self.assertEqual(kinds("see 1234-5678-9012"), ["phone"])

    def test_username_and_home(self):
        self.assertEqual(kinds("by Fakeuser1 today", username="fakeuser1"), ["username"])
        self.assertEqual(kinds("by Fakeusers today", username="fakeuser"), [])
        self.assertEqual(kinds("in " + "h" + "ome-dir", home="home-dir"), ["username"])

    def test_paths_only(self):
        self.assertEqual(kinds(EMAIL, paths_only=True), [])
        self.assertIn("absolute path", kinds(WIN, paths_only=True))

    def test_messages_hold_no_matched_text(self):
        for leak in (DNI, EMAIL, WIN, PHONE_AR):
            for msg in p.scan_text("x\n" + leak, "file.md"):
                self.assertNotIn(leak, msg)
                self.assertTrue(msg.startswith("file.md[2]: "))
                self.assertTrue(msg.endswith(": privacy pattern"))

    def test_scopes(self):
        for path in ("data/items.yml", "index.qmd", "papers/x/index.qmd",
                     "papers/listing.yml", "README.md", "LICENSE-CONTENT.md"):
            self.assertTrue(p.in_scope(path), path)
        for path in ("checks/privacy.py", "design/academic-website.md"):
            self.assertFalse(p.in_scope(path), path)
        self.assertTrue(p.in_path_scope("CLAUDE.md"))
        self.assertTrue(p.in_path_scope(".claude/settings.json"))
        self.assertFalse(p.in_path_scope("sync/files.py"))

    def test_claude_md_path_is_caught(self):
        self.assertTrue(p.scan_text("vault at " + WIN, "CLAUDE.md", paths_only=True))

    def test_sample_export_is_clean(self):
        sample = Path(__file__).resolve().parent.parent / "design" / "site-export.sample.yaml"
        self.assertEqual(p.scan_text(sample.read_text(encoding="utf-8"), "sample"), [])


if __name__ == "__main__":
    unittest.main()
