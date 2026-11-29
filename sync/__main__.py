"""python -m sync [--dry-run]

Import the vault's site export, then regenerate the site files. Every check
runs in memory before anything is written. The report gives counts only,
never a title or a value (decision 0009).
"""

import argparse
import datetime
import getpass
import os
import subprocess
import sys
from pathlib import Path

from sync import generate, importer
from sync.files import (YamlError, at_repo_root, disk_reader, load_yaml,
                        overlay_reader, write_outputs)

IMPORT_WRITE = ("data/manifest.yml", "data/items.yml", "data/cv.yml", "cv/cv-public.pdf")
PENDING = "sync-pending.yml"


def _hooks_path(cwd):
    r = subprocess.run(["git", "config", "core.hooksPath"], cwd=cwd,
                       capture_output=True, stdin=subprocess.DEVNULL)
    return r.stdout.decode().strip()


def _report(gen_report, counts):
    lines = []
    for t, g in gen_report.items():
        c = counts[t]
        lines.append(f"{t}: {g['rows']} rows, {g['pages']} pages, {g['tombstones']} tombstones, "
                     f"{c['new_ids']} new IDs, {c['newly_withdrawn']} newly withdrawn")
    lines.append(f"cv: {counts['cv']}")
    return lines


def run(argv=None, cwd=".", today=None):
    ap = argparse.ArgumentParser(prog="sync")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    today = today or datetime.date.today()
    out = []

    if not at_repo_root(cwd):
        return ["run this from the repo root"], 1
    if _hooks_path(cwd) != ".githooks":
        return ["git config core.hooksPath must be .githooks"], 1
    vault = os.environ.get("VAULT_DIR") or str(Path.home() / "Vault")
    if not os.path.isdir(vault):
        return ["vault folder not found: set VAULT_DIR, or put the vault at ~/Vault"], 1

    read, paths = disk_reader(cwd)
    pending = None
    pending_path = os.path.join(cwd, PENDING)
    if os.path.exists(pending_path):
        with open(pending_path, encoding="utf-8") as fh:
            try:
                pending = load_yaml(fh.read())
            except YamlError as e:
                return [f"{PENDING}{e}" if e.line else f"{PENDING}: {e}"], 1

    try:
        import_outputs, pending_out, counts = importer.import_export(
            vault, read, pending, today)
    except importer.SyncError as e:
        return e.errors, 1

    if pending_out is not None:
        out += counts["problems"]
        n_new = sum(c["need_id"] for t, c in counts.items() if t in generate.TYPES)
        n_missing = sum(c["missing"] for t, c in counts.items() if t in generate.TYPES)
        if args.dry_run:
            out.append(f"{n_new} items need an ID, {n_missing} missing from the export")
            return out, 0
        old = os.getcwd()
        os.chdir(cwd)
        try:
            write_outputs({PENDING: importer.render_pending(pending_out).encode("utf-8")},
                          [PENDING])
        finally:
            os.chdir(old)
        out.append(f"{n_new + n_missing} entries need your confirmation in "
                   f"{PENDING}; nothing else was written")
        return out, 1

    try:
        gen_outputs, gen_report = generate.build_outputs(
            *overlay_reader(import_outputs, (read, paths)))
    except generate.GenerateError as e:
        return e.errors, 1

    from checks import binaries, privacy

    errors = []
    who = {"username": getpass.getuser(), "home": str(Path.home())}
    for path, data in {**import_outputs, **gen_outputs}.items():
        if binaries.is_checked_extension(path):
            errors += binaries.check_binary(path, data)
        else:
            errors += privacy.scan_text(data.decode("utf-8"), path, **who)
    if errors:
        return errors, 1

    out += _report(gen_report, counts)
    if args.dry_run:
        return out, 0

    old = os.getcwd()
    os.chdir(cwd)
    try:
        write_outputs(import_outputs, IMPORT_WRITE)
        write_outputs(gen_outputs, generate.GENERATED_PATTERNS)
        if os.path.exists(PENDING):
            os.remove(PENDING)
    finally:
        os.chdir(old)
    return out, 0


def main(argv=None, cwd=".", today=None):
    lines, code = run(argv, cwd, today)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
