import os
import subprocess
import tempfile
import unittest

from checks import __main__ as m
from checks.pdf_fixture import make_pdf

GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@localhost",
       "-c", "commit.gpgsign=false"]
EMAIL = "someone" + "@" + "example" + ".org"
MANIFEST = '- uid: "r-aaaaaaa1"\n  type: "papers"\n  id: "doe-2024-a"\n'


class Repo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.run([*GIT, *args], cwd=self.root, check=True,
                              capture_output=True, text=True).stdout

    def put(self, path, data):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode())

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def run_checks(self, *argv):
        return m.run(list(argv), cwd=self.root)


class Basics(Repo):
    def test_not_repo_root(self):
        sub = os.path.join(self.root, "sub")
        os.makedirs(sub)
        errors, _, _ = m.run([], cwd=sub)
        self.assertEqual(errors, ["run this from the repo root"])

    def test_malformed_yaml_gives_no_content(self):
        self.put("data/manifest.yml", "- uid: [SECRET\n")
        errors, _, _ = self.run_checks()
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^data/manifest.yml\[\d+\]: not valid YAML$")

    def test_py_not_binary_checked_but_pdf_is(self):
        self.put("code.py", "x = 1\n")
        self.put("a.pdf", make_pdf("Hi", info={"/Author": "Someone"}))
        self.git("add", "-A")
        errors, _, _ = self.run_checks("--staged")
        self.assertEqual(errors, ["a.pdf: PDF Info key /Author is not allowed"])

    def test_unknown_binary(self):
        self.put("x.bin", b"\xff\xfe\x00\x01")
        errors, _, _ = self.run_checks()
        self.assertEqual(errors, ["x.bin: unknown binary"])

    def test_privacy_in_scope_only(self):
        self.put("data/note.txt", "mail " + EMAIL)
        self.put("code.py", "# " + EMAIL)
        errors, _, _ = self.run_checks()
        self.assertEqual(errors, ["data/note.txt[1]: email: privacy pattern"])

    def test_schema_error_names_no_value(self):
        self.put("authored/papers/doe-2024-a.md", "---\nsecretkey: 1\n---\n")
        errors, _, _ = self.run_checks()
        self.assertIn("authored/papers/doe-2024-a.md: secretkey: unknown key", errors)

    def test_pending_file_warns_only_when_staged(self):
        self.put("sync-pending.yml", "new: []\n")
        self.put("a.txt", "x")
        self.git("add", "a.txt")
        errors, warnings, _ = self.run_checks("--staged")
        self.assertEqual((errors, len(warnings)), ([], 1))
        self.assertEqual(self.run_checks()[1], [])


class History(Repo):
    def test_root_commit_has_no_base(self):
        self.put("a.txt", "x")
        self.commit()
        _, _, notes = self.run_checks("--commit", "HEAD")
        self.assertIn("append-only check skipped: no base commit", notes)

    def test_empty_base_skips(self):
        self.put("a.txt", "x")
        self.commit()
        _, _, notes = self.run_checks("--commit", "HEAD", "--base", "")
        self.assertIn("append-only check skipped: no base commit", notes)

    def test_removed_manifest_entry_caught_staged(self):
        self.put("data/manifest.yml", MANIFEST)
        self.commit()
        self.put("data/manifest.yml", "[]\n")
        self.git("add", "-A")
        errors, _, _ = self.run_checks("--staged")
        self.assertIn("data/manifest.yml: an entry was removed", errors)

    def test_non_ancestor_base_skips(self):
        self.put("a.txt", "x")
        self.commit()
        self.git("checkout", "-q", "-b", "other")
        self.put("b.txt", "y")
        self.commit()
        other = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-q", "-")
        self.put("c.txt", "z")
        self.commit()
        _, _, notes = self.run_checks("--commit", "HEAD", "--base", other)
        self.assertIn("append-only check skipped: base is not an ancestor", notes)

    def test_generate_check_skipped_without_ledger(self):
        self.put("a.txt", "x")
        self.commit()
        self.assertEqual(self.run_checks()[0], [])

    def test_unchanged_authored_file_still_seen_when_staged(self):
        self.put("data/manifest.yml", "[]\n")
        self.put("data/ledger.txt", "# h\n")
        self.put("authored/papers/doe-2024-a.md", "Summary.\n")
        self.commit()
        self.put("other.txt", "x")
        self.git("add", "-A")
        errors, _, _ = self.run_checks("--staged")
        self.assertIn("authored/papers/doe-2024-a.md: authored file matches no item", errors)


if __name__ == "__main__":
    unittest.main()
