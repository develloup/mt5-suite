# First ML experiment

This tutorial uses independently generated M1 candle data in a new
disposable directory. It exercises the standalone Common-Py
feature, label, dataset, splitting, preprocessing and sequence
tools without any proprietary definitions or downloaded data.
The synthetic prices do not represent a tradable instrument.

## Generate 180 candles

Save as `make_candles.py`:

```python
import csv
from datetime import datetime, timedelta, timezone
from math import sin

start = datetime(2025, 7, 2, tzinfo=timezone.utc)
with open("candles.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["time", "bid_open", "bid_high", "bid_low", "bid_close"])
    for i in range(180):
        opening = 100.0 + 0.02 * i + 0.4 * sin(i / 5)
        closing = opening + 0.08 * sin(i / 3)
        high = max(opening, closing) + 0.03
        low = min(opening, closing) - 0.03
        writer.writerow([
            (start + timedelta(minutes=i)).isoformat(),
            f"{opening:.6f}", f"{high:.6f}",
            f"{low:.6f}", f"{closing:.6f}",
        ])
```

```bash
python make_candles.py
```

Only bid OHLC is included because the sample features use bid prices.
For real experiments use a complete compatible candle extract
from the [MarketStore data layer](../market-data/access.md) with
the necessary bid/ask and activity fields. A MarketStore directory
is not itself a standalone candle input file.

## Use an existing MarketStore instead

For a real experiment, use the same commands with a candle
file extracted from a pinned, compatible store. The following
example uses the separate [Research tutorial](../research/workflow.md)
store, so it remains independent of real research data.
Run in that tutorial's workspace; this writes a different
candle file and is not the 180-row example input above.

```python
from datetime import datetime, timezone

import pandas as pd
from mt5_trading_common.market_store.reader import MarketStoreReader

start = int(datetime(2025, 7, 2, tzinfo=timezone.utc).timestamp() * 1000)
end = start + 24 * 60 * 1000
with MarketStoreReader("ResearchStore") as reader:
    blocks = [
        pd.DataFrame.from_records(block)
        for block in reader.iter_candles("synthetic", "TESTFX", "M1", start, end)
    ]
    if not blocks:
        raise ValueError("No matching candles")
    frame = pd.concat(blocks, ignore_index=True)
    frame["time"] = pd.to_datetime(frame["time_msc"], unit="ms", utc=True)
    frame.to_parquet("research-candles.parquet", index=False)
    print("Store revision:", reader.revision, "candles:", len(frame))
```

Record the reported revision alongside the exported file. To
reproduce the extraction, reopen with that retained revision.
The example uses UTC candles; use the calendar-aware provider
for alternative calendar semantics. Export only the necessary
range; for large extracts, process batches rather than loading
unbounded history into memory. For the remainder of this ML
tutorial, continue using the generated 180-row candles.csv.

## Define features and labels

Save as `features.yaml`:

```yaml
items:
  - id: last_change
    factory: feature.return
    params:
      period: 1
      source: bid_close
  - id: smooth_price
    factory: feature.ema
    params:
      period: 4
      source: bid_close
```

Save as `labels.yaml`:

```yaml
items:
  - id: next_change
    factory: label.future_return
    params:
      horizon: 2
      source: bid_close
      normalize: return
```

```bash
mt5-generate-features --input candles.csv --config features.yaml --output features.csv
mt5-generate-labels --input candles.csv --config labels.yaml --output labels.csv
```

There are still 180 timestamped rows in each output. The first
three rows have unavailable EMA values; the last two rows have
no two-bar future return. Those missing values are expected.

## Assemble the dataset

Save as `dataset.yaml`:

```yaml
columns:
  candles: []
  features: [last_change, smooth_price]
  labels: [next_change]
dropna: features_and_labels
```

```bash
mt5-generate-training-dataset --candles candles.csv --features features.csv \
  --labels labels.csv --config dataset.yaml --output dataset.csv
```

The candle timestamps form the join base, with only the requested
feature and label columns retained; incomplete rows are dropped.
This yields 175 complete rows. Keep the target column separate
from the features during model fitting.

## Split by time

Save as `split.yaml`:

```yaml
factory: split.chronological
params:
  train: {from: "2025-07-02T00:00:00Z", until: "2025-07-02T00:59:00Z"}
  validation: {from: "2025-07-02T01:00:00Z", until: "2025-07-02T01:59:00Z"}
  test: {from: "2025-07-02T02:00:00Z", until: "2025-07-02T02:59:00Z"}
  purge_bars: 2
```

```bash
mt5-split-training-dataset --input dataset.csv --config split.yaml \
  --output-dir splits --format csv
```

The split uses inclusive time boundaries. Purging drops the last
two retained rows of train and validation in this example. Because
the synthetic series is contiguous and the label has exactly a
two-bar look-ahead, these purges prevent its forward targets from
reaching the next split. For irregular or sampled datasets check
actual target availability instead of assuming row counts equal time.

## Fit preprocessing

Save as `preprocess.yaml`:

```yaml
preprocessing:
  - factory: preprocessing.standard_scaler
    params:
      columns: features
```

```bash
mt5-preprocess-training-dataset --train splits/train.csv \
  --validation splits/validation.csv --test splits/test.csv \
  --config preprocess.yaml --feature-columns last_change smooth_price \
  --output-dir prepared --format csv
```

The scaler learns parameters from train only. These parameters
are reused for validation and test. `prepared/preprocessing_state.json`
stores the fitted state. Do not fit another scaler on test.

Expected split sizes are 55 training rows, 58 validation rows and
58 test rows. Check the CLI counts and open the CSVs before
continuing. The deliberately tiny sample only demonstrates mechanics.

## Optional next steps

Use the [tabular trainer](training.md) to fit a small independently
specified model if the required ML dependency is installed.
For sequence preparation, continue to [sequence models](sequences.md).
Training results from these synthetic candles are not useful estimates
of trading performance.

The standalone training commands write their own artifact layout.
For subsequent prediction using the canonical loader, use a
[compatible canonical artifact](export.md), not an assumed direct
link between these standalone commands.
