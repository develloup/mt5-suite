# Standalone tick and candle file conversion

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Some workflows need individual data files rather than the indexed
MarketStore. The Common package provides standalone file converters for
this purpose. Their output is not automatically inserted into MarketStore.

| Task | Command |
| --- | --- |
| Import registered native ticks into shared indexed storage | `mt5-convert update` |
| Convert CSV/Parquet ticks to standalone yearly BIN | `mt5-convert-ticks` |
| Aggregate standalone tick files into candle files | `mt5-convert-candles` |
| Export stored ticks for external use | `mt5-convert export` |

Use the converter appropriate to the desired output. Do not put
standalone BIN or candle files in the catalog's segment directory.

## Tick file conversion

The standalone tick converter reads CSV or Parquet tick inputs in either
flat (one file for a symbol/year) or daily directory layout. It writes
yearly standalone tick BIN files.

Example using the daily Dukascopy archive already prepared in the
[quick start](../getting-started/quick-start-cli.md):

```bash
mt5-convert-ticks --symbol EURUSD --start-year 2025 --end-year 2025 \
  --input-dir "$MT5_ROOT/Dukascopy" --out-dir "$MT5_ROOT/Files/StandaloneTicks" \
  --input-format parquet --layout daily --source dukascopy
```

| Argument | Meaning |
| --- | --- |
| `--symbol` / `--symbols` | Comma-separated native symbols. |
| `--start-year`, `--end-year` | Source years. |
| `--input-dir`, `--out-dir` | Independent input and output roots. |
| `--input-format` | csv or parquet. |
| `--layout` | daily or flat. |
| `--source` | Source identifier for the standalone file header. |
| `--batch-size` | Read batch size (default 262144). |

Standalone tick BIN and the portable headerless BIN export from MarketStore
are different representations; check the corresponding format and reader.

## Candle file conversion

Aggregate CSV, Parquet or supported standalone BIN tick inputs into
individual CSV, Parquet or BIN candle files. For example:

```bash
mt5-convert-candles --symbols EURUSD --start-year 2025 --end-year 2025 \
  --input-dir "$MT5_ROOT/Dukascopy" --out-dir "$MT5_ROOT/Files/StandaloneCandles" \
  --input-format parquet --output-format parquet --layout daily \
  --source dukascopy --timeframes M1,M5,H1 --calendar-mode utc
```

The candle output base directory is partitioned by source. Treat its files
as individual data artifacts, not the shared indexed store.

The converter supports explicit calendar alignment:

| Option | Meaning |
| --- | --- |
| `--timeframes` | Comma-separated timeframe names or all. |
| `--calendar-mode` | utc, timezone, fixed-offset or mt5-boundaries. |
| `--broker-timezone` | IANA timezone name for timezone mode. |
| `--broker-offset-minutes` | Offset in minutes for fixed-offset mode. |
| `--boundary-dir` | Directory containing exported terminal bar boundaries. |

Consult the calendar options in the installed command's help before
using terminal alignment. Use the correct symbol/provider boundary data.
See [trading calendars](calendar.md) and [validation](validation.md).

Neither standalone converter automatically marks coverage or updates the
Price datasets in MarketStore. Use the indexed conversion workflow for
the native simulator and other compatible store consumers.
