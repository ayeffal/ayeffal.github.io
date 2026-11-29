"""python -m checks [--staged | --commit <sha>] [--base <ref>] [--local]

Runs the repo's checks on the files of one version (design: "Checks").
Messages name file, position and field, never a value (0009).
"""

import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath

from checks import append_only, binaries, privacy
from sync import generate
from sync.export_schema import validate_export
from sync.files import (YamlError, at_repo_root, commit_reader, disk_reader,
                        index_reader, load_yaml, read_front_matter)
from sync.schemas import TYPES, validate_authored, validate_cv, validate_manifest


def _git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          stdin=subprocess.DEVNULL)


def _names(args, cwd):
    r = _git(args, cwd)
    if r.returncode != 0:
        raise RuntimeError("git " + args[0] + " failed")
    return sorted(n.decode("utf-8") for n in r.stdout.split(b"\0") if n)


def _yaml_msg(path, e):
    return f"{path}{e}" if e.line else f"{path}: {e}"


def _text(raw):
    try:
        return raw.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None


def _schemas(read, paths):
    errors = []
    for path, validate in (("data/items.yml", validate_export),
                           ("data/manifest.yml", validate_manifest),
                           ("data/cv.yml", validate_cv)):
        raw = read(path)
        text = None if raw is None else _text(raw)
        if text is None:
            continue
        try:
            problems = validate(load_yaml(text))
        except YamlError as e:
            errors.append(_yaml_msg(path, e))
            continue
        errors += [f"{path}: {p}" for p in problems]
    for path in paths:
        if not any(PurePosixPath(path).full_match(f"authored/{t}/*.md") for t in TYPES):
            continue
        text = _text(read(path) or b"")
        try:
            front, _ = read_front_matter(text or "")
        except YamlError as e:
            errors.append(_yaml_msg(path, e))
            continue
        errors += [f"{path}: {p}" for p in validate_authored(front)]
    return errors


def _scan(read, scan_paths, local):
    errors, extra = [], {}
    if local:
        extra = {"username": getpass.getuser(), "home": str(Path.home())}
    for path in scan_paths:
        raw = read(path)
        if raw is None or binaries.is_checked_extension(path):
            continue
        if binaries.is_unknown_binary(raw):
            continue
        text = raw.decode("utf-8")
        if privacy.in_scope(path):
            errors += privacy.scan_text(text, path, **extra)
        elif privacy.in_path_scope(path):
            errors += privacy.scan_text(text, path, paths_only=True, **extra)
    return errors


def _binaries(read, scan_paths):
    errors = []
    for path in scan_paths:
        raw = read(path)
        if raw is None:
            continue
        if binaries.is_checked_extension(path):
            errors += binaries.check_binary(path, raw)
        elif binaries.is_unknown_binary(raw):
            errors.append(f"{path}: unknown binary")
    return errors


def _resolves(ref, cwd):
    return _git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"], cwd).returncode == 0


def _manifest_list(raw):
    if raw is None:
        return []
    text = _text(raw)
    data = load_yaml(text) if text is not None else None
    return data if isinstance(data, list) else []


def _ledger_lines(read):
    raw = read("data/ledger.txt")
    return (_text(raw) or "").split("\n") if raw is not None else []


def _append_only(read, base_ref, tip, cwd, notes):
    """`tip` is the commit being checked (None for the index or the disk).
    `base_ref` is None when there is no base."""
    if not base_ref or set(base_ref) == {"0"} or not _resolves(base_ref, cwd):
        notes.append("append-only check skipped: no base commit")
        return []
    if tip is not None and _git(["merge-base", "--is-ancestor", base_ref, tip],
                                cwd).returncode != 0:
        notes.append("append-only check skipped: base is not an ancestor")
        return []
    old_read, _ = commit_reader(base_ref, cwd)
    try:
        errors = append_only.check_manifest(_manifest_list(old_read("data/manifest.yml")),
                                            _manifest_list(read("data/manifest.yml")))
    except YamlError as e:
        return [_yaml_msg("data/manifest.yml", e)]
    return errors + append_only.check_ledger(_ledger_lines(old_read), _ledger_lines(read))


def run(argv=None, cwd="."):
    """Returns (errors, warnings, notes)."""
    ap = argparse.ArgumentParser(prog="checks")
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--commit")
    ap.add_argument("--base")
    ap.add_argument("--local", action="store_true")
    args = ap.parse_args(argv)
    errors, warnings, notes = [], [], []
    if not at_repo_root(cwd):
        return ["run this from the repo root"], warnings, notes

    tip = None
    if args.staged:
        read, paths = index_reader(cwd)
        scan = _names(["diff", "--cached", "-z", "--name-only",
                       "--diff-filter=ACMR"], cwd)
        base = "HEAD"
    elif args.commit:
        read, paths = commit_reader(args.commit, cwd)
        scan, tip = paths, args.commit
        base = args.base if args.base is not None else (
            args.commit + "^" if _resolves(args.commit + "^", cwd) else None)
    else:
        read, paths = disk_reader(cwd)
        scan, base = paths, args.base
        tip = "HEAD" if base else None

    errors += _schemas(read, paths)
    errors += _scan(read, scan, args.local)
    errors += _binaries(read, scan)
    try:
        errors += _append_only(read, base, tip, cwd, notes)
    except YamlError as e:
        errors.append(_yaml_msg("data/manifest.yml", e))
    errors += generate.check(read, paths)
    if args.staged and os.path.exists(os.path.join(cwd, "sync-pending.yml")):
        warnings.append("sync-pending.yml exists: entries are waiting for confirmation")
    return list(dict.fromkeys(errors)), warnings, notes


def main(argv=None, cwd="."):
    errors, warnings, notes = run(argv, cwd)
    for line in notes:
        print(line)
    for line in warnings:
        print("warning: " + line)
    for line in errors:
        print(line)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
