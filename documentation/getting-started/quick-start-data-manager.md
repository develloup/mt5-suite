# Prepare data with Data Manager

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Use the graphical MarketForge Data Manager to download and convert a small
historical interval into MarketStore. This example uses Dukascopy, the
provider selected in the v1.1.0 Data Manager GUI.

## 1. Open Data Manager

Use the desktop or Start Menu shortcut, or run:

```text
mt5-data-manager
```

The GUI uses your configured Python environment, unlike the native simulator.
When using MarketForge Terminal, the following alternatives explicitly
select the managed paths.

Linux/Bash:

```bash
mt5-data-manager --root-dir "$MT5_ROOT" --native-dir "$MT5_ROOT/Dukascopy" --store-dir "$MT5_STORE"
```

Windows/cmd.exe:

```bat
mt5-data-manager --root-dir "%MT5_ROOT%" --native-dir "%MT5_ROOT%\Dukascopy" --store-dir "%MT5_STORE%"
```

## 2. Choose the instrument and date range

1. Select **Dukascopy** as the provider.
2. Check **Native data** (raw archive) and **MarketStore** (converted data)
   paths.
3. Enable **Include available provider instruments** if EURUSD is not yet
   present in the local archive or inventory.
4. Click **Load instruments**.
5. Find and select EURUSD. Make sure that only the intended instrument is
   selected.
6. Set **From (UTC)** to 1 July 2025 and **To (UTC)** to 3 July 2025.
7. Select M1 and M5 under **Candle timeframes**. Tick data are also required
   for the backtest.

Keep **Download closed days only** disabled for this normal historical
download.

## 3. Inspect and update

Click **Check coverage** to inspect raw and store coverage for the interval
and selected series.

The actions have different purposes:

| Action | Effect |
| --- | --- |
| Download | Acquire missing raw source data. |
| Update | Convert raw data into the prepared MarketStore. |
| Download / Update | Combine downloading with conversion. |

Click **Download / Update** for the selected instrument. Review the
confirmation dialog, then the progress bar and **Job log**. Conversion
can scan existing native data for the corresponding calendar year; the
GUI's inspected date range is not a promise that conversion will only touch
those exact files.

## 4. Verify the result

Check coverage again and inspect:

- **Data inventory (all years)** for the instrument's stored data series.
- **Series (checked period)** for the selected interval.
- **Daily coverage** for native coverage, converted ticks and pending candles.
- **Job log** for reported warnings and unresolved requests.

The requested July 2 session must have converted ticks and the selected
candle data before the simulation. A provider instrument listed in the UI is
not evidence that data have been acquired. If data are missing, resolve
the provider/date issue rather than treating an incomplete run as success.

Optionally run the CLI's read-only store checks from the same MarketForge
Terminal:

Linux/Bash:

```bash
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
```

Windows/cmd.exe:

```bat
mt5-convert status --store-dir "%MT5_STORE%" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "%MT5_STORE%"
```

The store verification checks the store's internal consistency; it cannot
establish that a provider supplied every desired market observation.
Continue with [first backtest](quick-start-backtest.md).
