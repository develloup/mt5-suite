# First research experiment

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

This tutorial uses the v1.1.0 research and market-data tools.
Follow the [installation chapter](../getting-started/index.md) first.
Use a fresh disposable working directory: the examples write files
and create a separate MarketStore. They need no downloaded provider data.

## Start with the built-in demo

```bash
mt5-research demo --output ./demo-result
```

The deterministic demo exercises the classic research engine using
generated observations. Read `demo-result/report.txt` for an overview,
then inspect `manifest.json` and `market-profile.json`. No common data
directory or private query repository is needed. The output is useful
for understanding the format, not for estimating real market returns.

## Create a synthetic archive

For MRQL, generate a small archive of 48 ticks across 24 one-minute
buckets. Save the following as `make_sample.py` in the disposable
directory. `TESTFX` is a fictitious instrument; prices deliberately
vary to make the examples easy to inspect.

```python
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

root = Path("NativeResearch")
data = root / "TESTFX" / "2025"
data.mkdir(parents=True, exist_ok=True)
metadata = {
    "schema_version": 1,
    "kind": "ticks",
    "source": "synthetic",
    "layout": {
        "type": "symbol-year-day",
        "symbol_directory": "{symbol}",
        "year_directory": "{year}",
        "file_pattern": "{date}.{format}",
        "date_format": "%m.%d",
    },
    "formats": {"default": "csv", "available": ["csv"]},
}
(root / "marketdata.json").write_text(json.dumps(metadata), encoding="utf-8")
start = datetime(2025, 7, 2, tzinfo=timezone.utc)
with (data / "07.02.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["time", "bid", "ask"])
    for minute in range(24):
        base = 1.10 + ((minute % 5) - 2) * 0.0001
        for second in (0, 30):
            bid = base + (0.0001 if minute % 2 == 0 else -0.0001) * (second != 0)
            ts = start + timedelta(minutes=minute, seconds=second)
            writer.writerow([ts.isoformat(), f"{bid:.5f}", f"{bid + 0.0002:.5f}"])
```

```bash
python make_sample.py
mt5-convert update --input-dir ./NativeResearch \
  --store-dir ./ResearchStore --create --source synthetic \
  --symbol TESTFX --start-year 2025 --end-year 2025 \
  --type all --timeframes M1 --candle-workers 1 --compression-workers 1
mt5-convert status --store-dir ./ResearchStore --source synthetic --symbol TESTFX
mt5-convert verify --store-dir ./ResearchStore
```

Do not use `--create` against an existing store. See
[external input registration](../market-data/native-inputs.md) for
the native format. Conversion should yield 48 tick records and 24 M1 candles.

## Define the question

Save this independent MRQL query as `ranges.mrql`:

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS samples, mean(Candle.range) AS mean_range
ON Candle.completed;
```

Validate, inspect and execute:

```bash
mt5-research query validate --file ranges.mrql --output ranges.json
mt5-research query explain --file ranges.mrql
mt5-research query run --file ranges.mrql --store-dir ./ResearchStore \
  --output ranges-result.json
```

The query measures the average price range of completed candles,
not future performance. `events` and `metrics.samples` should both
be 23: the last candle completes at the exclusive end of the context.
`mean_range` should be approximately 0.0001, in price units.

The normalized `ranges.json` is a query definition, whereas
`ranges-result.json` contains an execution result. The normalized
definition can be supplied to `query run` in place of MRQL text.

## Run a forward query next

Save as `forward.mrql`:

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS events, mean(Future.return_bp) AS mean_return,
       probability(Future.direction = UP) AS up_fraction
ON Candle.completed
HORIZONS 1m, 2m;
```

```bash
mt5-research query run --file forward.mrql --store-dir ./ResearchStore \
  --output forward-result.json
```

Inspect the result's event counts and per-horizon counts independently.
Each forward outcome requires contiguous future candles. The statistics
are computed using bid OHLC and do not account for transaction costs.

Continue with [contexts](context.md), [expressions](expressions.md),
[events and horizons](events.md), and [results](results.md).
