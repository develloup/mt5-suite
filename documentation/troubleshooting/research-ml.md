# Diagnosing research queries

## Separate query correctness from market inputs

Start with the deterministic demo in an unused directory:

```bash
mt5-research demo --output ./research-demo-check
```

This tests the research application without requiring a private strategy or a production store. It does not test the actual historical input or your own query language definition. For an independent query example, use the synthetic fixture in [first research experiment](../research/workflow.md).

## Query definition is rejected

For your own MRQL definition (replace the file name as needed):

```bash
mt5-research query validate --file demo.mrql
mt5-research query explain --file demo.mrql
mt5-research query capabilities
```

| Diagnostic | Investigate |
| --- | --- |
| Syntax or field error | Supported MRQL syntax or JSON-v2 schema, identifiers and expression argument types |
| Unknown object/event/metric | Capability report and released [objects](../research/objects.md), [events](../research/events.md), [expressions](../research/expressions.md) |
| Invalid context | Required symbol, timeframe, period and supported market context |
| Unavailable adapter | Capability report; distinguish validation from actual execution |
| Wrong input format | Classic query vs MRQL or JSON-v2 query |

The explanation describes the query plan, not actual database performance or observed matches. Do not retry an identical invalid query repeatedly against a larger store.

## Valid query fails during execution

Check the resolved store, source and instrument, required data series and range. Compare the query's context to actual converted coverage using [market data diagnostics](data-simulation.md). Keep the selected revision fixed when performing comparisons.

Example for an existing MRQL SELECT and prepared store:

```bash
mt5-research query run --file demo.mrql --store-dir "$MT5_STORE" \
  --source dukascopy --output demo-result.json
```

Choose a unique output and the actual source for your query. If the classic interface instead expects a query file and output directory, use `mt5-research run` with that interface's parameters. Do not interchange `--query` and `--file`.

## Run completes but results are empty

Inspect the result, not only the exit status.

| Evidence | Possible cause | Check |
| --- | --- | --- |
| No or very few input candles | Source, timeframe or time range wrong | Store status and actual data identity |
| Candles loaded, none in event period | Context interval mismatch | Candle opening timestamps and selected dates |
| Few pattern matches | Conditions restrictive or required history not ready | Reduce query to the anchor/pattern and inspect counts |
| Pattern matches but WHERE matches few | Additional filter excludes events | Add conditions one at a time; keep original result |
| Events exist but few forward samples | Insufficient follow-up data or eligible future observations | Horizon definitions and input coverage after anchor |
| Null statistic | Statistic unavailable for eligible samples | Inspect sample count and metric contract; do not replace null by zero |
| Groups missing | No eligible events in requested group | Verify grouping expression and population |

An experiment with no eligible events may be a valid result. It is not automatically a software failure. Use a simple query with a known synthetic expected observation to determine whether the engine or hypothesis is at issue.

## Two results disagree

Compare `query_sha256`, resolved `data` identity, source/revision, timeframe, anchor period, event and horizon sample counts, grouping and metric definitions. Only comparing reported mean values can hide a changed population.

Compare compatible saved results:

```bash
mt5-research query compare --left left.json --right right.json \
  --output comparison.json
```

The comparator uses saved outputs; it does not rerun market data. Discovery result, classic run directory, ordinary SELECT result and study summary use different contracts.

## Studies and specialized analyses

If a multi-case study fails, reproduce the single failing case and symbol. Inspect its actual definition, period and data first. Verify requested horizons and required persisted input records before running segment/validation or execution diagnostics. Continue-on-error does not make an incomplete aggregation a complete study.

For cached SEC inputs, use the documented `sec-status` query and check identifier and cache root; price data coverage does not establish SEC availability.

Review [classic research](../research/classic.md), [studies](../research/studies.md), [discovery](../research/discovery.md), [analysis](../research/analysis.md) and [results](../research/results.md) for the corresponding output contract. Preserve query definitions and hashes privately; share a minimal synthetic query when reporting issues.
