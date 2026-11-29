# ayeffal.github.io — academic website

GitHub Pages user site. The private notes vault (attached via .claude/settings.local.json) is the source of truth.

## Goals

- A findable, credible academic home.
- Registry notes in the vault are the single source of truth for both the site and the PDF CV.
- Zero cost and no lock-in: plain files, rebuildable anywhere.
- Private by construction.
- Adding an item takes under 10 minutes.

## Non-goals (for now)

Blog, analytics, trackers, comments, forms, custom domain.

## Rules

- Make the smallest change that fully solves the task.
- No unrequested features, abstractions or dependencies.
- End each reply with what you skipped or didn't verify.
- Never write `authored/**`, `data/manifest.yml` or `sync-pending.yml`; propose
  text in chat.
- Never edit generated files. New IDs and withdrawals are confirmed only by the
  owner, in `sync-pending.yml`.
- Before any commit or push, run `git remote get-url origin`. If it isn't
  `https://github.com/ayeffal/ayeffal.github.io.git`, stop and tell me.

## Setup

- The vault is the `Vault` folder in the home folder, on every device; `sync`
  uses it unless `VAULT_DIR` is set (a different location goes in
  CLAUDE.local.md).
- Run `sync` with `.venv` active.

## Privacy

- The vault is READ-ONLY (also enforced by a deny rule in `.claude/settings.local.json`).
- No absolute paths, usernames or machine-specific details in tracked files; those belong in CLAUDE.local.md or .claude/settings.local.json.
- Never copy anything from the vault into this repo except fields on an explicit public allowlist (to be defined in the design).
- Never commit DNI/CUIL, addresses, phone numbers, scores, amounts or raw notes.

## Decisions

Record each decision that is hard to reverse in `docs/decisions/` as a short numbered file (e.g. `0001-name.md`) with: context, decision, alternatives, consequences.

## EGM

EGM artifact directory: design/

## Where things stand (update when it changes)

- Build phase (since 2026-11-29). Decisions 0001-0010 are in `docs/decisions/` (0002, 0003, 0004, 0006, 0007 and 0009 updated 2026-11-29); the design is `design/academic-website.md`.
- The vault agent has answered: consent lives in the vault, records are keyed by `uid`, export schema version 1 (`design/reply-from-vault-agent.md`, `design/reply-2-from-vault-agent.md`). The input schema and tests are in `sync/`. Decisions 0002, 0003, 0004, 0008 and 0009 are updated.
- Design approved on 2026-11-25: `design/academic-website.md` (final;
  `design/design_draft.md` is the working copy it was saved from). Summaries
  are written site-side, `sync` generates committed pages, one writer per
  file. Updates to 0004, 0006 and 0009 are step 12 of its Order of work.
- EGM review in progress (interactive, all rubrics). Stage 5 done
  (`design/zoom_out_report.md`); its findings were applied to the design on
  2026-11-26 (pre-push hook, ledger holds page URLs only, no `aliases:`,
  Phase 2 for CC BY abstracts and hosted files). Stage 6 done
  (`design/comprehension_report.md`), all findings applied; C2 changed the
  design on 2026-11-27: `sync` suggests each ID and writes the manifest
  after the owner confirms. Stage 7 done (`design/critic_report.md`); its
  fixes were decided interactively and applied on 2026-11-28 (decisions at
  the top of `design/goldfish_review_report.md`). K4 changed the design:
  `sync` never prompts; new IDs and withdrawals are confirmed by the owner
  in a gitignored `sync-pending.yml`. K2b answered 2026-11-28
  (`design/reply-4-from-vault-agent.md`, revised): site consent governs the
  site only; CV and site share the eligibility rule, neither item set
  contains the other. Applied to the Credible goal and 0008. Stage 8 done
  (`design/intermediate_zoom_out_report.md`); decided one by one and
  applied 2026-11-28 (pending-file rules simplified, the pending-file
  check only warns, authored files must match an item, `sync.generate`
  kept for rebuilding without the vault). Stage 9 done
  (`design/implementation_readiness_report.md`); decided one by one and
  applied 2026-11-28 (order of work rebuilt, venv chosen, hooks written
  out, owner's display wording: "More", ISO dates, no "Free"). The one
  allowed Stage 9 re-audit ran the same day (0 Blockers); its fixes are
  applied (round 2 in the report). The EGM review is complete. Step 0
  (Quarto spike) done 2026-11-28, results in 0006 "Tested".
- Order of work steps 0-12 are done and committed (Phase 1 only; Phase 2 is
  not built). The CI workflow, the hooks' pre-push side and a real CV have
  not run yet. Next: step 13, the first real `sync` and the first push. Open
  before it: `authored/home.md` and `authored/research.md` (owner; the build
  fails without them), the repo's Pages source set to "GitHub Actions"
  (owner), and the two confirmed paper IDs (`data/manifest.yml`, `items.yml`
  and `papers/listing.yml` are written but not committed; a commit makes the
  IDs permanent once pushed).

## Pending setup (remind me; remove each line once done)

- AFTER the site scaffold exists (it does now, since step 8): run
  claude-code-setup once.
- LATER, after adding a few items by hand: use skill-creator for an
  "add item → regenerate → review → push" skill.

At the start of each session, if a trigger above has been met, tell me before
doing anything else.
