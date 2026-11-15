# Rubik's Cube Vision Solver

A computer-vision pipeline that reads a scrambled 3×3 Rubik's cube from photos and solves it. Six photos go in, a validated 54-sticker state goes to Kociemba's two-phase solver, and a move sequence comes out.

This is a personal side project to learn OpenCV and computer vision properly. The emphasis is on **robustness and measurement**: building my own labeled dataset, handling bad lighting and glare, and reporting honest accuracy numbers instead of a demo that only works on my desk.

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

- **Per-image color calibration.** The six center stickers are always six different colors, so they can serve as reference colors for each photo instead of relying on fixed thresholds.
- **Validate before solving.** A single wrong sticker makes the solver fail or return nonsense, so impossible cube states are caught (and where possible repaired) before they reach the solver.
- **Evaluate at the cube level.** One mislabeled sticker breaks the whole solve, so the main metric is the fraction of cubes where all 54 stickers are correct.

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

Getting these wrong is the most common source of bugs in a project like this: a misoriented face still produces a *valid-looking* string, so the solve comes out confidently wrong instead of failing. Everything below is a requirement, not a suggestion.

### Sticker numbering

Stickers are read row-major, left to right and top to bottom, in Kociemba's facelet order — `U R F D L B`, which is *not* the order the faces appear when you look at one corner of the cube:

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

`B` is read as seen from behind, and the `U`/`D` rows are aligned with `B`/`F` respectively — so "top edge of the frame" is a different edge of the cube for different faces. Photos are read with **no rotation applied** by the software, which is what makes the capture protocol below produce exactly this numbering.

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

**One face per image, filling the frame.** Shots showing two or three faces are never accepted: the far faces are foreshortened, their stickers are unreadable, and the perspective no longer matches the 3×3 grid the sampler assumes.

**Framing**

- The whole face is visible, no clipped corners, and it fills most of the frame.
- Roughly square-on: within ~30° of perpendicular is fine, the perspective transform rectifies the outline. Beyond that the grid stops lining up with the stickers.
- A face occupying less than ~30% of the image width won't sample reliably.

**Lighting**

- Diffuse, indirect light. No flash, no direct sun, no single-source glare — specular highlights on glossy stickers are the main cause of misreads.
- Avoid mixed color temperatures (e.g. window plus tungsten) within one face.
- Matte or worn cubes read much better than glossy new ones. If yours is glossy, tilt it a few degrees so the highlight sits off-centre.

**Background**

- Plain, and clearly distinct from all six cube colors, with a visible gap to the frame edge so the face can be isolated by contour.
- Avoid backgrounds containing cube-colored objects.

**Tolerances**

- Colors are calibrated per session from the six center stickers, so white balance doesn't need to be correct — but it must be **constant across all six photos** of one state. If the light changes, reshoot all six.
- Nothing may occlude the face: no fingers, reflections, tape or stands.

### File layout and naming

One directory per cube state, six files prefixed by their position in the `URFDLB` order, so a missing or mis-ordered shot is caught before any color work starts:

```
data/raw/<state-id>/
    1_U.jpg  2_R.jpg  3_F.jpg  4_D.jpg  5_L.jpg  6_B.jpg
    state.txt     # optional ground truth: the scramble or the 54-char string
```

`U` and `D` cannot be identified from the pixels — their orientation exists only in the filename. A misnamed file is indistinguishable from a misoriented cube, so the loader validates names, count and order up front.

### Color conventions

- Reference colors come from the six **center stickers**, which are fixed on a legal cube. Nothing needs calibrating by hand, and the baseline needs no training data.
- Stickers are assigned with a 9-per-color capacity constraint (Hungarian assignment) rather than plain nearest-neighbour, so an ambiguous sticker is corrected using the rest of the cube instead of silently breaking the solve.
- Facelets are validated — counts, legal corner and edge color combinations, twist and permutation parity — before the solver runs. An impossible cube is reported as a capture error and never handed to Kociemba.

## Debug output

Every run is meant to be inspectable rather than a black box:

- an annotated copy of each photo showing the detected face outline and the 3×3 sample patches;
- `net.png` — the six faces unfolded into the flat layout above, filled with the colors that were actually read;
- per-color sticker counts, plus the stickers whose color was ambiguous.

`net.png` is the important one: put the real cube next to it before trusting a solution. If the net doesn't match the cube, the capture is wrong, not the solver.

## Webcam mode (planned)

*Not implemented yet.* Live capture will follow the same six-step protocol rather than trying to read several faces at once: the app prompts for one face at a time in `URFDLB` order, shows the required top edge on screen (`B` for `U`, `F` for `D`, `U` otherwise), and captures on a keypress. I rotate the cube between prompts; the camera stays put.

Multi-face shots are not supported live either — there is no "just show me three sides" mode. The camera is fixed and the cube is presented to it one face at a time, exactly as in the photo workflow, so face detection and color classification are shared between the two.

Planned extras: temporal voting (a face is accepted only when several consecutive frames agree, which handles glare and motion blur) and a live overlay that highlights each sticker once it is read confidently. Photos remain the reference implementation and the fallback, since a webcam cannot match a still photo for color fidelity.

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

- **My own dataset:** photographs of scrambled cubes, six faces per state, each with a hand-recorded ground-truth string, taken under varied lighting, backgrounds and angles. Test states are split off by cube state (not by image) and frozen before any tuning. One lighting condition is held out entirely as a stress test.
- **Public datasets used for benchmarking:** the Rubik's Cube color dataset from the paper *Color Recognition for Rubik's Cube Robot* (arXiv:1901.03470), available at [`eyeeco/Rubick-s-Cube-Dataset`](https://github.com/eyeeco/Rubick-s-Cube-Dataset).

The full photo set is not in this repository. A small sample is in `data/sample/`.

## Results

*To be filled in as milestones complete.*

| Method | Sticker accuracy | Cube accuracy (all 54 correct) |
|---|---|---|
| HSV thresholds (baseline) | – | – |
| L\*a\*b\* + nearest center | – | – |
| + center normalization | – | – |
| + 9-per-color constraint | – | – |
| + validation and repair | – | – |

Results will be reported separately for the standard test set and the held-out lighting condition, with a gallery of failure cases and what caused them.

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
- [ ] **M9:** [webcam mode](#webcam-mode-planned) — same protocol, one face at a time

Possible extensions: synthetic training data, and a small CNN or YOLO-based face detector compared against the classical approach.

## Acknowledgments

- [`kociemba`](https://github.com/muodov/kociemba) by muodov, a Python/C port of Herbert Kociemba's two-phase algorithm (licensed GPLv2).
- Herbert Kociemba for the two-phase algorithm.
- The authors of the public Rubik's cube color dataset linked above.

## License

MIT. See `LICENSE`. Third-party dependencies keep their own licenses.
