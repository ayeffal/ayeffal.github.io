# Stage 9: Implementation Readiness Report

- Target: `design/academic-website.md` at commit `8573b86`, DetailedRange
  lines 1039–1794 ("Detailed Implementation Plan" to the end)
- Date: 2026-11-28
- Reviewers, each in a fresh context, all completed:
  - egm-implementation-readiness (`implementation-readiness-standard`): 5 Blockers, 14 Majors, 11 Nits
  - egm-codebase-details (`implementation-readiness-standard`): 4 Blockers, 12 Majors, 12 Nits
  - egm-style: 1 Blocker, 21 Majors, about 30 Nits
- Goldfish context: `design/concepts_brief.md`, `docs/decisions/0001`–`0010`,
  `design/site-export.sample.yaml`, `sync/export_schema.py`,
  `sync/test_export_schema.py` (the style reviewer got only the brief and
  the decisions).

## Summary

Merged and deduplicated: **7 Blockers, 21 Majors, one batch of Nits, 2
contested**. Every reviewer reached the same verdict: the plan is
not ready to build as written. The failures are concrete: the checks
would refuse every commit, the steps can't be done in the listed order,
CI can't build, and `confirm: yes` would never be accepted. Most fixes are
short, exact rules added to the plan.

The orchestrator verified these against the repo:
- `authored/home-research-text.md` exists; `design/home-research-text.md` does not.
- The `[A-Za-z]:[\\/]` regex matches `https://`.
- PyYAML loads `yes` as `True`, `no` as `False`, and an unquoted date as `datetime.date`.
- `.gitattributes` already holds `* text=auto eol=lf`.
- `staging/` is already in `.gitignore`.

"Sources" gives the reviewer short names: IR = readiness, CD =
codebase-details, ST = style.

## Blockers

| # | Finding | Proposed fix | Sources |
| :--- | :--- | :--- | :--- |
| R1 | `checks` step 3 runs the binary check "on every other file", which only accepts PDF, JPEG and PNG, so every `.py`, `.md` and test file fails. | Binary check only on `.pdf`, `.jpg`, `.jpeg`, `.png` (any case); a file with those extensions whose leading bytes don't match is an error; any other file that isn't valid UTF-8 (or has a NUL byte) is "unknown binary". | IR B1, CD B2, ST B1 |
| R2 | The absolute-path pattern `[A-Za-z]:[\\/]` matches every URL (`s:/` in `https://`); the sample export can't scan clean. "The exact regexes are fixed in the code" leaves it to the implementer. | `(?<![A-Za-z0-9])[A-Za-z]:[\\/](?![\\/])`; tests: `https://x.org/a` clean, `C:\Users\x` and `C:/Users/x` caught. The listed regexes are the spec; any change is made in this design first. | IR B2, CD B3, ST M8 |
| R3 | `build_outputs(read)` and `check(read)` can't find authored files: a read function can't list a folder. Under `--staged` the only list is the changed files. | `build_outputs(read, paths)`, `check(read, paths)`. `paths` = every tracked path in the version checked (`git ls-files` for disk and index, `git ls-tree` for a commit, base ∪ overlay keys for `sync`). The changed-files list is used only by the privacy and binary scans. State which `checks` steps use which list. | IR B3, CD M4, ST M1, ST M10 |
| R4 | The order of work can't be followed: step 1 turns on hooks that import modules built in steps 2–5; step 1's test needs `strip.py` (step 5); items 9–11 are in no step; from step 4 on, the generate check fails because no generated files exist; the first push re-checks old commits that have none. | Reorder: 1 `sync/__init__.py` and items 10–11; 2 schemas, files; 3 strip; 4 generate; 5 `checks/`, hooks, hookify rules; 6 settings deny rule, `.gitignore`, CLAUDE.md, `data/manifest.yml` (`[]`), then run `python -m sync.generate` and commit its output (fixed pages, empty listings, placeholder CV, no vault data); then importer, `__main__`, the rest. Absent `data/items.yml` reads as no items, absent `data/cv.yml` as placeholder; the generate check is skipped (with a line) in a version with no `data/ledger.txt` (deleting the ledger is caught by append-only). The line-1073 rule becomes "No data from the vault is committed before…". | IR B4, IR M1, CD B4, ST |
| R5 | CI's `build` job has no checkout (so no project and no history for the last-updated date) and no Python for `checks.postrender`; `deploy` declares no environment. | `build` starts with `actions/checkout` (`fetch-depth: 0`) and `actions/setup-python` 3.13 + `pip install`; `deploy` sets `environment: github-pages` with `id: deployment`. | IR B5, CD M6, ST M16 |
| R6 | Items 27–28 point at `design/home-research-text.md`; the file is `authored/home-research-text.md`. Left there, it is scanned and validated, and after the deny rule Claude can't touch it. | Fix both paths; item 28: deleted by the owner once the text is in `home.md` and `research.md`. | CD B1 |
| R7 | PyYAML reads `confirm: yes` as `True` and `confirm: no` as `False`, so a comparison with the string `"yes"` never matches and `sync` never finishes. | `confirm`: `True` or `"yes"` means yes; `False`, `"no"` or missing means no; `"withdraw"` means withdraw; anything else is invalid. Test unquoted and quoted forms. | IR M4 (raised to Blocker by the orchestrator: verified) |

## Majors

| # | Finding | Proposed fix | Sources |
| :--- | :--- | :--- | :--- |
| R8 | The generated-file header (`<!-- … -->` first) breaks `data/ledger.txt` (every line is read as a URL), may hide `.qmd` front matter from Quarto, and names `generate.py` on files the importer writes. | `.qmd`: `# GENERATED by sync/<module>.py from <sources>. Do not edit.` as the first line inside the front matter. YAML and the ledger: the same `#` line first; ledger readers skip `#` lines. Writer named per module. The manifest header is a constant re-added on every write (`safe_dump` drops comments). | IR M6, CD M1, ST M6 |
| R9 | Path patterns: matching function undefined; `papers\|talks\|posters/*/index.qmd` isn't glob syntax; `fnmatch`'s `*` crosses `/`. | Match with `PurePosixPath(path).full_match(pattern)` (Python 3.13) on repo-relative paths; list `papers/*/index.qmd`, `talks/*/index.qmd`, `posters/*/index.qmd` separately. | IR M7, CD M2, ST M5 |
| R10 | Base refs: `<sha>^` doesn't exist for the root commit; on a manual CI run `github.event.before` is empty and `--base` gets no value; after a force push `merge-base` exits 128. | `--base` defaults to `<sha>^` only if it resolves; an empty or all-zero base means none; any non-zero `merge-base --is-ancestor` exit means skip with a line. CI passes `--base "${{ github.event.before }}"` quoted. | IR M2, CD M5, ST M11 |
| R11 | Pre-push hook: git passes four fields per line (`<local ref> <local sha> <remote ref> <remote sha>`), not two; the hooks are described, not given. | Give both scripts verbatim (shown in the breakdown), with `</dev/null` so `python` doesn't eat the hook's input. | IR M3, CD M7, ST M12 |
| R12 | ID suggestion leaves choices open: the stopword list ("and so on"), what `taken` holds, processing order (two 2025 sample papers both start with "Example"), how the surname is found. | Fixed stopword list; `taken` = manifest IDs of that type + carried-over pending IDs + IDs suggested earlier in the run; new records in export order; surname = first author with its last word (the initials) removed; accents removed with `unicodedata.normalize("NFKD")`. | IR M8, ST M13 |
| R13 | `check` never flags a hand-made file in a generated location (`papers/foo/index.qmd`), which Quarto would still render. | Also list every path that matches a generate pattern but isn't produced ("not produced by generate"); test it. | IR M9 |
| R14 | Display and serialisation are left to the implementer: author joining, missing volume or pages, link labels, `page` marker text, YAML dump options, HTML escaping of meta tags (a title with `"` or `&` breaks `<meta>`), month names, tombstone markup, `field-display-names`. | Exact rules (see the interactive breakdown); meta values through `html.escape(v, quote=True)`; `yaml.safe_dump(…, sort_keys=False, allow_unicode=True, width=1000)`. | IR M10, CD N3, CD N9, ST N11–N13 |
| R15 | No tests for the main guards: `write_outputs` refusing an unlisted path, the readers, `checks/__main__` routing and base handling, `sync/__main__` (hooksPath refusal, pending exit, dry run). "Hook tests cover CI" and "passing and failing test" overclaim. | Add `sync/test_files.py`, `checks/test_main.py`, `sync/test_main.py`; reword coverage as "an accepted and a rejected input per check; a test of the stated outcome per Lifecycle row". | IR M11, CD M9, ST M17, ST M18 |
| R16 | "Today" can't be fixed in tests; a missing export file or an `ExportError` has no stated handling. | `today: datetime.date` parameter on `import_export` and the Crossref parser; missing export → "site-export.yaml: not found", exit 1, nothing written. | IR M14, CD M12 |
| R17 | Venv or not is undecided: `.venv/` is gitignored, but the hooks call a bare `python`; from a shell without the venv active, the hook fails on `import yaml`. | **Owner's choice** (breakdown). | IR M13, CD N12 |
| R18 | "Writes `<path>.tmp` and renames it": `os.rename` fails on Windows when the target exists. | `os.replace`, creating parent folders; `sync-pending.yml` is deleted with `os.remove` outside `write_outputs`. | CD M3, IR nit |
| R19 | The tests need a PDF with text, and pypdf has no text-drawing API. | A small test helper writes a one-line content stream with a Helvetica font using pypdf objects; shared by the binary and strip tests. | CD M8 |
| R20 | `_valid_date` raises `TypeError` on an unquoted date (YAML gives a `date`); `validate_export`'s messages (`items[3].pub_type: …`) don't match the stated error format. | Validators check `isinstance(v, str)` first ("must be a quoted string"); `checks` and `sync` prefix `validate_export` messages with the file name; one error format, used by `privacy` too. | CD M10, CD M11, ST M7 |
| R21 | `generate` pseudocode: rows built in manifest order but said to follow `items.yml`; "missing → error unless withdrawn" leaves a tombstone with no title; `licenses`, `body` undefined. | Rows sorted by position in `data/items.yml`; a missing record is always an error; define `licenses` (Phase 2) and `auth.body`/`auth.files`/`auth.abstract`; "non-empty" = `body.strip() != ""`. | ST M2–M4, CD N11, IR nit |
| R22 | `scan_text`: `paths_only` and "home path, as words" are unclear. | "`paths_only=True` runs only the absolute-path and username patterns"; home path = `str(Path.home())`, case-insensitive, bounded by non-word characters. | ST M9 |
| R23 | `sync/__main__` step 3 nests three branches, and an "Otherwise" is misplaced; `sync`'s own scan doesn't pass the username. | Split into 3a–3c; delete the pending file at the end of step 6 (not with `--dry-run`); step 4 passes the username and home path. | ST M15, IR nit |
| R24 | The importer is said to "write" files, though it returns outputs. | "add … to `outputs`". | ST M14 |
| R25 | Stripping: "clone all pages into a new writer" (`clone_from` copies Info and XMP); a phone headshot loses its orientation. | `PdfWriter()` + `add_page` per page; never `clone_from`, `append` or `merge`; drop page `/Metadata` and `/PieceInfo`; `ImageOps.exif_transpose` before dropping EXIF. | IR nit, CD N4 (raised: privacy) |
| R26 | Phase 2: the abstract-license messages aren't mapped to cases; "`--image-only-ok` given by the owner" claims a control that doesn't exist. | Message per case (absent, not CC BY, request failed); add `--image-only-ok` to the hook-bypass hookify rule. | ST |
| R27 | JSON-LD `affiliation`: three objects or five? | Three `Organization` objects, listed. | ST |
| R28 | E2E 1 runs `sync` in a scratch clone without `core.hooksPath`, so `sync` refuses; E2E 3's `--no-verify` commit is blocked for Claude by the hookify rule. | Set `core.hooksPath` in the scratch clone; the owner runs test 3's commit. | IR nit, ST |

## Nits (one batch)

Wording and precision, all from the three reports:
- "(step 10)" → "(Order of work step 10)";
- name check 2 by its title;
- "ISO dates" → `YYYY-MM-DD`;
- 5 MB = 5 × 1024 × 1024 bytes, and the test uses that size + 1;
- postrender: "exactly one" / "at least one"; `_site/index.html`; "another host" = an absolute `http(s):` or `//` URL whose host isn't `ayeffal.github.io`;
- where the `id` regex lives;
- derived type names the `format` field, and any other value is an error;
- "nothing else apart from the header";
- "wanted" → "required";
- one report list, referenced from three places;
- re-wrap line 1510, and spell out "moves in order";
- "each rule has an accepted and a rejected case";
- Phase 1/2 capitalisation;
- Step 0 #8 as a question;
- `<vault_dir>`;
- "the vault CV PDF";
- "In Spanish" casing;
- "Step 0 #2 fallback";
- date the "`items: []`" remark;
- name the CLAUDE.md section for `VAULT_DIR`;
- say once that `sync` means `python -m sync`;
- calibrate the hookify rule wording;
- "dated as given there";
- "check", not "confirm", in E2E 1;
- leak files staged under `data/` or `authored/`;
- shorten the CI-leak-test history note;
- `export_schema.py`'s "only third-party dependency" comment;
- `withdrawn` written quoted;
- name the Pillow `info` keys and the JPEG comment;
- `kind` values;
- `strip.py` imports `checks.binaries` inside `main()` only;
- the `LICENSE` URL;
- normalise `\r\n` on read in `generate`;
- pin the action tags by name.

## Contested

- **IR M5, "`.gitattributes` is never created"**: it exists already
  (`* text=auto eol=lf`), so the hooks and generated files are LF on
  checkout. Only the read-side `\r\n` normalisation is kept, as a Nit.
- **IR M12, "`staging/` is not gitignored"**: `.gitignore` already has
  `staging/`; item 31 lists only the lines to add.

## Unverified (CD)

- Quarto 1.11.9 and the `quarto-actions/setup` `version` input;
- `-M` on a website render (Step 0 #5), `include-in-header` `text:` and the absolute include (Step 0 #6, #7);
- the pypdf `/ID` question (Step 0 #10);
- whether Claude Code honours `Write(...)` deny rules separately from `Edit(...)`;
- whether `deploy-pages` strictly needs the `github-pages` environment (GitHub's examples always set it).

## Round 2 (the one allowed re-audit, commit `045f388`, lines 1042–2033)

Same three reviewers, fresh contexts, all completed:
- readiness: 0 Blockers, 11 Majors, 7 Nits;
- codebase-details: 0 Blockers, 8 Majors, 11 Nits;
- style: 0 Blockers, 17 Majors, 33 Nits.

Merged: **0 Blockers, 13 Majors (S1–S13), one batch of Nits**.

The codebase reviewer confirmed every claim about existing code. The
orchestrator verified two more:
- `yaml.safe_dump` writes `False` as `false` and `"no"` as `'no'`;
- a PyYAML error message prints the broken source line, title included.

| # | Finding | Proposed fix | Sources |
| :--- | :--- | :--- | :--- |
| S1 | Step 3 (strip) can't pass its tests: they use `check_binary` and `make_pdf` from step 5. | Order: 3 generate, 4 `checks/` and hooks, 5 strip. | IR M1, CD M1, ST M6 |
| S2 | `.venv/` and `__pycache__/` aren't ignored until step 6; `checks` would flag thousands of venv files as "unknown binary", and `git add -A` would commit them. | Step 1 adds `.venv/`, `__pycache__/` (and `*.tmp`) to `.gitignore`. | IR M2, CD M2, CD N5 |
| S3 | Step 6 puts the deny rule before the manifest Claude must create. | Manifest first, then the deny rule. | CD M3 |
| S4 | Tests that make commits say "no git identity is needed"; `git commit` fails on CI without one. | Test commits pass `-c user.name=test -c user.email=test@localhost`. | IR M3, CD M4, ST M10 |
| S5 | A local `quarto render` prints "Last updated local preview", so the post-render check fails in E2E 1 and 4. | E2E renders pass a date with `-M`, as CI does. | IR M4, CD M5 |
| S6 | The readers' return shape is undefined; `disk_reader(root)` contradicts "never a repo root". | Each factory returns `(read, paths)`: `disk_reader()`, `index_reader()`, `commit_reader(sha)`, `overlay_reader(outputs, base)`. | IR M5, CD N2, ST M3 |
| S7 | How `generate` and the importer report errors is undefined; `sync` has no source for "rows, pages, tombstones"; the dry-run counts and the generate write list are missing. | Both collect every error and raise one exception carrying the list; `build_outputs` returns `(outputs, report)`; counts include waiting entries; dry run prints "N items need an ID, N missing from the export". | IR M6, IR M11, ST M15, ST M16 |
| S8 | `sync-pending.yml` can't be written as shown with `safe_dump` (it writes `false`, drops comments). | **Owner's choice** (breakdown). | IR M7, CD M6 |
| S9 | A malformed YAML file (pending file, export, front matter) crashes with a traceback that prints the broken line, which can hold a title (0009). | Every YAML load is wrapped; an error is reported as `<file>[<line>]: not valid YAML`, never with the parser's text. | IR M8 (verified) |
| S10 | `strip_image`: where `kind` comes from and how a PNG with transparency becomes a JPEG are unstated (Pillow raises). | `kind` from `<dest>`'s extension; `convert("RGB")` for JPEG; non-JPEG/PNG sources refused. | IR M9, CD M7 |
| S11 | Embedded files can slip through: `/EmbeddedFiles` lives under `/Root/Names`, and file-attachment annotations survive `add_page`; `mailto:` link targets aren't in the extracted text. | Strip drops file-attachment annotations; the check rejects `/Root/Names/EmbeddedFiles` and attachment annotations, and scans link URIs. | CD M8 |
| S12 | The item page body markup is left to the implementer. | **Owner wording** (breakdown): Markdown layout proposed. | IR M10 |
| S13 | Precision batch: one error-format exception named; `scan_text` gets a `home` parameter; fixed header texts; `checks` step 1 limited to item authored files; the "steps 2 and 3" sentence moved and corrected; preprint vs paper citation rule; a fixed map for `open_copy_kind` labels; key order per file type; "no qualifying title word" gives `""`; the `check_binary` call in the strip test; "Target File N" instead of "item N". | As in ST M1, M2, M4, M7–M9, M11–M14, M17. | ST |

**Nits (one batch):**
- Scanning:
  - exempt matches are replaced by a space, and the scan runs line by line;
  - IPTC data (`photoshop`) is refused in images;
  - all YAML 1.1 true/false words are accepted.
- Git calls:
  - `-z` on git file listings, so non-ASCII names aren't quoted;
  - `git cat-file blob` instead of `git show`.
- Workflow and settings:
  - `concurrency: {group: pages, cancel-in-progress: false}`;
  - deny rules written as `/authored/**` and so on (relative to the settings file; unverified).
- Test helper and E2E:
  - `make_pdf` names its pypdf calls and escapes `(`, `)` and `\`;
  - the owner runs E2E 1's `git config core.hooksPath` step (hookify blocks Claude).
- ID suggestion:
  - title words get the same accent removal;
  - a hyphen in a surname stays a hyphen (`García-López` → `garcia-lopez`).
- Step 0 and edge cases:
  - Step 0 row 2 also tests an empty listing, a row with no `path` and an empty column header;
  - no ancestor test under `--staged`;
  - the command lines refuse to run outside the repo root.
- Fix CLAUDE.md's "step 10" reference (now step 12).
- Style nits from ST:
  - "they" → "the dependencies";
  - name the hooks command;
  - name post-render check 5;
  - JPEG bytes `FF D8 FF`;
  - ledger `#` lines;
  - "exactly one of `path` and `url`";
  - "keyed by uid";
  - verbs in the importer bullets;
  - quoted `checked`;
  - the strip output format follows `<dest>`;
  - drop "also";
  - name the JSON-LD element;
  - the display order vs file key order note;
  - the Step 0 #2 fallback sentence;
  - the item 25 heading;
  - "latest release tag on the day of implementation";
  - drop the repeated coverage sentence;
  - "Static analysis: none added";
  - E2E pass criteria;
  - commit each leak file separately;
  - render before the post-render check in E2E 4;
  - "folder" throughout.

**Declined:** ST N2, dropping the dated "(2026-11-28, Stage 9)" stamps.
They point a reader to the decision that set each rule, and the decision
updates depend on them.

## Owner decisions

Decided one by one, 2026-11-28, and applied to the design the same day.

*   **Accepted as proposed:** R1–R6, R8–R11, R13, R15, R16, R18, R20–R28.
*   **R7:** option A. Keep `yes` / `no` / `withdraw`; `sync` maps PyYAML's
    `True`/`False` back to yes/no.
*   **R12:** accepted, with Spanish common words added to the skip list.
*   **R14:** the rules were accepted, with the owner's own wording:
    *   the page column says "More";
    *   dates are ISO (`2024-12-24`, `2024-12`, `2024`);
    *   the links are labelled "DOI", "Preprint", the open copy by its
        kind ("Accepted manuscript") and "Link", never "Free";
    *   authors appear as in the records.

    The orchestrator chose an empty column header for the "More" column.
*   **R17:** use a project venv. The hooks use `.venv`'s Python when it
    exists, and plain `python` in CI.
*   **R19:** a pypdf test helper (`checks/pdf_fixture.py`), with no new
    dependency.
*   **Nits:** all applied.
*   **Contested (agreed):** IR M5 (`.gitattributes` exists) and IR M12
    (`staging/` is already ignored). Item 31 notes the second.

Round 2, decided one by one, 2026-11-28, and applied the same day:

*   **Accepted as proposed:** S1–S7, S9–S11, S13, all round-2 Nits.
*   **S8:** option A. The pending file is written as text, so it keeps
    `confirm: no`, the header and `# suggested`.
*   **S12:** the proposed Markdown layout for item pages.
*   **Declined:** ST N2 (the date stamps stay).
*   **Orchestrator additions:**
    *   the open copy is shown once if its URL equals `preprint_url`;
    *   a test loads the written pending file back.
*   This was the one re-audit the review allows. No further Stage 9 round
    runs; anything left is an accepted trade-off.

Added by the orchestrator while applying the round-1 fixes:

*   The disk file list includes untracked files (`git ls-files --cached
    --others --exclude-standard`), so a new authored file is seen before
    `git add`.
*   `</dev/null` in the pre-push loop.
