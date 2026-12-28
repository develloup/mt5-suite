# Diagnosing market data

## Follow the data path

Provider observations → native archive → converted ticks and candles → resolved MarketStore series → simulator/research/pipeline.

The same symbol may appear at several points while the data are incomplete at one of them. A displayed first/last date says nothing about gaps between those dates.

## Instruments are missing or incorrectly grouped

In Data Manager:

1. Verify Provider, Native data and MarketStore paths.
2. Clear the group and search filters. Enable **Include available provider instruments** if you want to inspect the provider catalogue, not only local data.
3. Choose **Load instruments** and wait for discovery.
4. Check the canonical symbol, native symbol, Node ID and raw directory in the table.
5. Inspect the base and local instrument mappings. Use the GUI metadata application or the documented [instrument synchronization](../market-data/instruments.md) when necessary.

A provider instrument listed in the catalogue is not proof of downloaded history. A local mapping changes metadata, not prices. If you have only downloaded EURUSD, adding other symbols does not create their observations.

## Coverage does not match expectations

Select a completed UTC date range and relevant timeframes. Run **Check coverage**. Wait for the worker and inspect **Daily coverage**.

| Observation | Meaning | Next action |
| --- | --- | --- |
| Raw days > 0, tick days = 0 | Registered archive has input but prepared ticks are absent from selected coverage | Check source mapping and convert |
| Missing > 0 | Expected days without registered observations or confirmed empty status | Check date, provider and retry eligible days |
| Closed > 0 | Uncovered days excluded by closure rules | Inspect availability rules; use policy audit only if rule may be wrong |
| Empty > 0 | Persisted confirmed empty provider results | Distinguish from failed requests; review provider response |
| Unavailable > 0 | Uncovered days outside configured availability bounds | Verify instrument start/end policy |
| Unconverted > 0 | Registered source days lacking complete tick coverage | Run targeted incremental conversion |
| Pending candles > 0 | At least one selected timeframe needs synchronization | Check tick and M1 coverage, requested candle timeframes and job errors |
| First/last dates visible but daily counts blank | Coverage calculation has not produced results yet | Wait or run Check coverage; inspect job log |

Do not simply assume every weekend or holiday is closed for every instrument. A closure rule is a policy decision for an uncovered UTC day, not proof that no trades occurred. See [availability and coverage](../market-data/availability.md).

## Download failure

Check actual provider symbol and requested UTC period, connection, remote response, supported integration and native archive destination. Dukascopy uses the packaged Node-based workflow; a Python import test is not a network or Node request test.

In the Dukascopy command family, exit code 3 indicates partial completion; successful native days can coexist with missing days. Code 2 is fatal and 130 means interrupted. Inspect the full diagnostic and resume only the intended data range. In Data Manager, a partial combined download/update can still convert available observations; a fatal or cancelled download does not start conversion.

Check the native archive first. Use the exact status invocation described in [Dukascopy](../market-data/dukascopy.md); inspect source-specific alternatives in [other data sources](../market-data/other-sources.md). Do not use blanket availability overrides or closed-day audit as routine repair.

## The native archive exists but the simulator cannot read it

The simulator uses prepared MarketStore data, not the unconverted provider archive. Verify whether the catalog and relevant source series are present:

```bash
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert storage --store-dir "$MT5_STORE"
mt5-convert verify --store-dir "$MT5_STORE"
```

Replace source and native symbol with your actual selection. A clean verification is not a coverage check. Compare status with native coverage: requested years, required timeframe and history before the test interval.

For an existing compatible store, if the native inputs are verified, synchronize the specific instrument/year (example):

```bash
mt5-convert update --input-dir "$MT5_ROOT/Dukascopy" \
  --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD \
  --start-year 2025 --end-year 2025 --type all --timeframes M1,M5
```

Conversion scans years, not the exact day range from the downloader. This example requests one year and two candle series; it does not delete previously stored series. Do not append `--create` when updating an existing store.

For external data, first check the [native registration contract](../market-data/native-inputs.md) and [data validation](../market-data/validation.md). Check milliseconds versus seconds, bid/ask fields and actual date boundaries.

## A storage operation failed or was interrupted

| Symptom | Initial response |
| --- | --- |
| Insufficient disk space | Inspect free space, output roots and reported physical bytes. Preserve original data. |
| Lock/write failure | Check concurrent jobs and readers/writers; wait for cancellation/completion before retrying. |
| Failed conversion after some commits | Inspect current revision and status; verify before a bounded incremental update. |
| Unreferenced storage | Run recovery in dry-run mode; inspect reported candidates. |
| Missing referenced container/checksum error | Preserve the complete store and logs; restore a consistent backup or reconstruct into a new store. |
| Incompatible format | Do not alter the schema manually; follow the documented separate rebuild. |

Read-only/inspection commands for the selected store:

```bash
mt5-convert verify --store-dir "$MT5_STORE"
mt5-convert recover --store-dir "$MT5_STORE" --dry-run
mt5-convert storage --store-dir "$MT5_STORE"
```

Recovery does not fix a missing referenced container. Garbage collection may remove revision history needed by past experiments. Destructive maintenance requires the documented POSIX/offline conditions, a backup and explicit approval by the operator. Read [export and maintenance](../market-data/maintenance.md) before considering it. Never manually delete files listed by a dry-run.

## Prices or candles differ between consumers

Compare these in order:

- Provider and native instrument identity, not just canonical names.
- Requested and effective store revision.
- Tick UTC milliseconds and candle opening timestamps.
- Calendar mode, timezone or fixed offset, exported MT5 boundaries.
- Timeframe, interval inclusion rules, bid/ask basis and warm-up.
- Whether the current candle is complete.

The simulator uses DD.MM.YYYY inclusive calendar dates; store range APIs use half-open time intervals. A chart may include older warm-up history. If conversion and consumption use different calendar boundaries, reselect or prepare compatible data rather than shifting timestamps to make plots appear to match.

See [calendar and timeframes](../market-data/calendar.md), [source resolution](../market-data/sources.md) and [simulation diagnostics](simulation.md).
