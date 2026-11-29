# 0004. Data schema and public allowlist

Status: accepted, 2026-11-21 (see Open points). Updated 2026-11-29 to match
the approved design (`design/academic-website.md`).

## Context

The vault is the source of truth but is read-only, private and still
changing in structure. Only fields on an explicit public allowlist may be
copied into this repo (CLAUDE.md, Privacy). Pages for papers, talks and posters need more
than a citation.

## Decision

Three layers, each with its own home:

1. **Bibliographic fields, copied from the vault** through its export
   (0008). Only these may be copied:
   - all item types: `uid`, `type` (`publication` or `communication`; it
     decides which of the fields below are allowed), `title`, `date`,
     `date_precision`, `authors`
   - papers: `pub_type`, `article_kind`, `pub_status`, `venue`, `doi`,
     `volume`, `pages`, `preprint_url`, `open_copy_url`, `open_copy_kind`
     (`open_copy_url` is an external link to a free copy, never a hosted
     file; it is shown next to the journal citation, not instead of it)
   - talks and posters: `meeting`, `format`, `abstract_published_in`, `url`
     (the vault's `url` field already means "public page of the abstract or
     programme")
2. **Authored text, written in this repo**, one short file per item:
   an abstract or short summary in the owner's own words. This text is not
   copied from the vault. Optional (changed 2026-11-24): an item may have
   none. For a paper published under CC BY, the file may instead or also
   hold the paper's real abstract, copied by the owner from the publisher,
   with its license and source recorded next to it (0007). The license
   record (`url`, `doi`, `checked` date) does not live in the owner's file
   (changed 2026-11-27): it is in `data/abstract-licenses.yml`, keyed by
   `<type>/<id>` and written only by the check described in 0007, so no
   program ever writes into a file the owner wrote. Phase 2: until the first
   item needs it, an `abstract` key is rejected.
3. **Site-only fields, in this repo**: `id` (0003, in `data/manifest.yml`),
   and in the authored file's front matter `related` (links to other items,
   as `<type>/<id>`) and `files` entries (`url`, `label`, `rights`; a hosted
   `path` is Phase 2). Any other front matter key is an error.

Never copied: `evidence`, `topics`, `requirements`, `requirement_status`,
`author_position`, `venue_scope`, `issn`, `site`, `site_consent`,
`preprint_date`, inline comments in the front matter, and note bodies.

Visibility: an item is public only when two things hold: the owner has set
consent on the vault note (so the vault's export contains it, 0008), and the
manifest has an entry for it (0003), which `sync` adds only after the owner
confirms the ID in `sync-pending.yml` (2026-11-27). A vault `pub_status` of `published` never
makes an item public by itself. Unpublished manuscripts follow 0002. Changed
2026-11-21: the site no longer has its own `public` flag.

Files:
- Small final-form files (poster PDFs, slides, a paper PDF the owner has the
  right to share) may live in the repo, a few MB each, with PDF metadata
  stripped before commit.
- Large files and recordings are external links, on a service with permanent
  URLs.
- Nothing is added to the repo until the owner names it explicitly. Git
  history keeps deleted files, so an upload cannot be fully undone.
- Paper PDFs need a rights check per item. Poster and slide files need
  co-author consent. License terms are set in 0007.

## Alternatives

- Copy all vault fields and filter at render time: rejected, because the
  repo history would then hold private data.
- Use vault `pub_status` as the visibility switch: rejected, because it
  cannot express "published but not approved for the site".
- Link every file to personal cloud storage: rejected, because links break
  and the permanence goal fails. Allowed only for large files.
- Copy publisher abstracts: not the default, because rights differ by
  publisher. A summary in the owner's words avoids the question. Allowed
  only for CC BY papers (2026-11-24).

## Consequences

- An item with a page usually needs a manual authored text file, which adds
  to the under-10-minutes goal. An item without one is still a list row.
- Changing the allowlist later is easy to widen and slow to narrow, because
  data already committed stays in history.
- The fields not on this list are rejected by the schemas
  (`sync/export_schema.py`, `sync/schemas.py`), run by `checks` in the hooks
  and in CI. The hookify rules hold no privacy patterns (2026-11-26).

## Confirmed 2026-11-21

- Author names appear as the vault stores them (surname and initials).
- Papers point to the publisher's version through the DOI. A hosted PDF is
  optional, shown only as a small link or icon, and only when the owner has
  the right to share it. For other papers, readers can ask the owner.

## Open points

- Resolved 2026-11-24: `author_position` does not appear on pages. It stays
  under "Never copied", and the export does not carry it.
