# Stage 8: Intermediate Zoom Out Report

- Target: `design/academic-website.md` at commit `bd07852`, whole file (lines 1–1791)
- Date: 2026-11-28
- Reviewer: egm-zoom-out against `zoom-out-standard`, in a fresh context, with
  `design/zoom_out_report.md` (Stage 5) as the baseline. It completed.
- Goldfish context: `design/concepts_brief.md`, `docs/decisions/0001`–`0010`,
  `design/site-export.sample.yaml`, `sync/export_schema.py`,
  `sync/test_export_schema.py`.

## Summary

No Blocker. One Major, seven Nits, one optional note. The reviewer found that
most Stage 5–7 amendments made the design simpler (hosted files out of the
ledger, no `aliases:`, the pre-push hook, the scoped scan, the reader
function, the CI baseline skip). The new weight is mostly the
`sync-pending.yml` protocol, and Phase 2 detail for parts not yet built.

Each finding below was checked against the document by the orchestrator. The
orchestrator's notes and recommendations are marked **Orchestrator**.

## Findings

### Z1 (Major): the pending-file protocol has rules that protect nothing

Lines 472–489, 670–672, 1210, 1399–1404, 1508–1509. Four parts, which can be
decided separately:

- **Z1a, "export changed" rule** (479–481): "If the export changed since the
  file was written, `sync` keeps the answers for entries that still apply,
  adds new entries unconfirmed, drops the rest and stops." The importer
  (1399–1400) already rebuilds the list from the export every run and carries
  answers over by `uid`, so this is the normal path described as a special
  case; "and stops" would also stop a run where every remaining entry is
  confirmed. Fix: merge into one rule (text under "Proposed text" below).
- **Z1b, "only `id` and `confirm` may change"** (484–485, 1401–1402,
  1508): needs `sync` to compare the file with what it wrote. Other fields
  are display-only; an edited `uid` simply fails to match and its entry comes
  back unconfirmed. Fix: read only `id` and `confirm`, ignore the rest.
  **Orchestrator:** add a header line so the owner knows edits to `title`
  are ignored, since the file is deleted after a full confirmation and such
  an edit would vanish silently.
- **Z1c, check 7** (486, 670–672, 1210): refuses a commit while the pending
  file exists, "so half-confirmed work is not committed". While the file
  exists, `sync` has written nothing, so there is no half-confirmed work to
  commit. The check only blocks unrelated commits (a typo fix while an item
  waits), and it is the only check that reads the disk under `--staged`.
  **Orchestrator:** this line was added by the owner's K4 decision today; it
  is a reversal, not a cleanup.
- **Z1d, "skipped"** (477): "Leaving `confirm: no` is how an entry is
  skipped for now." The next sentence says an unconfirmed entry blocks the
  whole run, CV included. The text contradicts itself. **Orchestrator:** a
  real per-item skip would break the Credible goal ("after each `sync`,
  every item in the export is on the site"), so fix the wording.

Proposed text for lines 472–489:

> *   Each run, `sync` rebuilds the `new` and `missing` lists from the
>     export and reads only `id` and `confirm` from the existing file,
>     matched by `uid`; every other field is for display and is ignored.
>     It finishes only when every `new` entry has `confirm: yes` and a
>     valid, unique `id`, and every `missing` entry has `confirm: withdraw`
>     (`yes` is refused there). It then writes the manifest and deletes the
>     file. Otherwise it rewrites the file and stops, writing nothing else.
> *   Leaving `confirm: no` keeps an entry waiting. While any entry waits,
>     `sync` writes nothing at all, not even the CV or other items.
> *   Before writing the file, `sync` stops with "export looks empty" if the
>     export has no items while the manifest has entries not withdrawn.
> *   Titles appear here so the owner can recognise each item. The file is
>     gitignored, and each title is already in the export or in the
>     committed `data/items.yml`.

Header comment gains: `# Only id and confirm are read; edits elsewhere are ignored.`
If Z1c is accepted: delete check 7, item 7 of `checks/__main__.py`, and the
"Claude's tools / pre-commit hook" mention of it; Alternative J and the risk
rows are unchanged.

### Z2 (Nit): stale step numbers in the first-launch order

Line 761: "Add every public item as a row first (steps 1, 2 and 6 only)".
Since the pending file, a row needs steps 1–3 and 7. Fix: "(steps 1 to 3
and 7 only)".

### Z3 (Nit): "Adding an item" needs up to three `sync` runs

Lines 723–734. The ID is known at step 2, so the authored file could be
written before confirming, and one run would give row and page. Fix: move
steps 4–5 before step 3; drop step 6.
**Orchestrator:** saves one run of a few seconds. Cost: if the owner edits
the suggested `id` after writing `authored/<type>/<old-id>.md`, the file
matches nothing. The design has no check for an authored file with no
manifest entry, so the summary is silently left off (the same happens with
a filename typo today). Recommended instead: keep the steps, and add the
rule "an authored file whose `<type>/<id>` is not in the manifest is an
error" to "What `generate` decides" and file 14.

### Z4 (Nit): the `generate` command line has no caller

Lines 325–326, 1318–1319, 1374–1377, 1783. Line 326 says "CI calls it with
`--check`", but CI runs `python -m checks`, which calls
`generate.check(read)`; `sync` calls `build_outputs` directly. Fix: make
`sync/generate.py` a library only; line 325–326 becomes "`sync` calls it to
write files, and `checks` calls `generate.check(read)` to compare without
writing"; E2E 4 uses `python -m checks`. Optionally drop `checks`'
no-flag disk mode.
**Orchestrator:** the write mode without `--check` is the only way to
regenerate pages without the vault (`sync` refuses to run without
`VAULT_DIR`, line 1431). That matters only on a second machine; the design
assumes one. Keep `checks`' disk mode (a whole-tree check before staging,
a few lines).

### Z5 (Nit): Problem 2 no longer matches the design

Lines 90–91: "**The same records feed the PDF CV.** If the site and the CV
are kept separately, they drift apart." Decision 0008 (line 80) now says a
difference between them "is intended, not drift". Reviewer's fix also
shortens the Credible goal.
**Orchestrator:** rewrite Problem 2 only:
"**The same records feed the PDF CV.** The vault side builds the CV, so the
site must apply the same eligibility rule without copying the CV's item
list (0008)." Leave the Credible goal as approved today.

### Z6 (Nit): Phase 2 keeps gaining detail (Stage 5 A6, partly back)

Lines 521–529, 651–654, 783–785, 838–840, 1451–1468, 1482–1484, 1512–1513.
Fix: move Phase 2 detail into a "Phase 2 notes" subsection or a later
design; drop the 0007 update until Phase 2 is built.
**Orchestrator:** recommend decline. The detail is already labelled
Phase 2 and was approved today (K5, K25); moving it is churn. Dropping the
0007 update would leave 0007 contradicting this design, which K1 asked to
avoid.

### Z7 (Nit): the decision-update list is written twice

Lines 768–799 and 1729–1744 (file 39). Fix: file 39 says only "As listed in
'Decision updates this plan needs'". **Orchestrator:** file 39's 0006 line
also has "the Step 0 results go under 'Tested'", which the main list lacks;
move it there first.

### Z8 (Nit): end-to-end test 1 can't show a page or a tombstone

Lines 1768–1774. The sample export has five items, no authored files and no
withdrawals, so only rows appear. Fix: before rendering, write one
`authored/papers/<id>.md` with a body and run `sync`; then remove that item
from the scratch export, run `sync`, set `confirm: withdraw`, run `sync`
again; confirm rows, a page (before the withdrawal), a tombstone and the
sitemap.

### Optional (no severity): "Last updated" pathspec

Lines 681–685, 1630–1631. Using the last commit's date would be one CI rule
fewer. **Orchestrator:** no action; the owner chose the content-only date
today (K24).

## Owner decisions

Decided one by one, 2026-11-28, and applied to the design the same day:

*   **Z1a, Z1b (with the header line), Z1d:** accepted.
*   **Z1c:** changed to a warning. The pre-commit hook prints that
    `sync-pending.yml` exists and lets the commit through (this changes
    the owner's K4 decision of the same day).
*   **Z2:** accepted.
*   **Z3:** steps kept; added the rule that an authored file whose
    `<type>/<id>` has no manifest entry is an error.
*   **Z4:** the `--check` flag is dropped; `python -m sync.generate` is kept
    to rebuild pages without the vault, and listed in the README. The
    document now writes `generate.check` for the comparison.
*   **Z5:** accepted, with the Credible goal shortened as well.
*   **Z6:** declined.
*   **Z7, Z8:** accepted.
*   **Optional note:** no action.
