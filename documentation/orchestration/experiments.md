# Periods and experiment windows

There are two time-selection contracts for model workloads:
explicit periods and experiment window generation. Supply exactly
one of them in an orchestration.

## Explicit periods

```yaml
periods:
  train: {from: '2024-01-01', until: '2024-09-30'}
  validation: {from: '2024-10-01', until: '2024-11-30'}
  test: {from: '2024-12-01', until: '2024-12-31'}
```

Ranges are normalized to inclusive split bounds. Date-only end
values include the whole day. The CLI overrides accept period
tokens such as `2024`, `2023-2024` or explicit
`2024-01-01..2024-03-31` ranges.

These CLI flags override complete lists for that period group:
`--train`, `--validation`, `--test`, `--forward`.
Repeat a flag when supplying multiple tokens. The resolver takes the earliest start and latest end for each
split group; multiple disjoint tokens become a single enclosing split
range, not a discontinuous partition. The concrete pipeline split
contract determines whether the resulting periods are usable. Inspect `pipeline.resolved.yaml` for exact ranges.

Market coverage is derived from train/validation/test years.
Actual data must still be present, and calendar and timestamps must
match the intended split semantics.

## Rolling and expanding windows

Replace explicit periods with an experiment mapping:

```yaml
experiment:
  type: walk_forward
  range:
    from: '2024-01-01'
    until: '2024-12-31'
  windows:
    train_months: [4, 6]
    validation_months: 1
    test_months: 1
    step_months: 2
```

The same mapping is accepted inside the ORSL orchestration
declaration. Dates are normalized to calendar month boundaries,
including the entire month containing the end date.

| Field | Meaning |
| --- | --- |
| `type` | rolling_forward, walk_forward, expanding_forward |
| `train_months` | Positive integer or list of positive lengths |
| `validation_months` | Nonnegative length |
| `test_months` | Nonnegative length |
| `step_months` | Positive interval between folds |
| `forward_months` | Accepted field but does not expand forward periods in v1.1.0 |

For rolling_forward and walk_forward the current expansion uses fixed
training-window lengths. Expanding_forward keeps the initial training
start and increases its length by the step size for each fold.
Validation and test follow training in chronological order. Only
complete windows fitting in the range are emitted. Ensure there
is at least one valid window: an empty expansion can fall back to
an empty-period context in the current CLI. Inspect the dry-run
before execution.

For the illustrated 4-month training length, the first windows are:

| Fold | Train | Validation | Test |
| --- | --- | --- | --- |
| 1 | Jan–Apr | May | Jun |
| 2 | Mar–Jun | Jul | Aug |
| 3 | May–Aug | Sep | Oct |
| 4 | Jul–Oct | Nov | Dec |

For 6 months there are three windows (Jan–Jun, Mar–Aug, May–Oct
training). Together the example yields seven aligned contexts per
market and variant, before expanding modelset members.

## Expansion safety

With two models active in both timeframes, one symbol, two
timeframes and these seven aligned periods, the plan contains
28 member runs. Use `--dry-run --max-runs 28` to bound the actual
expansion. This is not a memory budget. Training artifacts for folds sharing
the same coverage can target the same persistent model directory.
See [Run artifacts](results.md) before scheduling parallel training.

The older CLI switches `--walk-forward` and `--wf-*-months`
appear in help but legacy CLI walk-forward expansion is not
implemented for model workloads. Define the nested experiment
mapping instead. Simulator pipeline workloads do not use
experiment window expansion in this release.

## Evaluation discipline

A chronological split is not sufficient to prevent leakage.
Account for feature lookback, label horizon, overlap between folds
and any fit-dependent preprocessing. Reserve an untouched final
holdout when choosing model parameters. Repeated folds are not
necessarily independent observations.

The orchestrator can aggregate compatible per-fold evaluations,
but does not guarantee that each fold has valid data, compatible
metric definitions or a meaningful result.
See [Machine-learning folds](../machine-learning/folds.md).
