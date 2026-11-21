# Rubik's Cube Photo Dataset

Tools for recording cube states and uploading six-photo sets into a labelled dataset. This repository does **not** read pixels: it records the plan and ground-truth labels, orders inbox photos by capture time, copies them under canonical names, hashes them, and updates `data/labels.csv`.

Photo validation, face extraction and `net.png` generation happen outside this repository. The recorded scramble and 54-sticker label are ground truth derived from `cube.apply_moves(cube.SOLVED, scramble)`; use external tools to check that the uploaded photos agree with them.

> **Status:** dataset collection in progress. The split in `data/plan.csv` is frozen and committed; do not regenerate it.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
git clone https://github.com/qi-1221/rubiks-cube-solver.git
cd rubiks-cube-solver
uv sync
uv run pytest
```

**Windows note:** install the Microsoft C++ Build Tools ("Desktop development with C++" workload) before `uv sync`, because `kociemba` compiles a C extension on Windows.

## Upload workflow

Run each command with `uv run`. Git ignores photos and derived images; the two CSVs are the record of truth.

```bash
# 1. Record the label before shooting. Paste a scramble, or generate one locally.
uv run python -m cube_solver.dataset.enter_state s001 --scramble "R U R' U'" --source cstimer --session 2026-11-20-a
uv run python -m cube_solver.dataset.enter_state s002 --moves 20 --session 2026-11-20-a

# 2. Shoot six JPEGs per state and put them in data/inbox/s001/.
#    Names do not matter; capture time decides the order.

# 3. Review the proposed mapping. This writes nothing.
uv run python -m cube_solver.dataset.ingest 2026-11-20-a --dry-run

# 4. Copy the photos into data/raw/s001/ and set status=ingested.
uv run python -m cube_solver.dataset.ingest 2026-11-20-a --confirm

# 5. Later, record the physical checks after undoing and solving the cube.
uv run python -m cube_solver.dataset.enter_state s001 --undo --undo-check ok --solveback ok
```

You can also dump all photos into `data/inbox/<session_id>/`. Ingest groups them by capture time with a 120 s gap and maps each group to the next pending state in plan shoot order. Prefer one folder per state: the folder name is the join key. For a bulk dump, read the dry-run mapping against the photos on the phone before confirming; a missing photo shifts every later group and the photos alone cannot reveal it.

Ingest refuses a batch with a wrong photo count, a missing label, or an existing output directory. It never overwrites photos and never changes the recorded scramble or sticker labels. `rotation_ok` stays blank; no code here sets it.

Validation of the uploaded photos is external. Generate `net.png` with your own tooling; this repository neither writes nor requires it.

## Conventions

The solver expects a 54-character string made of the letters `U R F D L B`, nine stickers per face, in that face order. Use the face's center sticker to define each letter.

Read a face in the wrong orientation or order and the string still looks *valid*. Treat the rules below as requirements.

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

Read `B` as seen from behind. The `U`/`D` rows align with `B`/`F`. "Top edge of the frame" therefore names a different edge of the cube for different faces. No rotation is applied to the photos. The capture protocol below produces this numbering.

### Photo capture protocol

Take six photos, one per face, **in string order: `U`, `R`, `F`, `D`, `L`, `B`.**

**Rotate the cube between shots. Do not rotate, peel, or swap stickers. Do not move the camera, change zoom, or change the lighting mid-session.**

| # | Face | Put this edge at the top of the frame | Top-left → bottom-right stickers |
|---|------|---------------------------------------|----------------------------------|
| 1 | `U` | `B` | U1 = UBL → U9 = UFR |
| 2 | `R` | `U` | R1 = UFR → R9 = DBR |
| 3 | `F` | `U` | F1 = UFL → F9 = DFR |
| 4 | `D` | `F` | D1 = DFL → D9 = DBR |
| 5 | `L` | `U` | L1 = UBL → L9 = DFL |
| 6 | `B` | `U` | B1 = UBR → B9 = DBL |

Seat the cube like this: grip the cube by its left and right faces and tip it back to shoot `U` (with the `B` edge up); return upright for `R` and then `F`; tip it forward for `D` (with the `F` edge up); return upright for `L` and then `B`.

Shoot one face per image and fill the frame. Reject shots showing two or three faces: the far faces are foreshortened and their stickers are unreadable.

**Framing**

- Keep the whole face visible with no clipped corners, and fill most of the frame.
- Keep the face within ~30° of perpendicular.
- A face under ~30% of the image width gives poor samples.

**Lighting**

- Use diffuse, indirect light. Avoid flash, direct sun, and single-source glare.
- Avoid mixed color temperatures within one face.
- Matte or worn cubes read better than glossy ones. If your cube is glossy, tilt it a few degrees to move the highlight off-centre.

**Background**

- Use a plain background distinct from all six cube colors. Leave a gap to the frame edge.
- Avoid backgrounds containing cube-colored objects.

**Tolerances**

- Keep white balance constant across the six photos of one state. If the light changes, reshoot the six.
- Keep fingers, reflections, tape, and stands off the face.

### File layout and naming

One directory per cube state, six files prefixed by their position in the `URFDLB` order:

```
data/raw/<state-id>/
    1_U.jpg  2_R.jpg  3_F.jpg  4_D.jpg  5_L.jpg  6_B.jpg
```

You cannot identify `U` and `D` from the pixels alone. Ingest copies photos into these names using capture order; check the mapping before you confirm.

### Color conventions

- The six center stickers identify the faces. `config.COLOUR_NAME` records the colour name for each face letter.
- The 54-sticker label is computed from the scramble by `cube.py`, never read from a photo.
- Use external tools to check photo quality and cube validity before uploading.

## Data files

- `data/plan.csv`: frozen allocation of state id, lighting, split and shoot order. Committed once; never regenerate.
- `data/labels.csv`: one row per state, with the scramble, derived facelet string, photo hash, capture time and check results.
- `data/inbox/`: phone dumps waiting to be ingested. Gitignored.
- `data/raw/`: canonical six-photo folders. Gitignored.

## Project structure

```
src/cube_solver/cube.py       virtual cube and move tables
src/cube_solver/config.py     paths, schemas and enumerations
src/cube_solver/dataio.py     CSV, EXIF ordering, grouping, hashing and copies
src/cube_solver/dataset/      plan, state entry and ingest CLIs
tests/                        pytest acceptance tests
```

## Acknowledgments

- [`kociemba`](https://github.com/muodov/kociemba) by muodov, a Python/C port of Herbert Kociemba's two-phase algorithm (licensed GPLv2).
- Herbert Kociemba for the two-phase algorithm.
