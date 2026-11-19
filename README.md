# Rubik's Cube Vision Solver

A computer-vision pipeline that reads a scrambled 3×3 Rubik's cube from photos and solves it. You feed it six photos; it validates a 54-sticker state, hands that state to Kociemba's two-phase solver, and returns a move sequence.

I built this to learn OpenCV and computer vision. The emphasis is on **robustness and measurement**: my own labeled dataset, handling bad lighting and glare, and accuracy numbers broken down by lighting condition rather than one demo that works on my desk.

> **Status:** work in progress. See the [roadmap](#roadmap) for what is done and what is next.

## How it works

```
Photos of 6 faces
      │
      ▼
1. Detect & align      find the face outline, flatten it with a perspective transform
      │
      ▼
2. Segment             split the flattened face into a 3×3 grid, sample each sticker
      │
      ▼
3. Classify colors     CIE L*a*b*, calibrated from the face centers, assigned 9 stickers per color
      │
      ▼
4. Validate            sticker counts, piece validity, orientation and permutation parity
      │
      ▼
5. Solve               Kociemba two-phase algorithm  →  move sequence
```

### Design goals

- **Per-image color calibration.** On a legal cube the six center stickers are six different colors, so each photo can be calibrated against them instead of fixed thresholds.
- **Validate before solving.** A single wrong sticker makes the solver fail or return nonsense, so the pipeline catches impossible cube states (and repairs them where it can) before the solver sees them.
- **Evaluate at the cube level.** One mislabeled sticker breaks the solve, so the headline metric is the fraction of cubes where all 54 stickers are correct.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
git clone https://github.com/[YOUR-USERNAME]/rubiks-cube-vision-solver.git
cd rubiks-cube-vision-solver
uv sync
uv run pytest
```

**Windows note:** the `kociemba` package compiles a small C extension, so it needs the Microsoft C++ Build Tools ("Desktop development with C++" workload) installed before `uv sync` will succeed.

## Usage

*Not available yet. The command-line interface will be documented here once the end-to-end pipeline works.*

## Conventions

The solver expects a 54-character string made of the letters `U R F D L B`, nine stickers per face, in that face order. Each letter is defined by the face's center sticker.

Read a face in the wrong orientation or order and the string still looks *valid*, so the solve comes out confidently wrong instead of failing. Treat everything below as a requirement.

### Sticker numbering

Stickers are read row-major, left to right and top to bottom, in Kociemba's facelet order, `U R F D L B`. That order differs from the faces you see from one corner of the cube:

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

`B` is read as seen from behind, and the `U`/`D` rows align with `B`/`F`. "Top edge of the frame" therefore names a different edge of the cube for different faces. The software applies **no rotation** to the photos. The capture protocol below produces this numbering directly.

### Photo capture protocol

Six photos, one per face, **taken in string order: `U`, `R`, `F`, `D`, `L`, `B`.**

**Rotate the cube between shots. Never rotate, peel or swap stickers, and don't move the camera, change zoom or change the lighting mid-session.**

| # | Face | Put this edge at the top of the frame | Top-left → bottom-right stickers |
|---|------|---------------------------------------|----------------------------------|
| 1 | `U` | `B` | U1 = UBL → U9 = UFR |
| 2 | `R` | `U` | R1 = UFR → R9 = DBR |
| 3 | `F` | `U` | F1 = UFL → F9 = DFR |
| 4 | `D` | `F` | D1 = DFL → D9 = DBR |
| 5 | `L` | `U` | L1 = UBL → L9 = DFL |
| 6 | `B` | `U` | B1 = UBR → B9 = DBL |

A seating sequence that works: grip the cube by its left and right faces and tip it back to shoot `U` (with the `B` edge up); return upright for `R` and then `F`; tip it forward for `D` (with the `F` edge up); upright again for `L` and then `B`.

**One face per image, filling the frame.** The pipeline rejects shots showing two or three faces: the far faces are foreshortened, their stickers are unreadable, and the perspective no longer matches the 3×3 grid the sampler assumes.

**Framing**

- The whole face is visible, no clipped corners, and it fills most of the frame.
- Roughly square-on: within ~30° of perpendicular works, since the perspective transform rectifies the outline. Beyond that the grid stops lining up with the stickers.
- A face occupying less than ~30% of the image width won't sample reliably.

**Lighting**

- Diffuse, indirect light. No flash, no direct sun, no single-source glare: specular highlights on glossy stickers are the main cause of misreads.
- Avoid mixed color temperatures (e.g. window plus tungsten) within one face.
- Matte or worn cubes read better than glossy new ones. If yours is glossy, tilt it a few degrees so the highlight sits off-centre.

**Background**

- Plain, clearly distinct from all six cube colors, with a gap to the frame edge so the contour detector can isolate the face.
- Avoid backgrounds containing cube-colored objects.

**Tolerances**

- The pipeline calibrates colors per session from the six center stickers, so white balance doesn't have to be correct, but it must stay **constant across all six photos** of one state. If the light changes, reshoot all six.
- Nothing may occlude the face: no fingers, reflections, tape or stands.

### File layout and naming

One directory per cube state, six files prefixed by their position in the `URFDLB` order. The loader checks names, count and order before any color work starts, so a missing or mis-ordered shot fails early:

```
data/raw/<state-id>/
    1_U.jpg  2_R.jpg  3_F.jpg  4_D.jpg  5_L.jpg  6_B.jpg
    state.txt     # optional ground truth: the scramble or the 54-char string
```

You can't identify `U` and `D` from the pixels; their orientation exists only in the filename. A misnamed file looks exactly like a misoriented cube, so the loader validates names, count and order up front.

### Color conventions

- The pipeline takes reference colors from the six **center stickers**, which stay fixed on a legal cube. Nothing needs hand calibration, and the baseline needs no training data.
- The classifier assigns stickers under a 9-per-color capacity constraint (Hungarian assignment) instead of plain nearest-neighbour, so an ambiguous sticker gets corrected against the rest of the cube rather than breaking the solve without warning.
- The pipeline validates facelets (counts, legal corner and edge color combinations, twist and permutation parity) before solving. It reports an impossible cube as a capture error and never hands it to Kociemba.

## Debug output

Each run leaves files you can inspect:

- an annotated copy of each photo showing the detected face outline and the 3×3 sample patches;
- `net.png`, the six faces unfolded into the flat layout above and filled with the colors the pipeline read;
- per-color sticker counts, plus the stickers the classifier could not resolve.

Start with `net.png`: put the real cube next to it before trusting a solution. If the net doesn't match the cube, redo the capture; the solver is fine.

## Webcam mode (planned)

*Not implemented yet.* Live capture will follow the same six-step protocol rather than trying to read several faces at once: the app prompts for one face at a time in `URFDLB` order, shows the required top edge on screen (`B` for `U`, `F` for `D`, `U` otherwise), and captures on a keypress. I rotate the cube between prompts; the camera stays put.

Multi-face shots won't work live either; there is no "just show me three sides" mode. The camera stays fixed and you present one face at a time, exactly as in the photo workflow, so both modes share face detection and color classification.

Planned extras: temporal voting (accept a face only after several consecutive frames agree, which handles glare and motion blur) and a live overlay that highlights each sticker once the classifier reads it with confidence. Photos remain the reference implementation and the fallback; a webcam cannot match a still photo for color fidelity.

## Project structure

```
src/cube_solver/   pipeline code
tests/             pytest tests
data/sample/       a few example photos
data/raw/          full photo set (not committed)
data/debug/        generated debug images (not committed)
notes.md           running experiment log
```

## Data

- **My own dataset:** photographs of scrambled cubes, six faces per state, each with a hand-recorded ground-truth string, shot under varied lighting, backgrounds and angles. I split test states by cube state rather than by image, and freeze the split before tuning. One lighting condition is held out entirely as a stress test.

The repository ships a small sample in `data/sample/`. The full photo set stays on my machine.

## Results

*To be filled in as milestones complete.*

| Method | Sticker accuracy | Cube accuracy (all 54 correct) |
|---|---|---|
| HSV thresholds (baseline) | – | – |
| L\*a\*b\* + nearest center | – | – |
| + center normalization | – | – |
| + 9-per-color constraint | – | – |
| + validation and repair | – | – |

I'll report results separately for the standard test set and the held-out lighting condition, with a gallery of failure cases and what caused them.

## Roadmap

- [ ] **M0:** solver wrapper and a virtual cube, verified against the solver
- [ ] **M1:** capture protocol and conventions
- [ ] **M2:** own dataset collected, labeled and split
- [ ] **M3:** face detection and perspective correction
- [ ] **M4:** grid segmentation and sticker sampling
- [ ] **M5:** baseline color classification and evaluation harness
- [ ] **M6:** robust color classification (center normalization, constraints, ablation)
- [ ] **M7:** validation and automatic repair
- [ ] **M8:** end-to-end pipeline and final evaluation
- [ ] **M9:** [webcam mode](#webcam-mode-planned), same protocol, one face at a time

Possible extensions: synthetic training data, and a small CNN or YOLO-based face detector compared against the classical approach.

## Acknowledgments

- [`kociemba`](https://github.com/muodov/kociemba) by muodov, a Python/C port of Herbert Kociemba's two-phase algorithm (licensed GPLv2).
- Herbert Kociemba for the two-phase algorithm.
- The authors of the public Rubik's cube color dataset linked above.


