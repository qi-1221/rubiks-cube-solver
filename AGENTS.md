# AGENTS.md

## Commands
- **Sync environment:** `uv sync`
- **Run tests:** `uv run pytest -v`
- **Dataset CLIs:** Located in `src/cube_solver/dataset/` (run via `uv run python -m cube_solver.dataset.<module>`).

## Git
- **No sign-off, no GPG signing:** Commit without `--signoff`, and never pass `-S` or `--gpg-sign`. Do not write `Signed-off-by:` trailers.

## Package & Dependency Rules
- **`cube_solver` lazy imports:** Module scope inside `src/cube_solver/` may import **only** the Python standard library and sibling modules in `cube_solver`. Import third-party libraries inside function bodies so `uv run pytest` passes on a base `uv sync`.
- **Future `vision` package:** Preprocessing and CV extraction will live in a top-level `vision/` package outside `cube_solver`, using standard top-level `numpy`, `cv2`, and `scipy` imports.
- **OpenCV distribution:** Always use `opencv-python` (never `opencv-python-headless`) so `cv2.imshow` and `cv2.waitKey` remain available for interactive debugging.
- **Conventions:** Use `from __future__ import annotations`, full type annotations, `pathlib.Path`, and constants/enums from `cube_solver.config`.

## Cube & Image Invariants
- **Kociemba order:** `U, R, F, D, L, B` (indices `0–8`, `9–17`, `18–26`, `27–35`, `36–44`, `45–53`); centers at `[4, 13, 22, 31, 40, 49]`.
- **Reference orientation:** `U` = white, `R` = red, `F` = green, `D` = yellow, `L` = orange, `B` = blue.
- **EXIF orientation:** JPEGs in `data/raw/` use EXIF orientation tags for rotation; `cv2.imread` applies them automatically, while any `PIL.Image` code must call `ImageOps.exif_transpose()`.

## Data & ML Guardrails
- **Protect raw photos:** Keep ingested JPEGs in `data/raw/<state_id>/` as canonical `1_U.jpg`–`6_B.jpg`. Replacing them is allowed only through the ingest workflow for a valid same-state re-upload, and `photo_sha`/metadata must be updated.
- **Preserve label history:** Do not casually overwrite `state_id` rows in `data/labels.csv`. Use `Status.DISCARDED` or `Status.NEEDS_REVIEW` when a state is bad; use ingest/enter_state workflows for intentional updates.
- **Zero data leakage:** When splitting or cross-validating, split by `state_id` (for example `GroupKFold`), never by individual sticker patch.
- **Never commit raw data:** Keep `data/inbox/`, `data/raw/`, `data/qa/`, and future `data/vision/` artifacts gitignored.