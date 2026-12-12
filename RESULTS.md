# Frozen evaluation results

Status: frozen. The detector and dataset were evaluated at code/data commit `e60f081585db0b7452ad62c9bdc0c90bd8e11d50`. Release tag: `v1.1-eval`.

This report supersedes `v1.0-eval`. Tag `v1.0-eval` points at `1213c31` and records the `s057` U photo before its orientation was corrected. The re-ingest at `e60f081` replaces that photo, updates its SHA-256 provenance, and leaves the scramble, sticker label, and detector code unchanged. Use `v1.1-eval` for new reporting.

The headline is pooled holdout sticker accuracy: **1983/2052 (96.6%)**, 95% CI **94.1 to 98.7**. The interval is a percentile bootstrap over states, not stickers: 10,000 resamples, seed 0. A failed face contributes zero stickers and stays in the denominator.

## Headline

Holdout: `s021` to `s058`, 38 states, 2052 stickers.

| method | stickers | faces | exact states | 95% CI stickers |
| --- | --- | --- | --- | --- |
| detector | 1983/2052 (96.6%) | 199/228 (87.3%) | 28/38 (73.7%) | 94.1 to 98.7 |
| fixed crop | 1458/2052 (71.1%) | 72/228 (31.6%) | 5/38 (13.2%) | 64.1 to 77.9 |

The fixed crop samples nine patches from a centred `0.60` square crop with no detection. The detector gains 25.6 percentage points in sticker accuracy and 60.5 points in exact-state rate over that baseline.

Detection paths on the holdout: `color` 222 faces, `color+squared` 5 faces. One face failed detection and was scored as 0/9.

## Superseded freeze

| tag | headline | reason |
| --- | --- | --- |
| `v1.0-eval` | 1975/2052 (96.2%), exact 27/38 | `s057` U photo used the wrong EXIF orientation |
| `v1.1-eval` | 1983/2052 (96.6%), exact 28/38 | corrected `s057` U photo, same detector |

The correction adds eight stickers and one exact state. It also changes one fixed-crop sticker, from 1459 to 1458. No tuning threshold, colour mask, or assembly rule changed.

## Splits

| split | ids | states | role |
| --- | --- | ---: | --- |
| tuning | `s001` to `s020` | 20 | detector development and threshold tuning |
| holdout | `s021` to `s058` | 38 | frozen evaluation |

Splits are disjoint and assigned by `state_id`. No split is made by image or sticker. Every scoreable row passed `photo_sha` validation against `data/raw/` before the run. There were no planned-missing states in either split.

## Tuning

Tuning is included for context, not as the headline.

| method | stickers | faces | exact states | 95% CI stickers |
| --- | --- | --- | --- | --- |
| detector | 1052/1080 (97.4%) | 114/120 (95.0%) | 19/20 (95.0%) | 92.2 to 100.0 |
| fixed crop | 920/1080 (85.2%) | 77/120 (64.2%) | 9/20 (45.0%) | 75.8 to 93.3 |

The single tuning failure is `s020`, at 26/54 across all six faces. It is a legacy glare state and is not part of the holdout.

## Holdout by lighting

Conditions come from `data/labels.csv`, not from CV inference.

| lighting | states | stickers | exact states | failed faces |
| --- | ---: | --- | --- | --- |
| daylight_window | 25 | 1306/1350 (96.7%) | 19/25 (76.0%) | 1 |
| dim_shadow | 6 | 311/324 (96.0%) | 5/6 (83.3%) | 0 |
| stress_glare | 6 | 312/324 (96.3%) | 3/6 (50.0%) | 0 |
| warm_lamp | 1 | 54/54 (100.0%) | 1/1 (100.0%) | 0 |

The pooled holdout is the headline; the condition rows are context. The small condition groups are not separate headline results. Stress glare has high sticker accuracy but a low exact-state rate because its errors cluster within states.

The one detection failure is face `F` of `s038` in the daylight-window group. The worst non-failure is face `U` of `s053` at 3/9. Three faces then tie at 4/9: `U` of `s036`, `U` of `s037`, and `D` of `s042`.

## Failure gallery

The holdout has 29 faces below 9/9 across 10 states. These are the 10 worst; `evaluate.py` prints the worst 20. Strings use Kociemba order. `detection failed` means no face was sampled, which scores 0/9.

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

## Expanded collection

The expanded holdout block is `s035` to `s058`:

| ids | lighting | background | states |
| --- | --- | --- | ---: |
| `s035` to `s040` | daylight_window | white | 6 |
| `s041` to `s046` | daylight_window | yellow | 6 |
| `s047` to `s052` | stress_glare | desk | 6 |
| `s053` to `s058` | dim_shadow | white | 6 |

## Limitations

- The holdout is one dataset from one camera setup. It does not establish performance across phones, resolutions, or capture workflows.
- The condition groups are small. Six states per stress condition support a descriptive table, not a strong subgroup estimate.
- The expanded block does not contain separate dark-cloth or low-light categories. Those conditions were in the original collection plan but are not in the frozen data.
- Exact-state rate is materially below sticker accuracy. A state with one wrong sticker is not solver-ready, so report both numbers together.
- Ground truth is computed with `cube.apply_moves(cube.SOLVED, scramble)`. It is not a manually typed sticker string and is not read from the photos.

## Disclosure

Detector thresholds and colour-mask weights were tuned on `s001` to `s020`. The standard holdout block `s021` to `s034` was inspected while building the harness; no detector code was changed in response to it. The expanded block `s035` to `s058` was added after that tuning, and no detector code changed after the expansion. The `s057` re-ingest changed photo bytes and provenance only. The reporting rule is fixed: pooled holdout sticker accuracy is the headline, with faces, exact states, baseline, and conditions beside it.

## Reproduction

This needs the original photos in `data/raw/`, which are not in git. A fresh clone can run the tests but not the evaluation. From the tagged tree:

```powershell
git checkout v1.1-eval
uv sync
uv run pytest -q
uv run python evaluate.py
```

`evaluate.py` takes no arguments, prints the full markdown report, and writes `data/qa/eval.json`. Two consecutive runs at the frozen data commit produced identical reports.

## Provenance

| item | value |
| --- | --- |
| evaluated commit | `e60f081585db0b7452ad62c9bdc0c90bd8e11d50` |
| `data/labels.csv` SHA-256 | `AA162DCC942180203ABFECEFC67EDA13B92379A4BDFF7A1C467DD4392F03DCBE` |
| `data/qa/eval.json` SHA-256 | `386F773C58B25D05D100ED92895BE6F6CD970C8E34E3B461497CA5FED97CE970` |
| bootstrap | 10,000 resamples, seed 0, clustered by `state_id` |
| pytest | 201 passed |
