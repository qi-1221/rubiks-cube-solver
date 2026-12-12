# Rubik's cube solver

[![Tests](https://github.com/qi-1221/rubiks-cube-solver/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/qi-1221/rubiks-cube-solver/actions/workflows/tests.yml)

Photograph the six faces of a scrambled Rubik's cube and get a move sequence that solves it. A Streamlit app guides you through the shots, reads the stickers with classical computer vision, and solves the cube with Kociemba's two-phase algorithm.

![Uploading six face photos, then stepping through the 22-move solution until the cube is solved](docs/images/demo.gif)

On 38 held-out cubes it read 96.6% of stickers correctly, and all 54 stickers on 73.7% of the cubes. See [Results](#results).

## Quick start

You need [uv](https://docs.astral.sh/uv/), Python 3.12 or newer, and a C compiler, because `kociemba` is built from source:

- **Windows:** Microsoft C++ Build Tools with the "Desktop development with C++" workload
- **macOS:** `xcode-select --install`
- **Debian/Ubuntu:** `sudo apt install build-essential`

```bash
git clone https://github.com/qi-1221/rubiks-cube-solver.git
cd rubiks-cube-solver
uv sync
uv run streamlit run app.py
```

Use your webcam or upload one JPEG or PNG per face. The app shows how to hold the cube for each shot, then walks you through the solution one move at a time with a drawing of every turn. If the colors it read can't form a real cube, it shows them so you can find and retake the wrong face.

No cube at hand? Choose **Upload photos** and use the six files in [`data/sample/`](data/sample), from `1_U.jpg` to `6_B.jpg`. They show `s001`, a cube from the tuning set.

### Reading the solution

The app spells out each move. Use its buttons or the left and right arrow keys to step through. If you copy the solution instead, this is the notation.

Hold the cube with white on top and green facing you, and keep it that way throughout. Each letter turns one face: `U` up, `R` right, `F` front, `D` down, `L` left, `B` back. Directions are as if you were looking straight at that face.

- `R`: a quarter turn clockwise
- `R'`: a quarter turn counterclockwise
- `R2`: a half turn

## How it works

![One face going through the pipeline: the photo with the detected outline, the straightened face with sampling areas, and the nine colors read](docs/images/pipeline.png)

1. **Find the face.** Estimate the background color from the image border, then mask pixels that differ from it in Lab color space. Shadows are dropped from the mask.
2. **Straighten it.** Fit a quadrilateral to the largest region, reject skewed or badly sized fits, and warp the face to a square.
3. **Sample the stickers.** Split the square into a 3×3 grid and take the median color at the middle of each cell.
4. **Classify the colors.** Use the six center stickers as the palette, then assign exactly nine stickers to each color with the Hungarian algorithm.
5. **Solve and check.** Pass the state to `kociemba`, then apply the returned moves to the detected state to confirm they solve it.

## Results

Holdout set: 38 cubes (`s021` to `s058`), not used for tuning. `s021` to `s034` were looked at while building the evaluation, but no detector code changed in response. The baseline samples a fixed center crop with no face detection.

| method | stickers | faces | whole cubes |
| --- | ---: | ---: | ---: |
| detector | 96.6% (95% CI 94.1 to 98.7) | 87.3% | 73.7% (28/38) |
| fixed crop | 71.1% (95% CI 64.1 to 77.9) | 31.6% | 13.2% (5/38) |

[RESULTS.md](RESULTS.md) has the full report: confidence interval method, lighting breakdown, worst faces and provenance. The frozen results are tagged `v1.1-eval`.

### Limitations

- One wrong sticker is enough to spoil a solution, so the whole-cube rate is the one to expect in use.
- All the photos come from one camera setup. Accuracy on other cameras is unknown.
- Some lighting groups are small: six glare cubes, six dim cubes and one warm-lamp cube in the holdout.
- The app does not check that you showed the requested face. Follow the order and orientation on screen.

## Photographing a cube

Shoot the faces in this order, with the neighboring centers where the table says. Directions are as seen in the photo. A face shot in the wrong rotation can't be detected from that photo alone.

| # | Face | Center | Above | Right | Below | Left |
|---|---|---|---|---|---|---|
| 1 | `U` | white | blue | red | green | orange |
| 2 | `R` | red | white | blue | yellow | green |
| 3 | `F` | green | white | red | yellow | orange |
| 4 | `D` | yellow | green | red | blue | orange |
| 5 | `L` | orange | white | green | yellow | blue |
| 6 | `B` | blue | white | orange | yellow | red |

Tilt the cube to check the neighboring centers, then square the face to the camera.

- **Framing:** show one whole face, within about 30° of square-on, filling most of the frame. Leave a gap around it so the background is visible on every side.
- **Background:** use a plain surface that differs from all six cube colors.
- **Lighting:** use diffuse, even light. Avoid flash, direct sun and mixed light sources. Tilt a glossy cube a few degrees to move highlights off the stickers.
- **Consistency:** keep lighting and white balance the same for all six photos. If the light changes, reshoot all six.
- **Obstructions:** keep fingers, tape and stands off the face.

The table assumes the standard color scheme: white opposite yellow, red opposite orange, green opposite blue.

## Project structure

```
app.py                        Streamlit app: capture, check and solve
app_view.py                   drawings of the net, the capture guide and the turning cube
run_vision.py                 run the pipeline on one dataset cube and save debug images
evaluate.py                   evaluate both splits against the labels
src/cube_solver/              cube model, labels and dataset commands
vision/                       face detection, color reading, solving and evaluation
tests/, vision/tests/         tests
data/labels.csv               ground-truth labels
data/sample/                  six photos to try the app with
```

## Development

```bash
uv run pytest
```

The full photo dataset is not in git. The app and tests work without them, but these commands need the original photos in `data/raw/`:

```bash
uv run python run_vision.py s001   # writes debug images to data/vision/s001/
uv run python evaluate.py          # prints the report and writes data/qa/eval.json
```

To collect and label more cubes, see [docs/dataset.md](docs/dataset.md).

## Acknowledgments

Herbert Kociemba designed the two-phase algorithm. This project uses [`kociemba`](https://github.com/muodov/kociemba), muodov's Python/C port (GPLv2). The app is set in [Rubik](https://github.com/googlefonts/rubik), under the [SIL Open Font License](static/Rubik-OFL.txt).
