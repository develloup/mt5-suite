# Data validation and comparison

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Before using data for a backtest, model or research result, inspect both
the coverage of the original source and the integrity of its prepared
representation. Individual file validation and store verification are
separate interfaces.

## 1. Check native coverage

For Dukascopy:

```bash
mt5-status-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD --from 2025-07-01 --to 2025-07-03
```

Review files, empty, missing, closed and unavailable counts. A missing
expected day does not equal a closed or confirmed-empty day.
Data Manager provides the corresponding daily coverage view.

The native coverage inventory checks metadata and file existence. It does
not validate every quote, re-read every Parquet payload or prove that no
provider ticks were omitted.

## 2. Check the prepared store

```bash
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
```

Status shows series, partition counts, active and retained history and
storage-related information. The source/symbol filter limits the series
section, not the physical footprint of the complete store.

Verify checks the store's catalog, revision/slice relationships, referenced
containers, extents and decoded checksums, including retained history.
It can take considerable time for a large archive. It is not the same as
testing provider completeness. A failure must be investigated before
running further analysis. Recovery cannot invent a missing referenced
payload; restore or rebuild from verified native data where necessary.

## 3. Inspect and validate individual files

`mt5-view-data` is a file viewer for supported CSV, Parquet and standalone
BIN representations. It exposes metadata and selected rows without
requiring a store query.

For example, using a successfully downloaded day:

```bash
mt5-view-data "$MT5_ROOT/Dukascopy/EURUSD/2025/07.02.parquet" \
  --type tick --head 5
mt5-view-data "$MT5_ROOT/Dukascopy/EURUSD/2025/07.02.parquet" \
  --type tick --info
mt5-validate-data "$MT5_ROOT/Dukascopy/EURUSD/2025/07.02.parquet" \
  --type tick
```

| Viewer option | Function |
| --- | --- |
| `--type` | auto, tick, candle, feature, label, training_dataset. |
| `--head`, `--tail` | Select rows at the start/end. |
| `--start`, `--end` | Restrict timestamp interval according to the file viewer's time filter. |
| `--columns` | Comma-separated columns. |
| `--info` | Metadata only. |
| `--no-info` | Suppress metadata display. |

The file validator accepts auto, tick or candle data types and checks
recognized schemas and relationships in the loaded data. For ticks,
timestamp validity, finite positive bid and ask, ordering and nonnegative
spread are important. For candles, timestamp and bid/ask OHLC relationships
are among the checks. Aggregated ask lows and bid highs can reflect different
instants, so a cross-over between these extremes does not by itself prove
an invalid individual tick.

Validation output includes record count, valid flag and issues with
severity, code and affected count. Return codes: 0 if valid, 2 if
validation reports invalid, 1 for an execution/reading error. Inspect any
warnings even when the file is declared valid.

File validation does not scan MarketStore indexes; use `mt5-convert verify`
for that. Do not feed compressed internal segment containers into the generic
file viewer.

## 4. Compare candle files

Ensure the left and right files describe equivalent instruments, calendar
boundaries, timeframe and units. For an independent comparison of two
authorized candle files:

```bash
mt5-compare-data ./left.parquet ./right.parquet \
  --columns bid_open,bid_close,ask_open,ask_close
```

The comparator reads candle files and aligns records by time. It reports
counts of left/right records, matched records and timestamps appearing
only on one side, with per-column numeric difference metrics. It does
not compare catalog revisions directly.

Different prices can be a valid consequence of different provider data.
Different open times can indicate mismatched timezone/boundary settings.
If only a small portion of the timestamps matches, do not interpret an
aggregate error metric as a complete parity comparison.

## Validation checklist before downstream use

| Item | Why |
| --- | --- |
| Correct source and native symbol | Prevent inadvertent data-source substitution. |
| Wanted UTC history complete or known limitations | Distinguish missing history from closures. |
| Required tick and candle series synchronized | Avoid stale or absent derived data. |
| Calendar/interval configured consistently | Avoid misaligned candles and wrong simulation range. |
| Store and input validation succeeded | Rule out structural corruption and detectable invalid fields. |
| Required warm-up history available | Prevent unintentional initialization differences. |
| Dataset/revision and configuration recorded | Make later comparisons meaningful. |

A reproducible workflow should preserve evidence of passed checks and
known remaining coverage limitations, rather than silently ignoring them.
