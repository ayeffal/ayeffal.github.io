import os
import subprocess
import tempfile
import unittest

from sync import files as f


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    *args], cwd=cwd, check=True, capture_output=True)


class TempRepo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        git(self.root, "init", "-q")

    def put(self, path, data=b"x"):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data)


class WriteOutputs(TempRepo):
    def setUp(self):
        super().setUp()
        self._cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self._cwd)

    def test_writes_and_replaces(self):
        f.write_outputs({"data/a.yml": b"one"}, ["data/*.yml"])
        f.write_outputs({"data/a.yml": b"two"}, ["data/*.yml"])
        with open("data/a.yml", "rb") as fh:
            self.assertEqual(fh.read(), b"two")
        self.assertFalse(os.path.exists("data/a.yml.tmp"))

    def test_refuses_everything_if_one_path_is_not_allowed(self):
        with self.assertRaises(ValueError):
            f.write_outputs({"data/a.yml": b"x", "authored/home.md": b"y"}, ["data/*.yml"])
        self.assertFalse(os.path.exists("data"))

    def test_patterns(self):
        with self.assertRaises(ValueError):          # * stays within one folder
            f.write_outputs({"papers/x/index.qmd": b"x"}, ["papers/*.qmd"])
        f.write_outputs({"papers/x/index.qmd": b"x"}, ["papers/**/index.qmd"])

    def test_refuses_escapes(self):
        for bad in ("../x", "data/../../x", "/abs", "data\\x.yml"):
            with self.assertRaises(ValueError):
                f.write_outputs({bad: b"x"}, ["**"])


class FrontMatter(unittest.TestCase):
    def test_split(self):
        data, body = f.read_front_matter("---\nrelated: [a]\n---\nBody\n")
        self.assertEqual((data, body), ({"related": ["a"]}, "Body\n"))

    def test_crlf(self):
        data, body = f.read_front_matter("---\r\nk: v\r\n---\r\nBody\r\n")
        self.assertEqual((data, body), ({"k": "v"}, "Body\n"))

    def test_none_and_empty(self):
        self.assertEqual(f.read_front_matter("Just text\n"), ({}, "Just text\n"))
        self.assertEqual(f.read_front_matter("---\n---\nBody"), ({}, "Body"))

    def test_only_front_matter(self):
        self.assertEqual(f.read_front_matter("---\nk: v\n---"), ({"k": "v"}, ""))

    def test_bad_yaml_reports_line_not_text(self):
        with self.assertRaises(f.YamlError) as cm:
            f.read_front_matter("---\nok: 1\nSECRET: [unclosed\n---\nBody")
        self.assertIn("not valid YAML", str(cm.exception))
        self.assertNotIn("SECRET", str(cm.exception))
        self.assertTrue(str(cm.exception).startswith("["))

    def test_not_closed_or_not_mapping(self):
        with self.assertRaises(f.YamlError):
            f.read_front_matter("---\nk: v\nBody")
        with self.assertRaises(f.YamlError):
            f.read_front_matter("---\n- a\n---\nBody")


class Readers(TempRepo):
    def test_index_returns_staged_bytes(self):
        self.put("a.txt", b"staged")
        git(self.root, "add", "a.txt")
        self.put("a.txt", b"edited after staging")
        self.put("untracked.txt")
        read, paths = f.index_reader(self.root)
        self.assertEqual(read("a.txt"), b"staged")
        self.assertEqual(paths, ["a.txt"])
        self.assertIsNone(read("untracked.txt"))
        self.assertIsNone(read("missing.txt"))

    def test_disk_sees_untracked_not_ignored(self):
        self.put(".gitignore", b"ignored.txt\n")
        self.put("new.txt", b"n")
        self.put("ignored.txt")
        self.put("gone.txt")
        git(self.root, "add", "gone.txt")
        os.remove(os.path.join(self.root, "gone.txt"))
        read, paths = f.disk_reader(self.root)
        self.assertEqual(paths, [".gitignore", "new.txt"])
        self.assertEqual(read("new.txt"), b"n")
        self.assertIsNone(read("gone.txt"))
        self.assertIsNone(read("missing.txt"))

    def test_non_ascii_names(self):
        self.put("authored/papers/ñandú.md", b"x")
        git(self.root, "add", ".")
        self.assertEqual(f.index_reader(self.root)[1], ["authored/papers/ñandú.md"])

    def test_commit_reader(self):
        self.put("a.txt", b"v1")
        git(self.root, "add", "a.txt")
        git(self.root, "commit", "-q", "-m", "one")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, check=True,
                             capture_output=True, text=True).stdout.strip()
        self.put("a.txt", b"v2")
        read, paths = f.commit_reader(sha, self.root)
        self.assertEqual(read("a.txt"), b"v1")
        self.assertEqual(paths, ["a.txt"])
        self.assertIsNone(read("missing.txt"))

    def test_overlay(self):
        self.put("a.txt", b"base")
        self.put("b.txt", b"base-b")
        git(self.root, "add", ".")
        read, paths = f.overlay_reader({"a.txt": b"new", "c.txt": b"c"},
                                       f.index_reader(self.root))
        self.assertEqual(read("a.txt"), b"new")
        self.assertEqual(read("b.txt"), b"base-b")
        self.assertEqual(read("c.txt"), b"c")
        self.assertIsNone(read("missing.txt"))
        self.assertEqual(paths, ["a.txt", "b.txt", "c.txt"])


if __name__ == "__main__":
    unittest.main()
