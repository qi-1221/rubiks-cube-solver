# Frozen evaluation results

Status: frozen. The detector and dataset were evaluated at code/data commit `be5c621a4c1b110876df1d6c7f1fd14f38773be5`. Release tag: `v1.0-eval`.

The headline is pooled holdout sticker accuracy: **1975/2052 (96.2%)**, 95% CI **93.6 to 98.3**. The interval is a percentile bootstrap over states, not stickers: 10,000 resamples, seed 0. A failed face contributes zero stickers and stays in the denominator.

## Headline

Holdout: `s021` to `s058`, 38 states, 2052 stickers.

| method | stickers | faces | exact states | 95% CI stickers |
| --- | --- | --- | --- | --- |
| detector | 1975/2052 (96.2%) | 198/228 (86.8%) | 27/38 (71.1%) | 93.6 to 98.3 |
| fixed crop | 1459/2052 (71.1%) | 72/228 (31.6%) | 5/38 (13.2%) | 64.1 to 78.0 |

The fixed crop samples nine patches from a centred `0.60` square crop with no detection. The detector gains 25.1 percentage points in sticker accuracy and 57.9 points in exact-state rate over that baseline.

Detection paths on the holdout: `color` 222 faces, `color+squared` 5 faces. One face failed detection and was scored as 0/9.

## Splits

| split | ids | states | role |
| --- | --- | ---: | --- |
| tuning | `s001`–`s020` | 20 | detector development and threshold tuning |
| holdout | `s021`–`s058` | 38 | frozen evaluation |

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
| dim_shadow | 6 | 303/324 (93.5%) | 4/6 (66.7%) | 0 |
| stress_glare | 6 | 312/324 (96.3%) | 3/6 (50.0%) | 0 |
| warm_lamp | 1 | 54/54 (100.0%) | 1/1 (100.0%) | 0 |

The pooled holdout is the headline; the condition rows are context. The small condition groups are not separate headline results. Stress glare has high sticker accuracy but a low exact-state rate because its errors cluster within states.

The one detection failure is face `F` of `s038` in the daylight-window group. The worst non-failure is face `U` of `s057` at 1/9, followed by face `U` of `s053` at 3/9.

## Expanded collection

The expanded holdout block is `s035`–`s058`:

| ids | lighting | background | states |
| --- | --- | --- | ---: |
| `s035`–`s040` | daylight_window | white | 6 |
| `s041`–`s046` | daylight_window | yellow | 6 |
| `s047`–`s052` | stress_glare | desk | 6 |
| `s053`–`s058` | dim_shadow | white | 6 |

## Limitations

- The holdout is one dataset from one camera setup. It does not establish performance across phones, resolutions, or capture workflows.
- The condition groups are small. Six states per stress condition support a descriptive table, not a strong subgroup estimate.
- The expanded block does not contain separate dark-cloth or low-light categories. Those conditions were in the original collection plan but are not in the frozen data.
- Exact-state rate is materially below sticker accuracy. A state with one wrong sticker is not solver-ready, so report both numbers together.
- Ground truth is computed with `cube.apply_moves(cube.SOLVED, scramble)`. It is not a manually typed sticker string and is not read from the photos.

## Disclosure

Detector thresholds and colour-mask weights were tuned on `s001`–`s020`. The standard holdout block `s021`–`s034` was inspected while building the harness; no detector code was changed in response to it. The expanded block `s035`–`s058` was added after that tuning, and no detector code changed after the expansion. The reporting rule is fixed: pooled holdout sticker accuracy is the headline, with faces, exact states, baseline, and conditions beside it.

## Reproduction

From the tagged tree:

```powershell
git checkout v1.0-eval
uv sync
uv run pytest -q
uv run python evaluate.py
```

`evaluate.py` takes no arguments, prints the full markdown report, and writes `data/qa/eval.json`. Two consecutive runs at the frozen commit produced identical reports.

## Provenance

| item | value |
| --- | --- |
| evaluated commit | `be5c621a4c1b110876df1d6c7f1fd14f38773be5` |
| `data/labels.csv` SHA-256 | `ABC6A501E8C9609E8A76C5A499DAA873E417BA21EBD57130464155F89FE87980` |
| `data/qa/eval.json` SHA-256 | `8D7E3CF6CC369EDA2FE5313B44EAD167A9D9D03782ABBEA6A1432A28ABA20E00` |
| bootstrap | 10,000 resamples, seed 0, clustered by `state_id` |
| pytest | 201 passed |
