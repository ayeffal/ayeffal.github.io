"""File access for sync and checks: guarded writes, front matter, and the
four reader factories.

A reader is a pair `(read, paths)`: `read(path) -> bytes | None` (None for a
missing path) and `paths`, the sorted list of every file in that version.
Functions that read repo files take such a pair and never a repo root, so
the same code can check the disk, the index, a commit, or a planned write.
"""

import os
import subprocess
from pathlib import PurePosixPath

import yaml


class YamlError(Exception):
    """Not valid YAML. The message never quotes the file's text (0009)."""

    def __init__(self, line=None, message="not valid YAML"):
        self.line = line
        super().__init__(f"[{line}]: {message}" if line else message)


def load_yaml(text, line_offset=0):
    """yaml.safe_load that reports errors without the parser's own text,
    which quotes the broken line."""
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise YamlError(mark.line + 1 + line_offset if mark else None) from None


def read_front_matter(text):
    """Split a leading `---` YAML block from the body: (dict, body).
    No block gives ({}, text). Line endings are normalised to LF."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 3)
    if end == -1 and text.endswith("\n---"):
        end = len(text) - 4
    if end == -1:
        raise YamlError(1, "front matter is not closed")
    data = load_yaml(text[4:end + 1], line_offset=1)
    body = text[end + 5:]
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise YamlError(2, "front matter must be a mapping")
    return data, body


def at_repo_root(cwd="."):
    """True when `cwd` is the top folder of a git repo (the command lines
    refuse to run anywhere else)."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd,
                         capture_output=True, stdin=subprocess.DEVNULL)
    return top.returncode == 0 and os.path.samefile(top.stdout.decode().strip(), cwd)


def _allowed(path, allowed):
    p = PurePosixPath(path)
    if p.is_absolute() or ".." in p.parts or "\\" in path:
        return False
    return any(p.full_match(pattern) for pattern in allowed)


def write_outputs(outputs, allowed):
    """Write {relative_path: bytes}. Refuses the whole dict, writing nothing,
    if any path matches no pattern in `allowed`. Each file goes to
    `<path>.tmp` and is moved into place, over an existing file too."""
    bad = sorted(p for p in outputs if not _allowed(p, allowed))
    if bad:
        raise ValueError("refusing to write, path not allowed: " + ", ".join(bad))
    for path, data in outputs.items():
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)


def _git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          stdin=subprocess.DEVNULL)


def _names(args, cwd):
    result = _git(args, cwd)
    if result.returncode != 0:
        raise RuntimeError("git " + args[0] + " failed")
    return sorted(n.decode("utf-8") for n in result.stdout.split(b"\0") if n)


def _blob_reader(spec_prefix, cwd):
    def read(path):
        result = _git(["cat-file", "blob", spec_prefix + path], cwd)
        return result.stdout if result.returncode == 0 else None
    return read


def disk_reader(cwd="."):
    """The working tree: tracked and untracked-not-ignored files that exist."""
    names = _names(["ls-files", "-z", "--cached", "--others",
                    "--exclude-standard"], cwd)
    paths = sorted(n for n in set(names) if os.path.isfile(os.path.join(cwd, n)))

    def read(path):
        try:
            with open(os.path.join(cwd, path), "rb") as fh:
                return fh.read()
        except (FileNotFoundError, IsADirectoryError):
            return None
    return read, paths


def index_reader(cwd="."):
    """What is staged."""
    return _blob_reader(":", cwd), _names(["ls-files", "-z"], cwd)


def commit_reader(sha, cwd="."):
    """The files of one commit."""
    paths = _names(["ls-tree", "-r", "-z", "--name-only", sha], cwd)
    return _blob_reader(sha + ":", cwd), paths


def overlay_reader(outputs, base):
    """`outputs` ({path: bytes}) laid over another reader pair."""
    base_read, base_paths = base

    def read(path):
        return outputs[path] if path in outputs else base_read(path)
    return read, sorted(set(base_paths) | outputs.keys())
