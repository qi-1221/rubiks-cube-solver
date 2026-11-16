# AGENTS.md

Photo-based Rubik's cube solver: OpenCV colour extraction → constrained colour
classification → Kociemba solve. Personal project; the emphasis is measured
robustness, not a demo.

**Read `README.md` §Conventions before touching anything cube-related.** Sticker
numbering, the per-face capture orientation and the colour scheme are defined
there and are requirements, not suggestions. Don't restate them in code comments.

## Commands

```bash
uv sync                                                  # needs MSVC C++ Build Tools on Windows for kociemba
uv run pytest -q                                         # full suite
uv run pytest -q tests/test_cube.py                      # one file
uv run pytest -q tests/test_cube.py::test_name           # one test
uv run python -m cube_solver.dataset.<script> --help     # any dataset CLI
uv build                                                 # must stay working
```

Always `uv run`; never bare `python`/`pytest`.

There is **no linter, formatter, typechecker, pre-commit hook or CI** configured.
Don't invent `ruff`/`mypy`/`black` invocations or assume a workflow file exists.

A clean tree reports roughly **150 passed and 80+ skipped**. The skips are
deliberate (see below), not a broken suite — don't "fix" them.

## Layout

| Path | What it is |
|---|---|
| `src/cube_solver/cube.py` | Virtual cube. 18 move tables over 54-char `URFDLB` facelet strings. Verified against an independent geometric model and the solver — treat it as the reference implementation. |
| `src/cube_solver/config.py` | Single source of truth: paths, plan size, CSV column tuples, `StrEnum`s. |
| `src/cube_solver/dataio.py` | Atomic CSV upsert; EXIF-over-mtime photo ordering and gap grouping. |
| `src/cube_solver/terminal_net.py` | ANSI unfolded net for the pre-capture check. |
| `src/cube_solver/dataset/` | The dataset collection pipeline; every module is a `python -m` entry point. |
| `tests/test_imports.py` | Enforces the package-wide rules below, by walking every module. |

## Rules an agent will otherwise break

- **Ground truth is `cube.apply_moves(cube.SOLVED, scramble)`.** Never derive a
  label from a photo, from a solver's rendered net, or by hand. Predicted
  values must never be written into a label column.
- **Module scope imports only the standard library and `cube_solver`.** Pillow,
  OpenCV and NumPy imports go *inside* function bodies. A top-level `import cv2`
  fails `tests/test_imports.py` by name.
- **Dataset CLIs are `main() = run(parse_args(argv))`.** Keep `parse_args` real
  so `--help` works before the body is written. `run()` may raise.
- **`cube.py` conventions:** permutations are gather-style
  (`new_state[i] = old_state[perm[i]]`); `compose_perms(a, b)` applies `a` then
  `b`, the *reverse* of mathematical composition; `random_scramble` takes an
  `rng` so failures are reproducible.
- **`kociemba` is a slow oracle**, ~18 ms per solve (99% of suite runtime), and
  raises `ValueError("Error. Probably cubestring is invalid")` for an illegal
  cube. Catch and reword that rather than letting it reach the user.
- **`src/cube_solver/__init__.py` must exist** — the `uv_build` backend fails
  without it.

## The dataset pipeline is deliberately unimplemented

Every function in `src/cube_solver/config.py`'s helpers and in
`src/cube_solver/dataset/*` raises `NotImplementedError`; only `--help` works.
Each test module opens with `pytestmark = pytest.mark.skip(...)`.

The owner is implementing these. Don't fill in bodies unless asked. When one is
implemented, delete that module's `pytestmark` line and make its tests pass —
they are the acceptance criteria, not placeholders.

Implementation order differs from the file order: `ingest` calls
`check_dataset` and `render_state`, so those come first.

## Data files

`data/plan.csv` will be written **once** by `plan_dataset` and committed; the
split is then frozen, so never regenerate it. `data/plan.csv` and
`data/labels.csv` are tracked. `data/raw/`, `data/inbox/`, `data/qa/`,
`data/debug/` and the derived `data/patches.csv` are gitignored — photos and
generated images never enter git.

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
- `main` tracks `origin/main`; don't rewrite pushed history.
