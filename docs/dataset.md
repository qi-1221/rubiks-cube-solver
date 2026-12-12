# Dataset guide

How to label a scrambled cube, add its photos and include it in the evaluation. Follow [Photographing a cube](../README.md#photographing-a-cube) when you shoot.

Labels live in `data/labels.csv`, which is tracked in git. Photos are not tracked.

## Add a cube

The examples use `s059`, the next free id. Check `data/labels.csv` and use the next unused id for yours.

### 1. Record the label

Do this before you shoot. Start from a solved cube and apply the recorded scramble.

```bash
# Paste a scramble
uv run python -m cube_solver.dataset.enter_state s059 --scramble "R U R' U'" --source cstimer --session 2026-12-12-a --lighting daylight_window

# Or generate one
uv run python -m cube_solver.dataset.enter_state s059 --moves 20 --session 2026-12-12-a --lighting daylight_window
```

The 54-sticker label is computed from the scramble, never read from a photo. The command refuses to change the label of an existing id. Add `--dry-run` to preview without writing.

Lighting values: `daylight_window`, `warm_lamp`, `cool_overhead`, `dim_shadow`, `stress_glare`.

### 2. Ingest the photos

Put the six JPEGs in `data/inbox/s059/`, then:

```bash
uv run python -m cube_solver.dataset.ingest 2026-12-12-a --dry-run
uv run python -m cube_solver.dataset.ingest 2026-12-12-a --confirm
```

Ingest picks up the session's cubes that are still waiting for photos. It orders photos by capture time, copies them to `data/raw/`, and records their hash and metadata. It does not look at the pixels, so compare the dry-run mapping with your photos before you confirm.

You can also put a whole session in `data/inbox/<session-id>/`. Photos are then grouped by capture time, so one missing photo can shift every group after it. Use `--state-ids s059,s060` to set the ids in capture order.

### 3. Assign a split

Add the id to `TUNING` or `HOLDOUT` in `vision/splits.py`. `evaluate.py` refuses to run while an ingested cube has no split. Split by cube, never by photo or sticker.

Changing a split or its photos changes the results, so it needs a new frozen evaluation. The published numbers belong to the `v1.1-eval` tag.

## Replace photos

Put the new set in `data/inbox/<state-id>/` and name the id explicitly. Without `--state-ids`, ingest skips cubes that already have photos.

```bash
uv run python -m cube_solver.dataset.ingest <session-id> --state-ids s059 --dry-run
uv run python -m cube_solver.dataset.ingest <session-id> --state-ids s059 --confirm
```

This overwrites the photos in `data/raw/` and updates their metadata, including the session id. The scramble and label stay the same.

## Sticker numbering

A state is 54 letters in Kociemba order: faces `U R F D L B`, nine stickers each, left to right and top to bottom. Each letter names the face whose center has that color.

```
              ┌───────────┐
              │ U1  U2  U3│
              │ U4  U5  U6│
              │ U7  U8  U9│
  ┌───────────┼───────────┼───────────┬───────────┐
  │ L1  L2  L3│ F1  F2  F3│ R1  R2  R3│ B1  B2  B3│
  │ L4  L5  L6│ F4  F5  F6│ R4  R5  R6│ B4  B5  B6│
  │ L7  L8  L9│ F7  F8  F9│ R7  R8  R9│ B7  B8  B9│
  └───────────┼───────────┼───────────┴───────────┘
              │ D1  D2  D3│
              │ D4  D5  D6│
              │ D7  D8  D9│
              └───────────┘
```

Read `B` as seen from behind the cube, with white on top.

## Files

| Path | Contents | In git |
|---|---|---|
| `data/labels.csv` | One row per cube: scramble, label, conditions, photo hash, capture time and status | yes |
| `data/inbox/` | Photos waiting for ingest | no |
| `data/raw/<state-id>/` | `1_U.jpg`, `2_R.jpg`, `3_F.jpg`, `4_D.jpg`, `5_L.jpg`, `6_B.jpg` | no |
| `data/vision/<state-id>/` | Debug output from `run_vision.py` | no |
| `data/qa/eval.json` | Machine-readable evaluation output | no |

The `rotation_ok` column is unused. Leave it blank.
