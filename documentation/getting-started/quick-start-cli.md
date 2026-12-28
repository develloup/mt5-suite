# Prepare data with CLI commands

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

This alternative uses the same workspace and date interval as the
[Data Manager workflow](quick-start-data-manager.md). Run these commands
inside MarketForge Terminal for v1.1.0, where the workspace variables have
already been initialized.

## Linux (Bash)

### 1. Download raw ticks

```bash
mt5-download-dukascopy-ticks \
  --instrument EURUSD \
  --from 2025-07-01 --to 2025-07-03 \
  --output "$MT5_ROOT/Dukascopy"
```

The downloader accepts inclusive UTC dates. On success, the native archive
contains the downloaded daily Parquet files (under the symbol and year) and
associated source/layout and coverage metadata.

### 2. Convert ticks and candles

```bash
mt5-convert update \
  --input-dir "$MT5_ROOT/Dukascopy" \
  --store-dir "$MT5_STORE" \
  --source dukascopy --symbol EURUSD \
  --start-year 2025 --end-year 2025 \
  --type all --timeframes M1,M5
```

The year limits bound the source conversion scan. If the archive already
contains other EURUSD dates in 2025, they may also be processed. To isolate
an example from existing data, use a separate workspace rather than deleting
existing files.

### 3. Inspect and verify

```bash
mt5-status-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" --symbols EURUSD --from 2025-07-01 --to 2025-07-03
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
```

## Windows (cmd.exe)

Run in MarketForge Terminal, not PowerShell. Use caret (`^`) continuation
with no trailing spaces after the caret.

```bat
mt5-download-dukascopy-ticks ^
  --instrument EURUSD ^
  --from 2025-07-01 --to 2025-07-03 ^
  --output "%MT5_ROOT%\Dukascopy"
```

```bat
mt5-convert update ^
  --input-dir "%MT5_ROOT%\Dukascopy" ^
  --store-dir "%MT5_STORE%" ^
  --source dukascopy --symbol EURUSD ^
  --start-year 2025 --end-year 2025 ^
  --type all --timeframes M1,M5
```

```bat
mt5-status-dukascopy-ticks --root-dir "%MT5_ROOT%\Dukascopy" --symbols EURUSD --from 2025-07-01 --to 2025-07-03
mt5-convert status --store-dir "%MT5_STORE%" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "%MT5_STORE%"
```

## Check before continuing

The provider download and conversion are separate operations. The
download does not itself populate MarketStore. The conversion creates
or updates the store using native input metadata and records the relevant
source identity.

Check the downloader return status and coverage. A partial download (exit
code 3) needs inspection of the unresolved days. Do not assume that a
completed conversion repaired gaps in the raw input.

The store must have converted ticks for EURUSD on the simulation day and
the required M1/M5 series. Use the Data Manager daily coverage view if
the CLI's aggregate status is insufficient to identify an individual date.
Continue with [first backtest](quick-start-backtest.md).
