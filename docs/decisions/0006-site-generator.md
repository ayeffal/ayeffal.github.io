# 0006. Site generator: Quarto

Status: accepted, 2026-11-21. Updated 2026-11-29 to match the approved design
(`design/academic-website.md`).

## Context

The owner knows Python and R, not Ruby or Go. The site must be rebuildable
anywhere with plain files. A PDF CV tool is still being built and reads the
same registry data. The vault is private, so a script generates item files
locally and they are committed; the generator never reads the vault.

## Decision

- The site is built with **Quarto**, pinned to a specific version (1.11.9,
  corrected 2026-11-25; spike-tested 2026-11-28, see "Tested") in CI and in the repo docs.
- Each item that has a page lives in `<type>/<id>/index.qmd`, which builds
  to `/<type>/<id>/` as required by 0002.
- List pages use Quarto listings from a data file. Rows without a page link
  straight to the publisher or public `url`. Rows with a page link to it.
- A Python script, not Quarto, turns allowlisted data into those files (0003,
  0004). Generation is its own step (`sync/generate.py`) and reads only
  committed files. The generated pages are committed, so the owner sees every
  page before it is pushed; CI regenerates them in memory and compares
  (`generate.check`), so a hand edit fails the build (2026-11-26).
- Deployment uses a GitHub Actions workflow with the pinned Quarto version.
- The PDF CV is not tied to Quarto. It may use Quarto or Typst later and
  reads the same data.

## Alternatives

- Hugo: smaller, one program, and it makes the URLs by default. Rejected
  because the owner would not be able to maintain its Go templates. The
  "CV advantage of one toolchain" lapsed with 0008 (the CV is built on the
  vault side); Quarto stays for maintainability from Python and R and for
  the navbar, theme, listings and sitemap (2026-11-26).
- Jekyll: rejected because it needs Ruby, can't make PDFs, and its
  GitHub-built benefit is lost when the data is generated locally.

## Consequences

- The dependency is large (about 476 MB unpacked) and Quarto changes between
  versions, so the version must be pinned and upgraded deliberately.
- Pages carry Bootstrap and some JavaScript.
- Tested with fake items: URLs of the form `/papers/<id>/`, and one list
  mixing external and internal links. Not tested: PDF output, a CI build, a
  real icon for rows that have pages (a text column worked), and
  long-term maintenance.
- If a limit appears later, the item files and data are plain Markdown and
  YAML, so moving to Hugo means rewriting templates only.

## Tested

Step 0 spike, 2026-11-28: a throwaway project with fake data, Quarto 1.11.9
on Windows (not committed). Numbers are those of `design/academic-website.md`,
Step 0.

- **1, 3, 4, 5, 6, 7 passed as designed.** An explicit `render:` list
  renders only the listed files, and no `.md` from `design/`, `docs/` or
  `authored/` reaches `_site`. Markdown (italics) renders in a listing
  field. `resources:` copies a file. `-M last-updated:...` sets metadata on a
  website render. `include-in-header` text lands in `<head>`. An `include`
  of an `authored/` file works while `authored/` is not rendered.
- **2 passed with one fallback.** A table listing reads `listing.yml` with
  external and internal `path` values and `sort: false` and keeps the file
  order; a row with no `path` is plain text; an empty `listing.yml` renders
  an empty table. An empty `field-display-names` entry shows the raw field
  name, so the single-space fallback is needed (tested: blank header). The
  column headers still render as clickable sort links; this is harmless.
- **8 recorded.** `sitemap.xml` lists `/x/index.html`, not `/x/`. The
  post-render check accepts both.
- **9 failed as designed, fixed another way.** The default theme loads
  nothing from another site, but listing pages load a polyfill (cdnjs) and
  MathJax (jsdelivr). The design's fallback (`theme: none`) would not remove
  them. `format: html: html-math-method: plain` in `_quarto.yml` did: no
  third-party script, style or font request remained. Not tested on a page
  that contains math (none is planned).
- **10 passed.** `strip_pdf` (pypdf 7.2.0) gave byte-identical output across
  repeated runs and fresh processes, with no Info beyond `/Producer`, no XMP,
  no `/ID` and no file-attachment annotations. The input was a small
  generated PDF; repeat it on the first real CV, and on Linux CI.
- **Not tested:** a CI build, the Quarto GitHub Action, byte-identity of
  `generate` across Windows and Linux, PDF output, real data.
