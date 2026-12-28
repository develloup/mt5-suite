# Research commands

The released research tool has two query interfaces. Do not mix classic query input with MRQL or JSON-v2 query input. See [classic research](../research/classic.md), [MRQL](../research/mrql.md) and [result contracts](../research/results.md). There are no bundled project-private research definitions in the release; supply your own input.

## `mt5-research`

Run classic research, studies, diagnostics and the MRQL/JSON-v2 query interface. Query operations are nested under the query subcommand.

```text
mt5-research [-h]
                    {query,run,study,summarize-study,audit-ml-labels,analyze-segments,validate-segments,analyze-execution,compare-direction-retracement,demo,sec-status}
                    ...
```

See [cli](../research/cli.md) for context and examples.

### `mt5-research demo`

Run a deterministic synthetic discovery demonstration without requiring project-private queries.

```text
mt5-research demo [-h] --output OUTPUT
```

### `mt5-research run`

Execute the classic query interface using the selected query definition and input.

```text
mt5-research run [-h] --query QUERY [--candle-file CANDLE_FILE]
                        [--store-dir STORE_DIR] [--source SOURCE]
                        [--revision REVISION] [--timeframe TIMEFRAME]
                        [--tick-file TICK_FILE] [--sec-root SEC_ROOT] --output
                        OUTPUT
```

### `mt5-research study`

Run a configured study across its cases and symbols.

```text
mt5-research study [-h] --study STUDY --store-dir STORE_DIR --source
                          SOURCE [--revision REVISION] [--timeframe TIMEFRAME]
                          [--sec-root SEC_ROOT] --output OUTPUT [-j JOBS]
                          [--continue-on-error]
```

### `mt5-research summarize-study`

Aggregate existing study output.

```text
mt5-research summarize-study [-h] --input INPUT
```

### `mt5-research analyze-segments`

Analyze persisted hypothesis segments.

```text
mt5-research analyze-segments [-h] --input INPUT --horizon HORIZON
                                     [--min-samples MIN_SAMPLES]
```

### `mt5-research validate-segments`

Perform temporal validation of persisted segments.

```text
mt5-research validate-segments [-h] --input INPUT --horizon HORIZON
                                      [--min-samples MIN_SAMPLES]
```

### `mt5-research analyze-execution`

Evaluate execution diagnostics including fixed-horizon expectancy.

```text
mt5-research analyze-execution [-h] --input INPUT --horizon HORIZON
                                      [--cost-bp COST_BP] [--top TOP]
```

### `mt5-research compare-direction-retracement`

Compare impulse direction and retracement segments.

```text
mt5-research compare-direction-retracement [-h] --input INPUT --horizon
                                                  HORIZON [--cost-bp COST_BP]
```

### `mt5-research audit-ml-labels`

Audit research labels and optional market-data parity using the supplied dataset and signals.

```text
mt5-research audit-ml-labels [-h] --dataset-dir DATASET_DIR --signals
                                    SIGNALS --output OUTPUT
                                    [--store-dir STORE_DIR] [--source SOURCE]
                                    [--revision REVISION] [--symbol SYMBOL]
                                    [--horizon {15m,30m,1h}]
                                    [--suspect-utc-hours SUSPECT_UTC_HOURS [SUSPECT_UTC_HOURS ...]]
                                    [--max-events MAX_EVENTS]
```

### `mt5-research sec-status`

Inspect cached SEC data availability for an identifier.

```text
mt5-research sec-status [-h] --sec-root SEC_ROOT --identifier
                               IDENTIFIER
```

### `mt5-research query validate`

Validate MRQL or JSON-v2 query input.

```text
mt5-research query validate [-h] --file FILE [--output OUTPUT]
```

### `mt5-research query explain`

Explain the query definition without executing the data search.

```text
mt5-research query explain [-h] --file FILE [--output OUTPUT]
```

### `mt5-research query capabilities`

Inspect the query engine's declared capabilities.

```text
mt5-research query capabilities [-h] [--output OUTPUT]
```

### `mt5-research query run`

Execute a query against the specified store.

```text
mt5-research query run [-h] --file FILE --store-dir STORE_DIR
                              [--source SOURCE] [--revision REVISION]
                              [--output OUTPUT]
```

### `mt5-research query discover`

Execute discovery using the selected query definition and store.

```text
mt5-research query discover [-h] --file FILE --store-dir STORE_DIR
                                   [--source SOURCE] [--revision REVISION]
                                   [--output OUTPUT]
```

### `mt5-research query compare`

Compare query results with the supported input options.

```text
mt5-research query compare [-h] [--file FILE] [--left LEFT]
                                  [--right RIGHT] [--output OUTPUT]
```
