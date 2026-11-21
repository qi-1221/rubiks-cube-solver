# AGENTS.md

Photo dataset upload toolchain for a Rubik's cube solver. This repository
records states and labels, orders inbox photos, copies them under canonical
names and hashes them. It does not read pixels. Face extraction, validation and
`net.png` generation belong to the owner and live outside this repository.

**Read `README.md` §Conventions before touching anything cube-related.** Sticker
numbering, the per-face capture orientation and the colour scheme are defined
there and are requirements, not suggestions. Don't restate them in code comments.

## Commands

```bash
uv sync                                                  # needs MSVC C++ Build Tools on Windows for kociemba
uv run pytest -q                                         # full suite
uv run pytest -q tests/test_cube.py                      # one file
uv run pytest -q tests/test_cube.py::test_name           # one test
uv run python -m cube_solver.dataset.<script> --help     # plan_dataset, enter_state or ingest
uv build                                                 # must stay working
```

Always `uv run`; never bare `python`/`pytest`.

There is **no linter, formatter, typechecker, pre-commit hook or CI** configured.
Don't invent `ruff`/`mypy`/`black` invocations or assume a workflow file exists.

A clean tree has no skipped tests. Don't add `pytest.mark.skip` to avoid a
failure; the upload acceptance tests are the contract.

## Layout

| Path | What it is |
|---|---|
| `src/cube_solver/cube.py` | Virtual cube. 18 move tables over 54-char `URFDLB` facelet strings. Verified against an independent geometric model and the solver — treat it as the reference implementation. |
| `src/cube_solver/config.py` | Single source of truth: paths, plan size, CSV column tuples, `StrEnum`s. |
| `src/cube_solver/dataio.py` | Atomic CSV upsert; EXIF-over-mtime photo ordering, gap grouping, hashing and non-overwriting copies. |
| `src/cube_solver/dataset/plan_dataset.py` | Reads the frozen plan; recreating it requires `--force` and breaks the split. |
| `src/cube_solver/dataset/enter_state.py` | Records the scramble-derived label and the two physical check results. |
| `src/cube_solver/dataset/ingest.py` | Maps inbox photos to states, dry-runs the mapping, copies and hashes them. |
| `tests/test_imports.py` | Enforces the package-wide rules below, by walking every module. |

## Rules an agent will otherwise break

- **Ground truth is `cube.apply_moves(cube.SOLVED, scramble)`.** Never derive a
  label from a photo, from a rendered net, or by hand. Predicted values must
  never be written into a label column.
- **Module scope imports only the standard library and `cube_solver`.** Pillow,
  the only third-party import used by the package, goes *inside* the function
  that reads EXIF. A top-level third-party import fails `tests/test_imports.py`.
- **Dataset CLIs are `main() = run(parse_args(argv))`.** Keep `parse_args` real
  so `--help` stays the contract. `run()` may raise.
- **`cube.py` conventions:** permutations are gather-style
  (`new_state[i] = old_state[perm[i]]`); `compose_perms(a, b)` applies `a` then
  `b`, the *reverse* of mathematical composition; `random_scramble` takes an
  `rng` so failures are reproducible.
- **`kociemba` is a slow oracle**, ~18 ms per solve (99% of suite runtime), and
  raises `ValueError("Error. Probably cubestring is invalid")` for an illegal
  cube. Catch and reword that rather than letting it reach the user.
- **`src/cube_solver/__init__.py` must exist** — the `uv_build` backend fails
  without it.

## Scope boundaries

Only the upload chain is implemented here: frozen plan, state entry, pending
states, inbox mapping, bulk fallback, canonical photo names, dry run, copy,
hash and label metadata. Do not add CV modules, patch extraction, terminal or
image net rendering, or a `net.png` step. The owner validates photos with
external tools and generates nets elsewhere.

`rotation_ok` is a schema column only; no code here sets it.

## Data files

`data/plan.csv` was written **once** by `plan_dataset` and committed; the split
is frozen, so never regenerate it. `data/plan.csv` and `data/labels.csv` are
tracked. `data/raw/` and `data/inbox/` are gitignored — photos never enter git.
Any `net.png` the owner generates stays outside git too.

## Windows / PowerShell gotchas (hit repeatedly)

- Multi-line `python -c "..."` gets mangled by PowerShell quoting. Write a
  scratch `.py` in the temp directory and run that instead.
- **Never rewrite a file with `Get-Content -Raw | Set-Content`.** PowerShell 5.1
  writes ANSI, which turns the UTF-8 em dashes in these docstrings into
  mojibake. Use an editor tool, or `Set-Content -Encoding utf8`.
- `uv` logs to stderr, so `uv run ... 2>&1 | Select-Object` shows a non-zero
  exit code even on success. Read the output line, not the exit code.

## Git

- Subjects are plain imperative, no `feat:`/`fix:` prefixes and no scope:
  `Add photo ingest script`, `Test virtual cube`. Bodies are multi-paragraph,
  passed with repeated `-m`.
- One file or one idea per commit.
- `main` tracks `origin/main`. Rewriting pushed history needs the owner's
  approval, a local backup tag, and a `git push --force-with-lease origin main`.
