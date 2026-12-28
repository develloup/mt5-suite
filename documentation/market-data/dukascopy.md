# Dukascopy data acquisition

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The installed Dukascopy integration obtains raw daily ticks and writes a
provider-specific archive. The managed v1.1.0 installation includes its
private Node.js/downloader runtime; system npm and npx are not required
for the managed acquisition route.

Use MarketForge Terminal for the following commands. Examples are written
in Bash; on Windows use cmd.exe and substitute `%MT5_ROOT%` for
`$MT5_ROOT`, or use the complete Windows examples in the
[quick start](../getting-started/quick-start-cli.md).

## Discover available symbols

```bash
mt5-download-dukascopy-ticks --list-instruments
mt5-download-dukascopy-ticks --search EURUSD
mt5-list-dukascopy-symbols --filter 'EUR/*'
```

The packaged Node catalogue and legacy symbol discovery representations
are not interchangeable lists of confirmed access. The downloader validates
the requested provider identifiers when it runs. Canonical names, provider
native symbols and the Node identifier can have different spellings.

## Download a bounded interval

First preview the work without making network requests or writing data:

```bash
mt5-download-dukascopy-ticks \
  --instrument EURUSD GBPUSD \
  --from 2025-07-01 --to 2025-07-03 \
  --output "$MT5_ROOT/Dukascopy" --dry-run
```

Remove `--dry-run` to execute the request. The UTC date range is inclusive.
Today's incomplete day is not downloaded. Give multiple symbols after
`--instrument` (or repeat the option). To maintain a reusable list, create
a UTF-8 manifest such as:

```text
# Demonstration instrument selection
EURUSD
GBPUSD
```

```bash
mt5-download-dukascopy-ticks \
  --instruments-file instruments.txt \
  --from 2025-07-01 --to 2025-07-03 \
  --output "$MT5_ROOT/Dukascopy"
```

Known duplicate spellings are normalized; ambiguous spellings that would
collide with existing paths are rejected rather than downloaded twice.

## Understand the raw archive

```text
Dukascopy/
├── marketdata.json
├── coverage.sqlite
├── EURUSD/
│   └── 2025/
│       ├── 07.01.parquet
│       ├── 07.02.parquet
│       └── 07.03.parquet
└── GBPUSD/
    └── 2025/
        └── ...
```

Each successfully published daily file contains the source's observations.
The Parquet fields are `timestamp` (Unix UTC milliseconds),
`bidPrice`, `askPrice`, `bidVolume` and `askVolume`. The volume fields
are in units. The metadata describes the archive layout, and
`coverage.sqlite` records covered days, including confirmed empty days.

The downloader uses temporary network/interchange files during acquisition
and does not leave permanent intermediate JSON or CSV output. A malformed
payload does not count as a published day. Do not manually create a blank
Parquet file or add a coverage row to mark a missing day as complete.

## Update an existing archive

```bash
mt5-update-dukascopy-ticks \
  --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD GBPUSD \
  --from 2025-07-01 --to 2025-07-31 --dry-run
```

When the plan is correct, execute the same command without `--dry-run`.
Without `--symbols`, the updater selects existing instrument directories
in the archive; use the downloader to introduce new instruments.

Update checks coverage and skips already covered days. The availability rules
control which uncovered dates are expected. It does not update MarketStore;
run [conversion](import-conversion.md) separately or use Data Manager's
combined operation.

## Inspect status

```bash
mt5-status-dukascopy-ticks \
  --root-dir "$MT5_ROOT/Dukascopy" --symbols EURUSD \
  --from 2025-07-01 --to 2025-07-31
```

The counts include files, empty, missing, closed, unavailable and total UTC
days. This is a read-only coverage inventory, not a full tick-content
validation. Read [availability](availability.md) for precise definitions.

## Download controls

| Option | Role |
| --- | --- |
| `--batch-size` | Hourly HTTP requests per Node batch (default 2; 1–24). |
| `--pause-ms` | Delay between hourly batches. |
| `--retries`, `--retry-pause-ms` | Retry controls for the underlying download operation. |
| `--timeout` | Per-day subprocess timeout in seconds. |
| `--buffer-size` | Parquet row buffer on the download command. |
| `--dry-run` | Plan daily requests from local coverage and configuration. |
| `--availability-file` | Select an explicit availability policy. |
| `--ignore-availability` | Bypass the policy for a deliberate comparison/check. |
| `--update-closed` | Audit uncovered, policy-closed UTC dates. |

A batch size does not mean concurrent instruments, and increasing it
does not guarantee higher throughput. The downloader respects the configured
request pacing and retries. Known access denial or throttling stops the batch;
do not repeatedly issue requests to circumvent restrictions.

Development installations may supply explicit `--node-package` and
`--npx-executable` overrides. Do not switch runtime/package versions to
work around errors in a managed release.

## Errors and continuation

| Exit code | Meaning |
| --- | --- |
| 0 | Completed successfully (including no new days required). |
| 3 | Partial completion; one or more days remain missing after retries. |
| 2 | Fatal error such as configuration, storage, dependency or access failure. |
| 130 | Interrupted with Ctrl+C. |

An isolated retryable or invalid day receives another whole-day attempt.
Previously committed days survive later errors and cancellation. A
subsequent update can retry unresolved dates. Existing confirmed empty days
are treated as covered, not automatically retried.

## Changing legacy symbol paths

The separate migration tool is provided for old native archives that
used encoded symbol paths. Inspect a dry run first:

```bash
mt5-migrate-dukascopy-symbol-paths \
  --base-dir "$MT5_ROOT/Dukascopy" --dry-run
```

It coordinates path changes with the archive coverage database. Stop
active users and back up the archive and metadata before applying. This
is a native archive operation, not a MarketStore format migration or
financial instrument remapping.

The downloader also has an explicit data-deletion mode. It is not needed for
normal update/repair. Deleting source files and coverage can affect
subsequent conversion and reproducibility. Use the installed help and a
verified backup before any deliberate deletion.

Continue with [import and conversion](import-conversion.md).
