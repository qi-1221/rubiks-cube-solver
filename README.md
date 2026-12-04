# Rubik's Cube photo dataset

You record cube states and collect six-photo sets for a Rubik's cube solver. The tools order inbox photos by capture time, copy them into `data/raw`, hash them, and update `data/labels.csv`.

You compute each 54-sticker label with `cube.apply_moves(cube.SOLVED, scramble)`. You validate photos, extract faces, and generate `net.png` with your own tools.

Photos are uploaded as-is. If you upload valid photos again for the same state, ingest replaces the canonical photos and updates photo metadata and conditions.

## Results

Tag `v1.1-eval` holds the current frozen results. It supersedes `v1.0-eval` after the `s057` U photo orientation correction. `RESULTS.md` contains the full report. Run `uv run python evaluate.py` to regenerate it from `data/raw/`.

| split | method | stickers | faces | exact states | 95% CI stickers |
| --- | --- | ---: | ---: | ---: | ---: |
| holdout (38 states) | detector | 1983/2052 (96.6%) | 199/228 (87.3%) | 28/38 (73.7%) | 94.1 to 98.7 |
| holdout (38 states) | fixed crop | 1458/2052 (71.1%) | 72/228 (31.6%) | 5/38 (13.2%) | 64.1 to 77.9 |
| tuning (20 states) | detector | 1052/1080 (97.4%) | 114/120 (95.0%) | 19/20 (95.0%) | 92.2 to 100.0 |
| tuning (20 states) | fixed crop | 920/1080 (85.2%) | 77/120 (64.2%) | 9/20 (45.0%) | 75.8 to 93.3 |

The headline is pooled holdout sticker accuracy: 1983/2052, 96.6%, 95% CI 94.1 to 98.7. The interval resamples states with 10,000 draws and seed 0. Sticker scores from one state stay together in each draw. A failed face scores zero stickers and stays in the denominator.

| holdout lighting | states | stickers | exact states | failed faces |
| --- | ---: | ---: | ---: | ---: |
| `daylight_window` | 25 | 1306/1350 (96.7%) | 19/25 (76.0%) | 1 |
| `dim_shadow` | 6 | 311/324 (96.0%) | 5/6 (83.3%) | 0 |
| `stress_glare` | 6 | 312/324 (96.3%) | 3/6 (50.0%) | 0 |
| `warm_lamp` | 1 | 54/54 (100.0%) | 1/1 (100.0%) | 0 |

The pooling rule is fixed. The holdout is one result. Conditions give context and do not become separate headline numbers.

## Failure gallery

The current holdout has 29 faces below 9/9 across 10 states. The corrected `s057` U photo is exact and no longer appears. These strings use Kociemba order. `got` is the classifier output. `detection failed` means no face sample was available, which still scores 0/9.

| state | lighting | face | score | got | expected |
| --- | --- | --- | ---: | --- | --- |
| `s038` | `daylight_window` | `F` | 0/9 | `detection failed` | `BRDBFLFBR` |
| `s053` | `dim_shadow` | `U` | 3/9 | `DUFLUDLUU` | `UDULUFLDD` |
| `s036` | `daylight_window` | `U` | 4/9 | `UUBLURUDL` | `LDBUURLDU` |
| `s037` | `daylight_window` | `U` | 4/9 | `LFUUUUUBB` | `ULFUUBUUB` |
| `s042` | `daylight_window` | `D` | 4/9 | `FBDUDFRLD` | `FFBUDDRRL` |
| `s038` | `daylight_window` | `B` | 6/9 | `UUUBBDUUU` | `BRBBBDUUU` |
| `s038` | `daylight_window` | `R` | 6/9 | `DDLDRDDDR` | `FDLFRDDFR` |
| `s046` | `daylight_window` | `U` | 6/9 | `DDRLUBDUU` | `FFRBUBDUU` |
| `s053` | `dim_shadow` | `L` | 6/9 | `BUUFLRDBD` | `BDDFLRUBD` |
| `s038` | `daylight_window` | `U` | 7/9 | `DUDDUDLDL` | `DUDFUFLDL` |

Run `uv run python evaluate.py` to print both confusion matrices and the worst 20 faces. `data/qa/eval.json` holds the machine-readable output and stays gitignored.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
git clone https://github.com/qi-1221/rubiks-cube-solver.git
cd rubiks-cube-solver
uv sync
uv run pytest
```

On Windows, install the Microsoft C++ Build Tools ("Desktop development with C++" workload) before `uv sync`. `kociemba` compiles a C extension.

## Upload workflow

Run each command with `uv run`. Git ignores photos. The CSVs stay in git.

```bash
# Record the label before you shoot. Paste a scramble or generate one.
uv run python -m cube_solver.dataset.enter_state s001 --scramble "R U R' U'" --source cstimer --session 2026-11-20-a
uv run python -m cube_solver.dataset.enter_state s002 --moves 20 --session 2026-11-20-a

# Copy six JPEGs for each state into data/inbox/<state-id>/.
# Ingest uses capture time to order the six photos.

# Print the mapping. Leave files untouched.
uv run python -m cube_solver.dataset.ingest 2026-11-20-a --dry-run

# Copy the photos into data/raw/<state-id>/ and set status=ingested.
uv run python -m cube_solver.dataset.ingest 2026-11-20-a --confirm


```

Use one folder per state. You use the folder name as the state id. You can also dump photos into `data/inbox/<session_id>/` and pass `--state-ids` in capture order. In a bulk dump, one missing photo shifts the groups that follow. Read the dry-run mapping against the photos on your phone before you confirm.

Ingest checks the photo count and label before it copies files. For a valid same-state re-upload, it replaces canonical photos and updates photo metadata and any provided conditions. It leaves scramble and sticker labels unchanged. Leave `rotation_ok` blank; this toolchain has no step that sets it.

You validate photos outside this repo. Generate `net.png` with your own tools. The upload commands do not write or require that file.

## Conventions

A 54-character string uses `U R F D L B`, nine stickers per face, in that face order. Use the center sticker of each face to define its letter.

If you read a face in the wrong orientation or order, the string looks valid. Follow the rules below.

### Sticker numbering

Read stickers row-major, left to right and top to bottom, in Kociemba's facelet order, `U R F D L B`. That order differs from the faces you see from one corner of the cube:

```
             ┌───────────┐
             │ U1  U2  U3│
             │ U4  U5  U6│
             │ U7  U8  U9│
┌───────────┬───────────┬───────────┬───────────┐
│ L1  L2  L3│ F1  F2  F3│ R1  R2  R3│ B1  B2  B3│
│ L4  L5  L6│ F4  F5  F6│ R4  R5  R6│ B4  B5  B6│
│ L7  L8  L9│ F7  F8  F9│ R7  R8  R9│ B7  B8  B9│
└───────────┴───────────┴───────────┴───────────┘
             │ D1  D2  D3│
             │ D4  D5  D6│
             │ D7  D8  D9│
             └───────────┘
```

Read `B` as seen from behind. The `U`/`D` rows align with `B`/`F`. You use a different cube edge as the top edge for each face. The upload tools do not rotate photos. Use the capture protocol below to set each face.

### Photo capture protocol

This table uses the standard color scheme. If your cube uses another scheme, change `config.COLOUR_NAME` first.

| Letter | Color |
|---|---|
| `U` | white |
| `R` | red |
| `F` | green |
| `D` | yellow |
| `L` | orange |
| `B` | blue |

Take six photos in this order: white, red, green, yellow, orange, blue.

Rotate the cube between shots. Keep stickers fixed, the camera steady, zoom fixed, and lighting fixed.

Top, right, bottom, and left mean those directions in the photo.

| # | Center toward camera | Center above | Center to the right | Center below | Center to the left |
|---|---|---|---|---|---|
| 1 | white | blue | red | green | orange |
| 2 | red | white | blue | yellow | green |
| 3 | green | white | red | yellow | orange |
| 4 | yellow | green | red | blue | orange |
| 5 | orange | white | green | yellow | blue |
| 6 | blue | white | green | yellow | red |

The white shot has this center cross:

```text
          blue
orange    white    red
          green
```

Start with the white center toward you and blue above it. Rotate the cube until the next center faces the camera. Match the four neighboring centers before you shoot.

Tilt the cube to see the neighboring centers, then square the target face to the camera. Ignore corner stickers when you set orientation. If the target center matches but a neighboring center does not, you hold the cube wrong.

Shoot one face per image and fill the frame. Reject shots that show two or three faces. Far faces are foreshortened and their stickers are hard to read.

**Framing**

- Keep the whole face visible and fill most of the frame.
- Keep the face within ~30° of perpendicular.
- A face under ~30% of the image width gives poor samples.

**Lighting**

- Use diffuse, indirect light. Skip flash, direct sun, and single-source glare.
- Avoid mixed color temperatures within one face.
- If your cube is glossy, tilt it a few degrees to move the highlight off-centre.

**Background**

- Use a plain background that differs from all six cube colors. Leave a gap to the frame edge.
- Keep cube-colored objects out of the background.

**Tolerances**

- Keep white balance constant across the six photos of one state. If the light changes, reshoot the six.
- Keep fingers, reflections, tape, and stands off the face.

### File layout and naming

Use one directory per state. Name the six JPEGs by their position in the `URFDLB` order:

```
data/raw/<state-id>/
    1_U.jpg  2_R.jpg  3_F.jpg  4_D.jpg  5_L.jpg  6_B.jpg
```

| File | Center |
|---|---|
| `1_U.jpg` | white |
| `2_R.jpg` | red |
| `3_F.jpg` | green |
| `4_D.jpg` | yellow |
| `5_L.jpg` | orange |
| `6_B.jpg` | blue |

You cannot identify `U` and `D` from pixels alone. Ingest copies photos into these names by capture order. Check the mapping before you confirm.

### Color conventions

Open `config.COLOUR_NAME` for the color assigned to each face letter. Compute the 54-sticker label from the scramble with `cube.py`. Do not read it from a photo.

Use external tools to check photo quality and cube validity.

## Data files

| Path | What you do with it |
|---|---|
| `data/labels.csv` | One row per state with the scramble, derived facelet string, lighting, photo hash, and capture time. |
| `data/inbox/` | Phone dumps waiting for ingest. Git ignores this directory. |
| `data/raw/` | Canonical six-photo folders. Git ignores this directory. |
| `data/qa/` | Evaluation output, including `eval.json`. Git ignores this directory. |

## Project structure

```
src/cube_solver/cube.py       virtual cube and move tables
src/cube_solver/config.py     paths, schemas and enumerations
src/cube_solver/dataio.py     CSV, EXIF ordering, grouping, hashing and copies
src/cube_solver/dataset/      state entry and ingest CLIs
vision/                       face detection, sampling, classification and evaluation
evaluate.py                   zero-argument frozen evaluation CLI
tests/                        pytest acceptance tests
```

## Acknowledgments

muodov wrote [`kociemba`](https://github.com/muodov/kociemba), a Python/C port of Herbert Kociemba's two-phase algorithm (GPLv2). Herbert Kociemba designed the two-phase algorithm.
