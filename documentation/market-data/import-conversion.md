# Importing and converting market data

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Use `mt5-convert update` to populate or update MarketStore from registered
native tick inputs. Data Manager uses the same incremental converter and
does not create an alternate format.

## 1. Identify the source

A native root has a `marketdata.json` layout description. The Dukascopy
downloader supplies it with the managed archive. For external data see
[native input format](native-inputs.md).

The converter accepts daily registered tick files organized by uppercase
native symbol, year and UTC day. The input directory may identify one
registered root or a parent containing registered child roots. Select the
source explicitly when more than one exists.

The destination must be separate from the input roots; neither may contain
the other. The converter does not overwrite the native price archive.

## 2. Convert ticks and candles

From MarketForge Terminal/Bash:

```bash
mt5-convert update \
  --input-dir "$MT5_ROOT/Dukascopy" \
  --store-dir "$MT5_STORE" \
  --source dukascopy --symbol EURUSD \
  --start-year 2025 --end-year 2025 \
  --type all --timeframes M1,M5,M15,H1
```

This command processes registered available input for the selected year
and symbol and generates the requested candle series. It does not download
any missing ticks. It also checks previously recorded synchronization
progress and can update earlier pending candle calculations.

Windows/cmd.exe:

```bat
mt5-convert update ^
  --input-dir "%MT5_ROOT%\Dukascopy" ^
  --store-dir "%MT5_STORE%" ^
  --source dukascopy --symbol EURUSD ^
  --start-year 2025 --end-year 2025 ^
  --type all --timeframes M1,M5,M15,H1
```

### Main options

| Option | Meaning |
| --- | --- |
| `--input-dir` | Registered native root or its parent. |
| `--store-dir` | Prepared MarketStore directory. |
| `--source` | Exact source identity from the native metadata. |
| `--symbol` / `--symbols` | Comma-separated native symbols. |
| `--all` | All discovered registered instruments with native input in the year range. |
| `--start-year`, `--end-year` | Inclusive source scan years, 1970–9998. Use explicit bounds to control work. |
| `--type` | ticks, candles or all (default all). |
| `--timeframes` | Comma-separated candle list or all. Default M1,M5,M15,M30,H1,H4,D1. |
| `--create` | Require a new **nonexistent** destination directory. |

Do not combine `--symbol` with `--all`. By default update can create a
store in a missing or empty target and incrementally update an existing
compatible catalog. With `--create`, even an existing empty directory
is rejected deliberately. The converter does not replace an incompatible
existing catalog.

### Tick-only or candle-only operations

- `--type ticks`: ingest native ticks, deferring candle generation.
- `--type candles`: synchronize selected candle series from available stored
  ticks. The command still resolves the registered source and instrument
  selection; supply the matching native input root and years.
- `--type all`: update ticks and selected candle series together as a
  processing workflow, not necessarily one indivisible transaction.

Use M1 in the candle selection when a downstream consumer needs calendar
aggregation. Adding a newly requested timeframe builds its own series
from the eligible stored tick coverage. A corrected input day can also
affect a W1 or MN1 candle spanning a larger interval.

## Incremental writes and checkpoints

```mermaid
flowchart TD
    Scan["Scan native input"] --> Changed{"New or changed source days?"}
    Changed -->|Yes| Publish["Publish tick partitions"]
    Changed -->|No| Pending["Check pending candle source days"]
    Publish --> Pending
    Pending --> Candles["Rebuild required candle intervals"]
    Candles --> Mark["Record completed synchronization"]
    Mark --> Verify["Inspect and verify"]
```

The converter tracks source fingerprints, committed tick revisions and
per-series candle synchronization. Unchanged source days are skipped.
A late correction is processed according to its changed input, and
affected candles are recalculated. Successful empty or sparse candle
corrections can retire stale candle rows.

A fingerprint captures paths and file metadata; it is not a universal proof
that provider files have never been modified. Keep source files under
controlled acquisition and validate inputs when integrity is in doubt.

Source scan years and exact output work differ: a new timeframe or a pending
weekly/monthly correction may require data beyond one source day. Do not treat
a request to repair one day as a guarantee that no associated series is touched.

On interruption, preserve previously committed work and rerun the same normal
update. Do not delete the catalog or individual containers to resume.

## Performance controls

The converter supports multiple symbol workers or parallel preparation of
candles/compression within a symbol. Choose a bounded strategy; the
configuration rejects simultaneous multi-symbol and intra-symbol worker
pools larger than one.

| Option | Meaning |
| --- | --- |
| `--symbol-workers` | Number of independent symbol jobs (1–32). Default 1. |
| `--symbol-executor` | process or thread. |
| `--candle-workers` | Within-symbol candle worker count (1–32). |
| `--candle-job-days` | Coarse candle job span (1–31); default 10. |
| `--candle-executor` | process or thread. |
| `--compression-workers` | Within-symbol compression worker count (1–32). |
| `--compression-job-chunks` | Chunks per compression job (1–64). Default 16. |
| `--batch-size` | Number of input records per read batch (default 131072). |

For several instruments, a conservative illustrative setup is:

```bash
mt5-convert update \
  --input-dir "$MT5_ROOT/Dukascopy" --store-dir "$MT5_STORE" \
  --source dukascopy --symbols EURUSD,GBPUSD \
  --start-year 2025 --end-year 2025 --type all \
  --timeframes M1,M5,M15,H1 \
  --symbol-workers 2 --candle-workers 1 --compression-workers 1
```

This is not a recommended fixed optimum; performance depends on CPU,
memory, disk and input. For one symbol keep symbol workers at one and
tune intra-symbol worker counts instead. Avoid uncontrolled parallel jobs
against the same data and measure without interfering with production use.

## Verify the result

```bash
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
mt5-convert storage --store-dir "$MT5_STORE"
```

Check provider identities, active series, records, revision and any pending
coverage in Data Manager. Status is a series/storage inventory and not a
full expected-date report. Verification checks internal structure and
payloads, not the completeness of provider history.

See [validation](validation.md) and [maintenance](maintenance.md).
