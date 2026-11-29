import datetime
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from sync import __main__ as m
from sync import importer as imp

TODAY = datetime.date(2026, 12, 1)
RECORD = {"uid": "r-aaaaaaa1", "type": "publication", "title": "Fish study",
          "date": "2024-05-31", "authors": ["Doe J"], "pub_type": "article",
          "article_kind": "original", "pub_status": "published",
          "venue": "Fake Journal", "doi": "10.0000/fake.1"}


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = os.path.realpath(self._tmp.name)
        self.root, self.vault = os.path.join(base, "repo"), os.path.join(base, "vault")
        os.makedirs(self.root)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=self.root, check=True)
        export = Path(self.vault, *imp.EXPORT_PARTS)
        export.parent.mkdir(parents=True)
        export.write_text(yaml.safe_dump({"schema_version": 1, "items": [RECORD]},
                                         sort_keys=False), encoding="utf-8")
        env = mock.patch.dict(os.environ, {"VAULT_DIR": self.vault})
        env.start()
        self.addCleanup(env.stop)

    def run_sync(self, *argv):
        return m.run(list(argv), cwd=self.root, today=TODAY)

    def files(self):
        return sorted(str(p.relative_to(self.root)).replace("\\", "/")
                      for p in Path(self.root).rglob("*")
                      if p.is_file() and ".git" not in p.relative_to(self.root).parts)

    def write(self, path, text):
        full = Path(self.root, path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(text, encoding="utf-8")


class Guards(Case):
    def test_refuses_without_hooks_path(self):
        subprocess.run(["git", "config", "--unset", "core.hooksPath"], cwd=self.root, check=True)
        lines, code = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn("hooksPath", lines[0])

    def test_refuses_when_vault_folder_is_missing(self):
        with mock.patch.dict(os.environ, {"VAULT_DIR": os.path.join(self.vault, "nope")}):
            lines, code = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn("vault folder not found", lines[0])

    def test_defaults_to_vault_in_home(self):
        home = os.path.dirname(self.vault)
        os.rename(self.vault, os.path.join(home, "Vault"))
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        with mock.patch.dict(os.environ, {"VAULT_DIR": ""}), \
                mock.patch("pathlib.Path.home", return_value=Path(home)):
            lines, code = self.run_sync("--dry-run")
        self.assertEqual((code, lines[-1]),
                         (0, "1 items need an ID, 0 missing from the export"))


class Flow(Case):
    def test_pending_file_stops_and_writes_only_itself(self):
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        lines, code = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn("1 entries need your confirmation in sync-pending.yml; "
                      "nothing else was written", lines[-1])
        self.assertEqual(self.files(), ["data/manifest.yml", "sync-pending.yml"])
        self.assertNotIn("Fish study", "\n".join(lines))

    def test_dry_run_writes_nothing_not_even_pending(self):
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        lines, code = self.run_sync("--dry-run")
        self.assertEqual((code, lines[-1]),
                         (0, "1 items need an ID, 0 missing from the export"))
        self.assertEqual(self.files(), ["data/manifest.yml"])

    def test_malformed_pending_gives_no_title(self):
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        self.write("sync-pending.yml", "new: [Fish study\n")
        lines, code = self.run_sync()
        self.assertEqual(code, 1)
        self.assertRegex(lines[0], r"^sync-pending.yml(\[\d+\])?: not valid YAML$")

    def test_confirmed_run_writes_everything_and_deletes_pending(self):
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        self.run_sync()
        text = Path(self.root, "sync-pending.yml").read_text(encoding="utf-8")
        self.write("sync-pending.yml", text.replace("confirm: no", "confirm: yes"))
        lines, code = self.run_sync()
        self.assertEqual(code, 0, lines)
        self.assertIn("papers: 1 rows, 0 pages, 0 tombstones, 1 new IDs, 0 newly withdrawn", lines)
        self.assertEqual(lines[-1], "cv: none")
        files = self.files()
        self.assertNotIn("sync-pending.yml", files)
        for f in ("data/items.yml", "papers/listing.yml", "data/ledger.txt", "cv/index.qmd"):
            self.assertIn(f, files)
        manifest = yaml.safe_load(Path(self.root, "data/manifest.yml").read_text(encoding="utf-8"))
        self.assertEqual(manifest[0]["id"], "doe-2024-fish")

    def test_dry_run_after_confirm_writes_nothing(self):
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        self.run_sync()
        text = Path(self.root, "sync-pending.yml").read_text(encoding="utf-8")
        self.write("sync-pending.yml", text.replace("confirm: no", "confirm: yes"))
        before = self.files()
        lines, code = self.run_sync("--dry-run")
        self.assertEqual((code, self.files()), (0, before))

    def test_privacy_error_stops_before_writing(self):
        leak = dict(RECORD, title="mail " + "someone" + "@" + "example.org")
        Path(self.vault, *imp.EXPORT_PARTS).write_text(
            yaml.safe_dump({"schema_version": 1, "items": [leak]}), encoding="utf-8")
        self.write("data/manifest.yml", imp.MANIFEST_HEADER + "[]\n")
        self.run_sync()
        text = Path(self.root, "sync-pending.yml").read_text(encoding="utf-8")
        self.write("sync-pending.yml", text.replace("confirm: no", "confirm: yes"))
        lines, code = self.run_sync()
        self.assertEqual(code, 1)
        self.assertTrue(any("email: privacy pattern" in ln for ln in lines))
        self.assertIn("sync-pending.yml", self.files())
        self.assertNotIn("data/items.yml", self.files())


if __name__ == "__main__":
    unittest.main()
