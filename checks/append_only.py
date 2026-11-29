"""Append-only rules for data/manifest.yml and data/ledger.txt."""


def check_manifest(old, new):
    """`old` and `new` are lists of entries. Every old entry must still be
    first, in order and unchanged, except that `withdrawn` may be added."""
    errors = []
    if len(new) < len(old):
        errors.append("data/manifest.yml: an entry was removed")
    for i, before in enumerate(old[:len(new)]):
        after = new[i]
        if after == before:
            continue
        added = (isinstance(after, dict) and "withdrawn" not in before
                 and {k: v for k, v in after.items() if k != "withdrawn"} == before)
        if not added:
            errors.append(f"data/manifest.yml[{i}]: entry changed or reordered")
    return errors


def check_ledger(old, new):
    """`old` and `new` are lists of ledger lines; no old page line may go."""
    kept = set(new)
    return [f"data/ledger.txt: a page line was removed ({n} of the old file)"
            for n in [sum(1 for ln in old if ln.strip() and not ln.startswith('#')
                          and ln not in kept)] if n]
