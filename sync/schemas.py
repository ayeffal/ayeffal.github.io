"""Validators for the repo's own data files and the owner's authored files.

Same style as export_schema.py: each validator returns a list of error
strings (empty means valid), rejects unknown keys, and names a position and
a field, never a value (decision 0009). The caller adds the file name.
"""

import re

from sync.export_schema import UID_RE, URL_RE, _valid_date

TYPES = ("papers", "talks", "posters")
ID_RE = re.compile(r"^[a-z]+(-[a-z]+)*-\d{4}-[a-z]+(-[a-z]+)?$")
REF_RE = re.compile(r"^(papers|talks|posters)/([^/]+)$")

MANIFEST_REQUIRED = {"uid", "type", "id"}
MANIFEST_OPTIONAL = {"withdrawn"}
AUTHORED_KEYS = {"related", "files"}
FILE_KEYS = {"url", "label", "rights"}

NOT_STRING = "must be a quoted string"


def derived_type(rec):
    """The manifest type of an export record: papers, talks or posters."""
    if rec["type"] == "publication":
        return "papers"
    return "posters" if rec.get("format") == "poster" else "talks"


def validate_manifest(data):
    """data/manifest.yml: a list of {uid, type, id, withdrawn?}."""
    if not isinstance(data, list):
        return ["top level: must be a list (an empty manifest is `[]`)"]
    errors = []
    seen_uid, seen_key = set(), set()
    for i, entry in enumerate(data):
        where = f"[{i}]"
        if not isinstance(entry, dict):
            errors.append(f"{where}: not a mapping")
            continue
        for f in sorted(MANIFEST_REQUIRED - entry.keys()):
            errors.append(f"{where}.{f}: required field missing")
        for f in sorted(entry.keys() - MANIFEST_REQUIRED - MANIFEST_OPTIONAL):
            errors.append(f"{where}.{f}: unknown field")
        for f in sorted(MANIFEST_REQUIRED | MANIFEST_OPTIONAL):
            if f in entry and not isinstance(entry[f], str):
                errors.append(f"{where}.{f}: {NOT_STRING}")
        uid, etype, eid = (entry.get(f) for f in ("uid", "type", "id"))
        if isinstance(uid, str):
            if not UID_RE.match(uid):
                errors.append(f"{where}.uid: does not match r-[a-z0-9]{{8}}")
            elif uid in seen_uid:
                errors.append(f"{where}.uid: duplicate")
            else:
                seen_uid.add(uid)
        if isinstance(etype, str) and etype not in TYPES:
            errors.append(f"{where}.type: unknown value")
        if isinstance(eid, str):
            if not ID_RE.match(eid):
                errors.append(f"{where}.id: does not match the ID format")
            elif isinstance(etype, str):
                if (etype, eid) in seen_key:
                    errors.append(f"{where}.id: duplicate within its type")
                seen_key.add((etype, eid))
        w = entry.get("withdrawn")
        if isinstance(w, str) and _valid_date(w) is None:
            errors.append(f"{where}.withdrawn: must be a valid YYYY-MM-DD")
    return errors


def validate_authored(front):
    """Front matter of authored/<type>/<id>.md. Phase 1: no `abstract`, no
    `files[].path`; both are errors until Phase 2 is built."""
    if not isinstance(front, dict):
        return ["front matter: not a mapping"]
    errors = []
    for k in sorted(front.keys() - AUTHORED_KEYS):
        if k == "abstract":
            errors.append("abstract: not supported yet (Phase 2)")
        else:
            errors.append(f"{k}: unknown key")

    related = front.get("related")
    if "related" in front:
        if not isinstance(related, list):
            errors.append("related: must be a list")
        else:
            for i, ref in enumerate(related):
                if not (isinstance(ref, str) and REF_RE.match(ref)
                        and ID_RE.match(ref.split("/", 1)[1])):
                    errors.append(f"related[{i}]: must be <type>/<id>")

    files = front.get("files")
    if "files" in front:
        if not isinstance(files, list):
            errors.append("files: must be a list")
        else:
            for i, entry in enumerate(files):
                where = f"files[{i}]"
                if not isinstance(entry, dict):
                    errors.append(f"{where}: not a mapping")
                    continue
                for f in sorted(entry.keys() - FILE_KEYS):
                    if f == "path":
                        errors.append(f"{where}.path: not supported yet (Phase 2)")
                    else:
                        errors.append(f"{where}.{f}: unknown key")
                for f in sorted(FILE_KEYS):
                    v = entry.get(f)
                    if f not in entry:
                        if f != "url" or "path" not in entry:
                            errors.append(f"{where}.{f}: required field missing")
                    elif not isinstance(v, str) or not v.strip():
                        errors.append(f"{where}.{f}: must be a non-empty string")
                    elif f == "url" and not URL_RE.match(v):
                        errors.append(f"{where}.url: must be an http(s) URL")
    return errors


def validate_cv(data):
    """data/cv.yml: {date}."""
    if not isinstance(data, dict):
        return ["top level: not a mapping"]
    errors = [f"{k}: unknown key" for k in sorted(data.keys() - {"date"})]
    if "date" not in data:
        errors.append("date: required field missing")
    elif not isinstance(data["date"], str):
        errors.append(f"date: {NOT_STRING}")
    elif _valid_date(data["date"]) is None:
        errors.append("date: must be a valid YYYY-MM-DD")
    return errors
