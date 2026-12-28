# Market data commands

These are the v1.1.0 entry points for acquisition, conversion, inspection and maintenance. The syntax blocks use the released parser notation: square brackets mark optional arguments and braces enumerate choices. They are not literal shell commands. Start with `mt5-convert --help` or `mt5-convert update --help`. For normal use, prefer [Data Manager](../market-data/data-manager.md) or the [import and conversion workflow](../market-data/import-conversion.md). Destructive maintenance requires both `--apply` and `--offline`; stop other store consumers first. Read [maintenance](../market-data/maintenance.md) before applying changes to existing storage.

## `mt5-data-manager`

Launch the graphical data-management application. Use the root/store settings to select the same prepared store used by the simulator.

```text
mt5-data-manager [-h] [--version] [--root-dir ROOT_DIR]
                        [--store-dir STORE_DIR] [--native-dir NATIVE_DIR]
                        [--source {dukascopy}]
```

See [data manager](../market-data/data-manager.md) for context and examples.

## `mt5-sync-instruments`

Synchronize instrument configuration used by the data and simulator tools; review the target store and existing local overrides.

```text
mt5-sync-instruments [-h] [--store STORE] [--config CONFIG]
                            [--set-instrument SYMBOL GROUP DESCRIPTION | --map-source PROVIDER NATIVE SYMBOL | --rename-group OLD NEW]
```

See [instruments](../market-data/instruments.md) for context and examples.

## `mt5-convert`

Manage conversion and the prepared MarketStore through the subcommands below. Inspect status and coverage before maintenance.

```text
mt5-convert [-h]
                   {update,benchmark-v2-conversion,status,storage,verify,recover,gc,compact,maintain,export}
                   ...
```

See [import conversion](../market-data/import-conversion.md) for context and examples.

### `mt5-convert update`

Read native tick inputs and update prepared ticks/candles. Select the store deliberately and use creation options only for a new store.

```text
mt5-convert update [-h] [--store-dir STORE_DIR] [--input-dir INPUT_DIR]
                          [--source SOURCE] (--symbols SYMBOLS | --all)
                          [--start-year START_YEAR] [--end-year END_YEAR]
                          [--timeframes TIMEFRAMES] [--batch-size BATCH_SIZE]
                          [--candle-workers CANDLE_WORKERS]
                          [--candle-job-days CANDLE_JOB_DAYS]
                          [--candle-executor {process,thread}]
                          [--compression-workers COMPRESSION_WORKERS]
                          [--compression-job-chunks COMPRESSION_JOB_CHUNKS]
                          [--symbol-workers SYMBOL_WORKERS]
                          [--symbol-executor {process,thread}] [--create]
                          [--type {ticks,candles,all}]
```

### `mt5-convert benchmark-v2-conversion`

Measure conversion performance with a separate benchmark work area. The historical identifier below is the actual CLI spelling, not a public product version.

```text
mt5-convert benchmark-v2-conversion [-h] [--store-dir STORE_DIR]
                                           [--input-dir INPUT_DIR]
                                           [--source SOURCE]
                                           (--symbols SYMBOLS | --all)
                                           [--start-year START_YEAR]
                                           [--end-year END_YEAR]
                                           [--timeframes TIMEFRAMES]
                                           [--batch-size BATCH_SIZE]
                                           [--candle-workers CANDLE_WORKERS]
                                           [--candle-job-days CANDLE_JOB_DAYS]
                                           [--candle-executor {process,thread}]
                                           [--compression-workers COMPRESSION_WORKERS]
                                           [--compression-job-chunks COMPRESSION_JOB_CHUNKS]
                                           [--symbol-workers SYMBOL_WORKERS]
                                           [--symbol-executor {process,thread}]
                                           --benchmark-dir BENCHMARK_DIR
```

### `mt5-convert status`

Inspect catalog coverage for the requested selection.

```text
mt5-convert status [-h] [--store-dir STORE_DIR]
                          [--benchmark-dir BENCHMARK_DIR] [--source SOURCE]
                          [--symbols SYMBOLS] [--all]
```

### `mt5-convert storage`

Report storage information for the requested selection.

```text
mt5-convert storage [-h] [--store-dir STORE_DIR]
                           [--benchmark-dir BENCHMARK_DIR]
```

### `mt5-convert verify`

Check integrity of selected store data.

```text
mt5-convert verify [-h] [--store-dir STORE_DIR]
                          [--benchmark-dir BENCHMARK_DIR]
```

### `mt5-convert recover`

Inspect/recover interrupted store operations; review the dry run before using explicit apply.

```text
mt5-convert recover [-h] [--store-dir STORE_DIR]
                           [--benchmark-dir BENCHMARK_DIR]
                           [--apply | --dry-run] [--offline]
```

### `mt5-convert gc`

Inspect/remove eligible unused storage; review the dry run and use explicit apply only when intended.

```text
mt5-convert gc [-h] [--store-dir STORE_DIR]
                      [--benchmark-dir BENCHMARK_DIR] [--apply | --dry-run]
                      [--offline] [--retain-revisions RETAIN_REVISIONS]
```

### `mt5-convert compact`

Inspect/perform compaction; review the plan before applying and observe offline requirements.

```text
mt5-convert compact [-h] [--store-dir STORE_DIR]
                           [--benchmark-dir BENCHMARK_DIR]
                           [--apply | --dry-run] [--offline] [--fill FILL]
```

### `mt5-convert maintain`

Plan or run combined maintenance; check the selected store and apply options.

```text
mt5-convert maintain [-h] [--store-dir STORE_DIR]
                            [--benchmark-dir BENCHMARK_DIR]
                            [--apply | --dry-run] [--offline]
```

### `mt5-convert export`

Export ticks as portable files, selecting source, instrument and time interval.

```text
mt5-convert export [-h] [--store-dir STORE_DIR] --source SOURCE
                          --symbol SYMBOL --start-year START_YEAR --end-year
                          END_YEAR --out-dir OUT_DIR
                          [--format {csv,parquet,bin}]
                          [--partition {year,month,day}] [--revision REVISION]
                          [--batch-size BATCH_SIZE] [--overwrite]
```

## `mt5-download-dukascopy-ticks`

Download provider-native historical tick files into a raw archive. The selected instruments and dates do not automatically become converted data.

```text
mt5-download-dukascopy-ticks [-h] [-i SYMBOL [SYMBOL ...]]
                                    [--instruments-file INSTRUMENTS_FILE]
                                    [--dry-run] [--from START] [--to END]
                                    [-o OUT_DIR] [--list-instruments]
                                    [--search SEARCH] [--delete]
                                    [--node-package NODE_PACKAGE]
                                    [--npx-executable NPX_EXECUTABLE]
                                    [--batch-size BATCH_SIZE]
                                    [--pause-ms PAUSE_MS] [--retries RETRIES]
                                    [--retry-pause-ms RETRY_PAUSE_MS]
                                    [--timeout TIMEOUT]
                                    [--buffer-size BUFFER_SIZE]
                                    [--availability-file AVAILABILITY_FILE | --ignore-availability]
                                    [--validate-availability]
                                    [--update-closed]
```

See [dukascopy](../market-data/dukascopy.md) for context and examples.

## `mt5-update-dukascopy-ticks`

Update an existing raw Dukascopy archive; use availability settings and status to distinguish missing, closed and unavailable days.

```text
mt5-update-dukascopy-ticks [-h] --root-dir ROOT_DIR
                                  [--symbols SYMBOLS [SYMBOLS ...]]
                                  [--from START] [--to END]
                                  [--node-package NODE_PACKAGE]
                                  [--npx-executable NPX_EXECUTABLE]
                                  [--batch-size BATCH_SIZE]
                                  [--pause-ms PAUSE_MS] [--retries RETRIES]
                                  [--retry-pause-ms RETRY_PAUSE_MS]
                                  [--timeout TIMEOUT]
                                  [--availability-file AVAILABILITY_FILE | --ignore-availability]
                                  [--validate-availability] [--dry-run]
                                  [--update-closed]
```

See [dukascopy](../market-data/dukascopy.md) for context and examples.

## `mt5-status-dukascopy-ticks`

Inspect raw archive coverage and provider availability rather than prepared-store coverage.

```text
mt5-status-dukascopy-ticks [-h] --root-dir ROOT_DIR
                                  [--symbols SYMBOLS [SYMBOLS ...]]
                                  [--from START] [--to END]
                                  [--availability-file AVAILABILITY_FILE | --ignore-availability]
                                  [--validate-availability]
```

See [availability](../market-data/availability.md) for context and examples.

## `mt5-list-dukascopy-symbols`

List provider symbols, optionally filtered; use the provider's actual identifiers.

```text
mt5-list-dukascopy-symbols [-h] [--filter FILTER]
```

See [dukascopy](../market-data/dukascopy.md) for context and examples.

## `mt5-migrate-dukascopy-symbol-paths`

Migrate existing raw archive symbol paths; inspect the options and protect the archive before changing layout.

```text
mt5-migrate-dukascopy-symbol-paths [-h] --base-dir BASE_DIR [--db DB]
                                          [--dry-run]
```

See [dukascopy](../market-data/dukascopy.md) for context and examples.

## `mt5-download-histdata-ticks`

Acquire HistData tick input in its separate native archive.

```text
mt5-download-histdata-ticks [-h] --root-dir ROOT
                                   [--instrument INSTRUMENT]
                                   [--symbols SYMBOLS [SYMBOLS ...]]
                                   [--from START] [--to END]
                                   [--current-month-interval-hours CURRENT_MONTH_INTERVAL_HOURS]
                                   [--request-delay REQUEST_DELAY] [--force]
                                   [--dry-run]
                                   [{download,update,status}]
```

See [other sources](../market-data/other-sources.md) for context and examples.

## `mt5-update-histdata-ticks`

Update an existing HistData archive.

```text
mt5-update-histdata-ticks [-h] --root-dir ROOT
                                 [--instrument INSTRUMENT]
                                 [--symbols SYMBOLS [SYMBOLS ...]]
                                 [--from START] [--to END]
                                 [--current-month-interval-hours CURRENT_MONTH_INTERVAL_HOURS]
                                 [--request-delay REQUEST_DELAY] [--force]
                                 [--dry-run]
                                 [{download,update,status}]
```

See [other sources](../market-data/other-sources.md) for context and examples.

## `mt5-status-histdata-ticks`

Inspect the HistData archive's coverage.

```text
mt5-status-histdata-ticks [-h] --root-dir ROOT
                                 [--instrument INSTRUMENT]
                                 [--symbols SYMBOLS [SYMBOLS ...]]
                                 [--from START] [--to END]
                                 [--current-month-interval-hours CURRENT_MONTH_INTERVAL_HOURS]
                                 [--request-delay REQUEST_DELAY] [--force]
                                 [--dry-run]
                                 [{download,update,status}]
```

See [other sources](../market-data/other-sources.md) for context and examples.

## `mt5-download-mt5-ticks`

Acquire historical ticks through the MetaTrader 5 integration; requires the applicable external terminal environment.

```text
mt5-download-mt5-ticks [-h] --symbols SYMBOLS --start-year START_YEAR
                              --end-year END_YEAR --out-dir OUT_DIR
```

See [other sources](../market-data/other-sources.md) for context and examples.

## `mt5-convert-ticks`

Convert individual tick inputs through the standalone conversion interface; this is not the MarketStore update command.

```text
mt5-convert-ticks [-h] --symbol SYMBOLS --start-year START_YEAR
                         --end-year END_YEAR --input-dir INPUT_DIR --out-dir
                         OUT_DIR --input-format {csv,parquet} --layout
                         {flat,daily} [--source SOURCE] [--version VERSION]
                         [--batch-size BATCH_SIZE]
```

See [standalone](../market-data/standalone.md) for context and examples.

## `mt5-convert-candles`

Generate candle files through the standalone conversion interface.

```text
mt5-convert-candles [-h] --symbols SYMBOLS --start-year START_YEAR
                           --end-year END_YEAR --input-dir INPUT_DIR --out-dir
                           OUT_DIR --input-format {csv,parquet,bin}
                           --output-format {csv,parquet,bin} --layout
                           {flat,daily} --source SOURCE
                           [--timeframes TIMEFRAMES]
                           [--calendar-mode {utc,timezone,fixed-offset,mt5-boundaries}]
                           [--broker-timezone BROKER_TIMEZONE]
                           [--broker-offset-minutes BROKER_OFFSET_MINUTES]
                           [--boundary-dir BOUNDARY_DIR]
                           [--boundary-extension BOUNDARY_EXTENSION]
                           [--version VERSION]
```

See [standalone](../market-data/standalone.md) for context and examples.

## `mt5-view-data`

Inspect supported market-data files interactively.

```text
mt5-view-data [-h]
                     [--type {auto,tick,candle,feature,label,training_dataset}]
                     [--head HEAD] [--tail TAIL] [--start START] [--end END]
                     [--columns COLUMNS] [--info] [--no-info]
                     file
```

See [validation](../market-data/validation.md) for context and examples.

## `mt5-validate-data`

Validate a tick or candle file; choose the type explicitly if automatic detection is ambiguous.

```text
mt5-validate-data [-h] [--type {auto,tick,candle}] file
```

See [validation](../market-data/validation.md) for context and examples.

## `mt5-compare-data`

Compare two market-data files, optionally selecting columns. Check matching source and interval first.

```text
mt5-compare-data [-h] [--columns COLUMNS] left right
```

See [validation](../market-data/validation.md) for context and examples.

## `mt5-export-bar-boundaries`

Export bar boundary information for the MT5-boundaries calendar mode.

```text
mt5-export-bar-boundaries [-h] --symbols SYMBOLS --start-year
                                 START_YEAR --end-year END_YEAR
                                 [--timeframes TIMEFRAMES] --out-dir OUT_DIR
                                 [--output-format {parquet,csv}]
```

See [calendar](../market-data/calendar.md) for context and examples.

## `mt5-sec-edgar-probe`

Probe SEC EDGAR access and response; use an appropriate identifying user-agent.

```text
mt5-sec-edgar-probe [-h] [--user-agent USER_AGENT] [--form FORM]
                           [--limit LIMIT] [--history] [--facts]
                           [--concept TAXONOMY:CONCEPT] [--document]
                           [--requests-per-second REQUESTS_PER_SECOND]
                           identifier
```

See [other sources](../market-data/other-sources.md) for context and examples.

## `mt5-download-sec`

Download SEC data for the selected identifier and interval; independent of price tick conversion.

```text
mt5-download-sec [-h] [-i INSTRUMENT] [--from START] [--to END]
                        [-o OUT_DIR] [--form FORM] [--no-company-facts]
                        [--no-primary-documents] [--recent-only] [--status]
                        [--as-of AS_OF] [--user-agent USER_AGENT]
                        [--requests-per-second REQUESTS_PER_SECOND]
                        [--retries RETRIES] [--timeout TIMEOUT]
```

See [other sources](../market-data/other-sources.md) for context and examples.
