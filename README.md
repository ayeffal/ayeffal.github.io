# ayeffal.github.io

The academic website of Abraham Yeffal, published at <https://ayeffal.github.io/>.

It is a [Quarto](https://quarto.org/) site on GitHub Pages. The lists of papers,
talks and posters come from a private notes vault through a small Python
tool, `sync`. The vault itself is never in this repository: only the fields
on a fixed public list are copied, and checks run before every commit and
push, and again in CI.

The full design is in [`design/academic-website.md`](design/academic-website.md).
Decisions that are hard to reverse are in [`docs/decisions/`](docs/decisions/).

## Setup from a fresh clone

1. Python 3.13. Create a virtual environment and install the pinned
   dependencies:

   ```
   python -m venv .venv
   pip install -r requirements.txt
   ```

   Run the second command with the environment active. The git hooks find
   `.venv` on their own.
2. [Quarto](https://quarto.org/docs/get-started/) 1.11.9.
3. Turn on the git hooks, once per clone:

   ```
   git config core.hooksPath .githooks
   ```

4. The vault is the `Vault` folder in your home folder. If it is somewhere
   else, set the `VAULT_DIR` environment variable to its location.

## Commands

Run each as `python -m <name>` from the repository root, with the virtual
environment active.

| Command | What it does |
| :--- | :--- |
| `sync` | Imports the vault export, then regenerates the site files. Stops at `sync-pending.yml` while new IDs or withdrawals wait for confirmation. |
| `sync --dry-run` | The same, writing nothing. |
| `sync.generate` | Rebuilds the generated pages, listings and ledger without the vault. |
| `sync.strip <src> <dest>` | Strips metadata from the headshot: `<src>` is a copy under `staging/`, `<dest>` is `images/headshot.jpg`. |
| `checks` | Runs the privacy, schema and consistency checks on the working tree. |
| `unittest discover -t . -s sync` | Runs the tests (the same with `-s checks`). |

To preview the site, run `quarto preview`. It needs `authored/home.md` and
`authored/research.md`.

## Adding an item

1. In the vault: mark the item public and run the vault-side export.
2. Run `sync`. It stops and writes the new item's title and a suggested ID to
   `sync-pending.yml`.
3. Open `sync-pending.yml`, check or change the `id`, set `confirm: yes`, and
   run `sync` again. The item gets a row and the pending file is deleted.
4. Optional: write `authored/<type>/<id>.md` with a summary.
5. If you did step 4, run `sync` again so the item gets its page.
6. Commit (the pre-commit hook runs the checks) and push (the pre-push hook
   checks again, and CI deploys).

A page address becomes permanent once its commit is pushed.

## Who writes what

| File | Written by |
| :--- | :--- |
| `authored/**` | the owner |
| `data/manifest.yml` | `sync`, only after the owner confirms in `sync-pending.yml` |
| `data/items.yml`, `data/cv.yml`, `cv/cv-public.pdf` | `sync` |
| generated pages, `listing.yml`, `data/ledger.txt` | `sync.generate` |
| shells, `_quarto.yml`, code, workflow | the owner, with Claude's help |

The full table and the reasons are in the design.

## Licenses

Code: MIT (`LICENSE`). The owner's text: CC BY 4.0 (`LICENSE-CONTENT.md`).
