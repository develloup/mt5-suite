# Export and maintenance

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketStore provides read-oriented export and inspection commands plus
explicit tools for reclaiming or consolidating storage. Normal data update
does not require destructive maintenance.

## Export tick data

Use `mt5-convert export` to export ticks from a pinned, compatible store
revision into portable files outside the store. It does not export candle
series in this interface.

Example daily Parquet export:

```bash
mt5-convert export --store-dir "$MT5_STORE" \
  --source dukascopy --symbol EURUSD --start-year 2025 --end-year 2025 \
  --out-dir "$MT5_ROOT/Files/Export" --format parquet --partition day
```

Select a new output directory; export destinations must not overlap the
MarketStore (including parent/child overlap). The command exports the
selected **years** partitioned by the requested granularity, not just
a particular day's data from those years.

| Option | Meaning |
| --- | --- |
| `--source` | Exact source identity. |
| `--symbol` / `--symbols` | Comma-separated native symbols. |
| `--start-year`, `--end-year` | Inclusive year bounds. |
| `--out-dir` | Separate output root. |
| `--format` | csv (default), parquet or bin. |
| `--partition` | year (default), month or day, using UTC boundaries. |
| `--revision` | Read specified retained revision; defaults to latest at open. |
| `--batch-size` | Maximum records per serialization batch. |
| `--overwrite` | Explicitly allow replacing existing export files. |

Output paths are grouped by symbol and requested UTC period, for example
`EURUSD/2025/07/02.parquet`. Empty periods do not create an empty file.
A missing dataset is an error. Tick order, equal timestamps and canonical
field availability are retained. The `bin` output is a headerless
little-endian packed record stream with a `.bin.schema.json` sidecar;
it is not the same as a standalone headered tick BIN file.

An export is data for external readers, not a portable copy of the
MarketStore catalog and revisions. Back up or reproduce the complete store
separately where necessary.

## Inspect storage

```bash
mt5-convert storage --store-dir "$MT5_STORE"
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
```

The output distinguishes active/historical logical series from physically
stored containers and bytes, catalog/WAL bytes, unreferenced files and file
size distribution. Many logical partitions may share a physical container.
Do not sum logical record counts as if they were physical bytes.

If disk usage appears unexpectedly high, inspect retained revisions and
physical files before deciding whether maintenance is needed. An interrupted
write or filesystem allocation behaviour can also account for differences.

## Verification and maintenance commands

| Command | Purpose |
| --- | --- |
| `verify` | Validate catalog, revision and payload contracts including stored checksums. |
| `recover` | Identify or reclaim unreferenced canonical container files left by interrupted work. |
| `gc` | Identify or reclaim files no longer referenced within the retained revision window. |
| `compact` | Identify or consolidate underfilled containers within compatible datasets/years without changing logical revisions. |
| `maintain` | Validate and optimize SQLite metadata. |

`recover`, `gc`, `compact` and `maintain` are dry-run by default.
Passing `--dry-run` explicitly documents your intention.

```bash
mt5-convert verify --store-dir "$MT5_STORE"
mt5-convert recover --store-dir "$MT5_STORE" --dry-run
mt5-convert gc --store-dir "$MT5_STORE" --dry-run
mt5-convert compact --store-dir "$MT5_STORE" --dry-run
mt5-convert maintain --store-dir "$MT5_STORE" --dry-run
```

Review the reported orphan files, retired partitions, potential reclaimed
bytes or compaction candidates. Dry-run is an inspection; it does not
authorize deleting the listed files manually.

### Revision retention

Garbage collection without an explicit `--retain-revisions` keeps the
existing revision history. Supplying a retention count is a deliberate
decision that may advance the minimum readable revision and make older
snapshots unavailable.

To preview the effect of keeping the most recent eight revisions:

```bash
mt5-convert gc --store-dir "$MT5_STORE" --retain-revisions 8 --dry-run
```

Eight is an illustrative retention value, not a universal recommendation.
A historical revision may be necessary to reproduce a training run or backtest.
Preserve needed snapshots before pruning.

### Apply maintenance deliberately

Destructive maintenance is permitted only with both `--apply` and
`--offline`, on a supported POSIX system. The v1.1.0 implementation refuses
destructive maintenance on Windows.

Before applying any operation:

1. Verify the store and preserve original native data, complete consistent
   store backups and required revision information.
2. Stop **all** readers and writers, including Data Manager, simulator,
   other local jobs, old binaries and any remote users of the same store.
3. Confirm the target store path and dry-run report.
4. Apply only the intended action and verify the store again.

For example, after all these checks, to reclaim **only unreferenced
container files** identified by recover:

```bash
mt5-convert recover --store-dir "$MT5_STORE" --apply --offline
mt5-convert verify --store-dir "$MT5_STORE"
```

The offline flag is an operator assertion, not a way to terminate other
processes. Cooperative leases are a further safeguard; do not bypass them.

Compaction preserves retained logical partitions and copies their encoded
chunks into newly arranged physical containers. It does not invent
missing core data or change candle calculations. GC can intentionally
retire old revision references; verify the retention decision first.
Recovery does not restore absent referenced containers. If a valid
catalog references a missing or corrupted container, restore from a
consistent backup or reconstruct from verified native source files.

## Rebuild or recover an incompatible store

The normal released MarketStore reader and writer validate the internal
storage contract. An incompatible catalog from an earlier experimental
format is not automatically converted in place.

If reconstruction is necessary:

1. Stop all store users and back up or preserve the complete existing
   store and instrument configuration, including Jsonnet imports.
2. Verify the registered native archive, provider identity and coverage.
3. Choose a **new, nonexistent** destination outside both existing store
   and input archive.
4. Create it from source data, verify and compare its active series.
5. Restore the desired instrument metadata and synchronize it.
6. Perform a known downstream read or simulation before selecting the new
   store. Keep the previous data until the replacement is validated.

Illustrative reconstruction into an unused sibling directory:

```bash
mt5-convert update --create --input-dir "$MT5_ROOT/Dukascopy" \
  --store-dir "$MT5_ROOT/MarketData-Rebuilt" --source dukascopy --all \
  --timeframes M1,M5,M15,M30,H1,H4,D1 \
  --symbol-workers 2 --candle-workers 1 --compression-workers 1
mt5-convert verify --store-dir "$MT5_ROOT/MarketData-Rebuilt"
mt5-convert storage --store-dir "$MT5_ROOT/MarketData-Rebuilt"
```

An explicit `--start-year` and `--end-year` can limit the reconstruction
when you intentionally want a partial store. Copy the appropriate instrument
configuration files and imports into the verified new store and synchronize
using `mt5-sync-instruments --store-dir "$MT5_ROOT/MarketData-Rebuilt"`.

Do not be tempted to drop the only existing store or relabel its schema
before validating the replacement. Select the new store through the
application's actual configured path only when ready.

## Benchmark isolation

Performance experiments must use a separate sibling benchmark/report
directory and disposable store, not the production data directory or an
ancestor containing it. Development benchmarking commands and internal
storage format identifiers belong to the developer workflow rather than
public product naming.
