# Your first market data

Acquire a small data interval, convert it into MarketStore and
verify that the actual consumer can read the stored observations.
The data path is shared by research, pipeline and simulator tools.

## Choose a data source

| Path | When to use it |
| --- | --- |
| Dukascopy / Data Manager | You want to run the historical EURUSD backtest |
| CLI downloader and converter | You want reproducible command-line data preparation |
| Synthetic native CSV archive | You want an offline introduction with known row counts |

The native archive is the input to conversion, not the runtime
MarketStore. Keep them separate. Verify available disk space
and the actual workspace paths first.

## Historical path — EURUSD, July 2025

Start with the exact settings in
[Prepare data with Data Manager](../getting-started/quick-start-data-manager.md):

- provider: Dukascopy
- instrument: EURUSD
- UTC dates: July 1–3, 2025
- converted candle timeframes: M1 and M5
- converted ticks: required for simulation

In Data Manager load the instruments, check coverage, select only
EURUSD and run **Download / Update**. The download acquires raw
data, and the conversion updates the indexed store. Monitor the job
log; do not treat the presence of the instrument in the inventory
as proof that all requested series exist.

For the equivalent CLI procedure follow
[Prepare data with CLI commands](../getting-started/quick-start-cli.md).
For Bash in the initialized managed environment, the acquisition and
conversion commands are:

```bash
mt5-download-dukascopy-ticks --instrument EURUSD \
  --from 2025-07-01 --to 2025-07-03 \
  --output "$MT5_ROOT/Dukascopy"

mt5-convert update --input-dir "$MT5_ROOT/Dukascopy" \
  --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD \
  --start-year 2025 --end-year 2025 --type all --timeframes M1,M5
```

This assumes the managed store exists. For a new store, follow
[Import and conversion](../market-data/import-conversion.md) for
explicit creation. Conversion scans the requested calendar years,
not merely the three downloaded dates; use a separate workspace
for isolation.

Verify the native and converted coverage:

```bash
mt5-status-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD --from 2025-07-01 --to 2025-07-03
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
```

No universal tick count is prescribed for real provider data.
Check that July 2 contains observations and the required timeframe.
A provider's closure/empty result and conversion failure require
different actions. See [Availability](../market-data/availability.md).

## Offline path — a known synthetic archive

Use a fresh directory, for example:

```bash
mkdir offline-market-data
cd offline-market-data
```

Copy the independent `make_sample.py` from
[First research experiment: create a synthetic archive](../research/workflow.md).
Run the script and the documented conversion command to create your
own `ResearchStore`. This store has 48 ticks and 24 M1 candles
for TESTFX on July 2, 2025, using the source key `synthetic`.

It is not a suitable EURUSD tick dataset for the bundled trading
EA. It is ideal for checking indexed access and the MRQL tutorial.
Do not place it inside your production store.

## Verify the consumer view

In the offline directory save as `inspect_store.py`:

```python
from datetime import datetime, timezone
from mt5_trading_common.market_store.reader import MarketStoreReader

start = int(datetime(2025, 7, 2, tzinfo=timezone.utc).timestamp() * 1000)
end = start + 24 * 60 * 1000

with MarketStoreReader("ResearchStore") as reader:
    ticks = sum(len(b) for b in reader.iter_ticks(
        "synthetic", "TESTFX", start, end
    ))
    candles = sum(len(b) for b in reader.iter_candles(
        "synthetic", "TESTFX", "M1", start, end
    ))
    print("revision:", reader.revision)
    print("ticks:", ticks, "candles:", candles)
    assert ticks == 48
    assert candles == 24
```

```bash
python inspect_store.py
```

The read uses half-open UTC millisecond intervals. These assertions
apply only to the 24-minute synthetic dataset, not real FX data.
Record the actual revision if you intend to reopen the same
snapshot. For another timeframe or source, use the actual series
keys and the supported calendar API rather than editing the catalog.

## Next steps

- Real EURUSD data: [Your first backtest](backtest.md).
- Synthetic TESTFX store: [Your first research query](research.md).
- Python extraction: [MarketStore access](../market-data/access.md).
- Data maintenance: [Export and maintenance](../market-data/maintenance.md).

A successful verification establishes the tested series' availability
and storage consistency. It cannot certify every provider observation
or establish a trading strategy's quality.
