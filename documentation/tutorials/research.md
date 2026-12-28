# Your first research query

Research is a separate workflow from trading simulation. It
measures explicitly defined properties of a historical dataset.
This example asks about completed candle ranges, without
an EA or a model.

## Start with the known dataset

In the offline workspace from [Your first market data](market-data.md)
you should have:

```text
NativeResearch/
ResearchStore/
make_sample.py
inspect_store.py
```

The input contains TESTFX, source synthetic, M1, on July 2, 2025.
Verify the converted store with the inspection script (48 ticks,
24 candles). If you have not created it, follow the full
[First research experiment](../research/workflow.md).

## Define and run a question

Save as `ranges.mrql`:

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS samples, mean(Candle.range) AS mean_range
ON Candle.completed;
```

```bash
mt5-research query validate --file ranges.mrql --output ranges.json
mt5-research query explain --file ranges.mrql
mt5-research query run --file ranges.mrql --store-dir ./ResearchStore \
  --output ranges-result.json
```

Validation converts the specification to its normalized representation;
explain inspects its semantics. Run executes on the selected dataset.

Expected counts are 23 sampled completed candles. The last of the
24 stored bar intervals ends precisely at the exclusive context
end, so its completion event is outside the queried event range.
The average candle range is approximately 0.0001 in price units.

```python
import json
from pathlib import Path

result = json.loads(Path("ranges-result.json").read_text())
print("events:", result["events"])
print("samples:", result["metrics"]["samples"])
print("mean range:", result["metrics"]["mean_range"])
assert result["events"] == 23
assert result["metrics"]["samples"] == 23
assert abs(result["metrics"]["mean_range"] - 0.0001) < 1e-10
```

This numerical check illustrates the difference between stored
rows and eligible events. A different time range or source need
not produce the same count.

## Take a second measurement

Use the forward-outcome query from the
[research workflow](../research/workflow.md) to compare 1m and 2m
horizons. Keep the same input context and use a distinct result
file, `forward-result.json`. Read each horizon's usable sample
count, not merely the event count. Outcomes require sufficient
future data and do not include execution costs.

Keep the query, normalized definition, result and chosen store
revision together. They represent different evidence: the source
states the question and the result describes the selected observations.

## Continue to an independent experiment

Before changing the market or timeframe, study
[MRQL language](../research/mrql.md),
[Contexts](../research/context.md) and
[Events, horizons and outcomes](../research/events.md).
For reusable research without shell commands see
[Research Python API](../research/python-api.md).

The workflow can suggest questions for further analysis, but
does not generate a deployable model or an automatically
executable trading strategy.
