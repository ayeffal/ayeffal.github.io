"""Privacy scan for text that can carry vault data or is published.

Patterns (kinds): absolute path, DNI, CUIL, email, phone, address word,
postal code, username. Any change to a pattern is made in the design first.
Error messages name file, line and kind, never the matched text (0009).
"""

import re
from pathlib import PurePosixPath

SCAN_SCOPE = (
    "data/**", "authored/**", "**/*.qmd", "*/listing.yml", "_quarto.yml",
    "_includes/**", "README.md", "LICENSE*",
)
PATH_SCOPE = (
    ".claude/**", "CLAUDE.md", ".githooks/**", ".github/**", ".gitignore",
    ".gitattributes", "requirements.txt",
)

EXEMPT = [
    re.compile(r"10\.\d{4,9}/\S+"),                      # DOI
    re.compile(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]"),         # ORCID iD
    re.compile(r"\d{4}-\d{2}-\d{2}"),                    # YYYY-MM-DD
]

PATH_PATTERNS = [
    ("absolute path", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?![\\/])")),
    ("absolute path", re.compile(r"/Users/|/home/|~/")),
]
# DNI and CUIL are looked for only outside URLs: record IDs in Zenodo or
# PubMed links are 8 digits long.
NOT_IN_URL = [
    ("DNI", re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}\b")),
    ("CUIL", re.compile(r"\b\d{2}-?\d{8}-?\d\b")),
]
URL = re.compile(r"https?://\S+")
DATA_PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}")),
    ("phone", re.compile(r"\+54[\s-]?\d")),
    ("address word", re.compile(r"\b(calle|piso|depto|dpto)\b", re.IGNORECASE)),
    ("postal code", re.compile(r"\b[A-Z]\d{4}[A-Z]{3}\b")),
]
PHONE_GROUPS = re.compile(r"\b\d{2,4}([\s-]\d{2,4}){2,}\b")


def _in(path, globs):
    return any(PurePosixPath(path).full_match(g) for g in globs)


def in_scope(path):
    return _in(path, SCAN_SCOPE)


def in_path_scope(path):
    return _in(path, PATH_SCOPE)


def _kinds(line, paths_only):
    kinds = [k for k, rx in PATH_PATTERNS if rx.search(line)]
    if paths_only:
        return kinds
    for rx in EXEMPT:
        line = rx.sub(" ", line)
    without_urls = URL.sub(" ", line)
    kinds += [k for k, rx in NOT_IN_URL if rx.search(without_urls)]
    kinds += [k for k, rx in DATA_PATTERNS if rx.search(line)]
    if not line.lstrip().startswith("pages:"):
        if any(sum(c.isdigit() for c in m.group()) >= 8
               for m in PHONE_GROUPS.finditer(line)):
            kinds.append("phone")
    return kinds


def _word(term):
    return re.compile(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])",
                      re.IGNORECASE)


def scan_text(text, source_name, username=None, home=None, paths_only=False):
    """Errors as `<file>[<line>]: <kind>: privacy pattern`, one per kind per
    line, in line order."""
    local = [_word(t) for t in (username, home) if t]
    errors = []
    for n, line in enumerate(text.splitlines(), 1):
        kinds = list(dict.fromkeys(_kinds(line, paths_only)))
        if any(rx.search(line) for rx in local):
            kinds.append("username")
        errors += [f"{source_name}[{n}]: {k}: privacy pattern" for k in kinds]
    return errors
