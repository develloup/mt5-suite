# MarketForge Data Manager

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Data Manager is the graphical Python application for Dukascopy market-data
acquisition, instrument organization, coverage inspection and incremental
MarketStore synchronization. It uses the same acquisition and conversion
services as the CLI. Changes made in one interface are visible in the other
after reloading.

## Start the application

Complete [Python setup](../getting-started/python-environment.md), then start
**MarketForge Data Manager** from the Linux desktop menu or **Data Manager**
from the versioned Windows Start Menu group.

The installed command can also be started in MarketForge Terminal:

```text
mt5-data-manager
```

Linux with explicit paths:

```bash
mt5-data-manager --root-dir "$MT5_ROOT" \
  --native-dir "$MT5_ROOT/Dukascopy" --store-dir "$MT5_STORE"
```

Windows from MarketForge Terminal (cmd.exe):

```bat
mt5-data-manager --root-dir "%MT5_ROOT%" ^
  --native-dir "%MT5_ROOT%\Dukascopy" --store-dir "%MT5_STORE%"
```

Data Manager is a Python/PyQt6 application, not the native simulator GUI.
Viewing and offline conversion do not require a live connection to the
provider. The managed installation supplies the private download runtime.

## Main window

| Area | Purpose |
| --- | --- |
| Provider, Native data, MarketStore | Confirm the selected provider and the two distinct data roots. |
| From (UTC), To (UTC) | Select the completed UTC dates to inspect or request. |
| Load instruments | Discover the archive, configured mappings and visible MarketStore instruments. |
| Include available provider instruments | Add the packaged Dukascopy catalogue to the inventory. |
| Search and group filter | Limit visible rows by symbol, provider ID or group. |
| Instrument checkboxes | Select instruments for the next operation. |
| Check coverage | Refresh coverage for the checked period. |
| Candle timeframes | Choose which derived series to verify or convert. |
| Detail tabs | Examine inventory, checked series, daily coverage and job log. |
| Job controls | Download, Update, Download / Update and cancellation. |

The filter affects visibility, not selection. Check the selection count and
clear unwanted selected instruments before starting a job. **Select visible**
selects the currently displayed instruments; it does not mean all provider
instruments.

## Set paths and preferences

Open **File → Settings…**.

| Setting | Meaning |
| --- | --- |
| MT5 root | Workspace root. |
| Dukascopy directory | Native provider archive. |
| MarketStore | Converted store directory. |
| Use root defaults | Derive the archive and store paths from the root again. |
| Default period | Current year, last 30, last 90 or last 365 days. |
| Default timeframes | Candle series selected by default. |
| Dukascopy HTTP batch size | Hourly HTTP requests grouped by the downloader; 1–24, default 2. |

An explicit `--root-dir` selects its own default Dukascopy and MarketData
subdirectories unless the individual path arguments are supplied. Without
an explicit root, MT5_ROOT and MT5_STORE take precedence over remembered
settings. The managed release provides these paths automatically through
its launchers. Settings are persisted locally.

The native and store roots must not overlap. Avoid placing one inside the
other. A missing archive is created when needed; an empty store can be
initialized for writing. Inspection does not initialize or replace a store.

## Discover instruments and inspect the inventory

1. Confirm the provider and directories.
2. Enable **Include available provider instruments** to discover instruments
   not yet in the local archive or store.
3. Click **Load instruments**.
4. Filter the list or select a specific group.
5. Check only the instruments that should be processed.

A configured instrument can appear before it has any price data. The
provider catalogue is a discovery snapshot, not a guarantee of current
provider access or a complete dataset.

### Instrument table

The following columns describe data available in the active provider and
store.

| Column | Meaning |
| --- | --- |
| Instrument, Group | Canonical instrument name and classification. |
| Native from / Native to | First/last UTC day with registered native data over the entire history. |
| Store ticks from / Store ticks to | First/last UTC day with active stored tick data over the entire history. |
| Raw days | Selected UTC days with registered source files. |
| Missing | Expected source days lacking registered data or confirmed empty coverage. |
| Closed | Uncovered days classified as closed by the availability rules. |
| Empty | Days with persisted, operationally confirmed empty coverage. |
| Unavailable | Uncovered days outside configured instrument availability bounds. |
| Tick days | Days with complete tick partitions in MarketStore for the checked period. |
| Unconverted | Registered source days lacking a complete tick partition. |
| Pending candles | Unique source days with at least one selected candle series requiring synchronization. |
| Native symbol, Node ID, Raw directory | Provider identity, downloader identifier and archive location. |

The first/last date fields cover **all years**, not only the checked period.
A wide date range does not imply continuous history between those endpoints.
Empty confirmations and unregistered files do not extend the native range.

The checked-period counts apply to all loaded instruments, including hidden
or unchecked rows. They use completed UTC days. Checking job rows only
affects the next write operation.

Pending candles is not the number of missing candles: a single changed day
can invalidate multiple timeframes and a week or month may span several
days. A legitimately sparse day may have no eligible candle while still
being synchronized.

### Detail tabs

| Tab | What to inspect |
| --- | --- |
| Data inventory (all years) | First and last data day, number of days and stored record counts across the full dataset. |
| Series (checked period) | Complete partitions, records and pending source days per series. |
| Daily coverage | Day-by-day native state, MarketStore ticks and pending timeframes. |
| Job log | Progress, warnings, failures and completion messages. |

Coverage refreshes automatically after loading instruments, date or timeframe
changes, availability edits and write jobs. Queries run in a background
worker without downloading or decoding all stored tick containers. Use
**Check coverage** to refresh explicitly. After an external CLI write, reload
instruments to update the full-history inventory.

## Download and synchronization

Select the intended instrument checkboxes, date range and candle timeframes.
Use **Ticks only** if you do not want to select candle timeframes. For a
normal data preparation workflow select M1 in addition to the timeframes
needed by your consumer.

```mermaid
flowchart TD
    Inspect["Check coverage"] --> Choice{"What is missing?"}
    Choice -->|Raw data| Download["Download"]
    Choice -->|Conversion| Update["Update"]
    Choice -->|Both| Sync["Download / Update"]
    Download --> Native["Native data"]
    Native --> Update
    Sync --> Store["Store update"]
    Update --> Store
    Store --> Check["Refresh coverage"]
```

| Action | Native download | Conversion |
| --- | --- | --- |
| Download | Yes | No |
| Update | No | Yes |
| Download / Update | Yes | After a completed or partial download |

Review the confirmation dialog: provider, paths, instrument selection, UTC
dates, timeframes and download options.

Missing or invalid days receive a retry. If some downloads remain
unresolved, other days and instruments may have completed successfully.
The combined action converts available native data after a partial download.
Fatal errors or cancellation prevent the subsequent conversion stage.
A successful download with no new files can still trigger conversion to
repair earlier pending series.

Conversion scans the selected calendar years, not only the exact requested
download dates. Existing raw files are not rewritten during conversion.

Progress appears in the job log and progress indicator. Cancel is
cooperative: an in-flight network request, lock operation or publication
may need to finish first. Previously committed data remain available.
Wait for the job to finish before closing the window.

### Repair an individual day

Select an instrument, open **Daily coverage**, select a state filter
(e.g. Missing native data or Not converted) and select the target day.

- **Download day:** retry an eligible missing native day.
- **Update day:** convert data for the day using the normal incremental
  converter, which scans that calendar year.
- **Download / Update day:** combine the eligible repair steps.

The controls are enabled only for appropriate states. Closed, unavailable
and confirmed-empty days are excluded from normal native repair.
The main selection and date interval remain unchanged.

**Download closed days only** is a special policy-audit mode; it is not
the normal download or repair workflow. See [availability](availability.md).

## Edit instruments and availability rules

Use **Instruments → Add instrument…**, **Edit instrument…**,
**Manage groups…**, **Manage provider mappings…** or **Apply saved
metadata to MarketStore**. These operations affect classification and
source mappings, not historical price records. See [instruments](instruments.md).

Use **Availability → Manage rules and calendar…** to inspect and edit
availability defaults, groups and instrument profiles. The Calendar preview
shows effective reasons and actual coverage. The per-user local overlay
preserves the base configuration.

## Diagnose an unexpected result

| Symptom | Check |
| --- | --- |
| Only one instrument appears | Provider-catalogue checkbox, saved metadata, native/store paths and group filter. |
| First/last dates are present but counts are empty | Wait for the coverage worker to complete or click Check coverage. |
| Closed/unavailable days dominate | Review the effective availability profiles before downloading. |
| Raw days exist but tick days are missing | Select Update for the relevant instrument and year. |
| Pending candles remain after conversion | Check selected timeframes, source revisions, errors and the M1 series. |
| A GUI run and CLI result differ | Confirm both use the same release, native root, store, provider, UTC interval and rules. |
| Data Manager fails to start | Verify Python setup and desktop Qt runtime; inspect the setup/launcher log. |

For a first complete workflow, follow the
[Data Manager quick start](../getting-started/quick-start-data-manager.md).
