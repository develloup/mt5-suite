# Data and preparation stages

The built-in registry implements these data operations. All names
in the following table are runtime stage types, not CLI subcommands.

| Stage type | Typical required artifacts | Produced artifacts |
| --- | --- | --- |
| `data.load` | — | `candles` |
| `ticks.load` | — | `ticks` |
| `candles.build` | — | `candles` |
| `sec.load` | — | `sec.data` |
| `sec.features` | — | `sec.features` |
| `features.compute` | `candles`, optional `sec.features` | `features` |
| `labels.compute` | `candles`, optional `features` | `labels` |
| `dataset.build` | `candles`, `features`, `labels` | `training_dataset` |
| `dataset.split` | `training_dataset` | `split.train`, `split.validation`, `split.test` |
| `preprocessing.apply` | `split.train`, `split.validation` | `preprocessed.train`, `preprocessed.validation`, `preprocessing.state` |

A dash means no upstream pipeline artifact is required; external
files or services may still be necessary.

## Market context

Share the symbol, timeframe and periods at the top level:

```yaml
market:
  symbol: EURUSD
  timeframe: M5
  periods:
    - from: '2025-01'
      until: '2025-03'
```

Periods can be years, year ranges, months, or explicit inclusive
month-boundary mappings. Examples: `2025`, `'2024-2025'`,
`'2025-07'`, or the mapping above. They are normalized to month
ranges. Disjoint months do not imply that intervening months are selected.

Market defaults populate appropriate stage configuration fields.
Review any explicit stage-level overrides: inputs and model artifact
identity must agree with the intended market context.

## Read the MarketStore

This YAML stage fragment reads stored candles:

```yaml
- id: candles
  type: candles.build
  produces: [candles]
  config:
    market_data_provider: dukascopy
    calendar:
      mode: utc
```

Use a complete pipeline with market context and set the MarketStore
location via `market_data_dir` or the supported `MT5_STORE` /
`MT5_ROOT` environment resolution. Set the provider to the actual
source key in your store. The stage does not download ticks, create
a store, or consume an upstream ticks artifact to build a new store.

`ticks.load` reads indexed UTC ticks; it retains order for events
sharing a timestamp. `candles.build` reads indexed candles through
the calendar-aware provider. Configuration fields `tick_dir`,
`tick_format` and `candle_format` are not supported by these
MarketStore operations.

The stage-level contract still materializes a frame. Indexed reads
do not by themselves guarantee bounded end-to-end memory usage.

See [MarketStore access](../market-data/access.md) and
[Calendars](../market-data/calendar.md).

## Read a candle file

`data.load` resolves a project-relative named file instead of the
MarketStore. Required values are symbol, timeframe and periods; these
can come from the market context.

| Config field | Meaning |
| --- | --- |
| `folder` | Default `data/candles` |
| `name` | Default `candles` |
| `extension` | Default `parquet`; tutorial uses CSV |
| `version` | Optional version in constructed filename |
| `start`, `end` | Optional viewer bounds |
| `columns` | Optional selected columns |

Do not replace this naming contract with an arbitrary `path` field.
Follow the runnable [tutorial](workflow.md) for a complete example.

## SEC data and point-in-time features

`sec.load` retrieves data for a configured company identifier.
It accepts a list of forms, optional limit, company facts and history
settings. Supply a suitable user agent via `user_agent` or
`SEC_USER_AGENT` and respect the service's access rules. This stage
may access the network; static validation does not make that request.

`sec.features` derives timestamped fundamental features using
`identifier` and `sec_dir` or `SEC_DIR`. Optional start/end
timestamps must include a timezone. It operates on SEC data files,
not an arbitrary price series.

When joining fundamental data into candle features, availability
time matters: use the information known at the candle time, not
a later filing or retrospective value. See
[Other sources](../market-data/other-sources.md).

## Features, labels and datasets

The feature and label stages use the same Common factory registries
as the standalone tools. Configure `items` or the respective
PISL convenience block. A feature uses available information; a
label may deliberately depend on future values.

`dataset.build` joins candle, feature and label tables and applies
column selection and missing-value handling. Keep timestamps unique
and compatible. The dataset schema is explained in
[Datasets](../machine-learning/datasets.md).

`dataset.split` produces one concrete training/validation/test
partition. It does not execute all walk-forward folds: use the
[fold workflow](../machine-learning/folds.md) for that.

`preprocessing.apply` fits transformations on the training data
and applies the fitted state to validation data. The built-in stage does
not produce a preprocessed test artifact. Retain the
state for inference compatibility; avoid fitting on test data.

## Before expanding the range

Check timestamps, calendar, source identity, data coverage,
warm-up rows, label lookahead and split boundaries on a short
representative period before running several years of data.
