# MarketStore

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketStore is the shared indexed storage layer for prepared historical
tick and candle data in the MT5 Suite. It separates acquisition of provider
files from their efficient consumption in research, machine learning and the
native simulator.

## Purpose

- A common, reusable representation independent of the raw input layout.
- Indexed reads by source, symbol, timeframe and historical interval.
- Incremental conversion rather than repeatedly rewriting all history.
- Revision-aware snapshots for consistent reads while the dataset evolves.
- Compact, checksummed storage and controlled maintenance.

The store is not a live feed, a copy of the provider archive or a repository
of financial strategies. The raw provider data should be retained separately
so the store can be repaired or reconstructed.

## Storage layout

A typical initialized store contains:

```text
MarketData/
├── catalog.sqlite
├── segments/
│   ├── 00/
│   ├── 01/
│   └── ...
├── instruments.jsonnet       # optional base instrument configuration
└── instruments.local.json    # optional local metadata overrides
```

The actual catalog and segment files are created by the supported writer.
Additional SQLite journal/lock files can be present as part of normal
operation. Do not remove individual payload, journal or lock files based on
their names or sizes while a process is using the store.

The SQLite catalog indexes logical dataset partitions, revisions and
references to stored payload slices. The segment directory contains
immutable containers with checksummed tick and candle chunks. Multiple
days can share a container. Containers do not mix providers, symbols, kinds
or UTC years; candle containers can contain several timeframes.

The internal wire and catalog schema identifiers are implementation details.
The released component readers validate them. The public storage name is
**MarketStore**; use the matching Suite version instead of choosing a
storage format number manually.

## Logical identity

| Key part | Example |
| --- | --- |
| Source/provider | dukascopy |
| Native symbol | EURUSD |
| Kind | ticks / candles |
| Series | base for ticks, M1 or other timeframe for candles |

The logical dataset is independent from the number of physical files.
For example, one year of EURUSD ticks may consist of daily logical
partitions distributed across several containers. A missing physical file
cannot be substituted by a file from another provider or period.

## Records and partitions

Timestamps use signed Unix UTC milliseconds. Equal tick timestamps
preserve their source order. The canonical tick record contains bid, ask
and optional last price, volume, real/tick-side volumes and flags. The
availability information distinguishes absent fields from actual zero values.

Candle records contain bid and ask OHLC, spread metrics, volumes and
tick-count/direction fields. Stored candle boundaries are UTC. Consumers
select an appropriate calendar and can aggregate from UTC M1 to obtain
broker-aligned buckets.

A partition records a logical UTC day or applicable candle opening day.
W1 and MN1 intervals may encompass multiple source days. A logical
partition need not be an individual file. Use the catalog and public APIs
rather than traversing raw containers as though they contained one day's
records.

## Revision and snapshot semantics

```mermaid
flowchart LR
    Raw["New or corrected native data"] --> Writer["Prepare payloads"]
    Writer --> Commit["Publish catalog revision"]
    Commit --> New["New snapshot readers"]
    Old["Existing pinned snapshot"] --> Retained["Retained historical partitions"]
    Commit --> Retained
```

A write prepares payload data and publishes catalog references. Readers
pin a revision when opened, so a newer committed partition does not
silently replace the partition they are already using. Data for retained
historical revisions remains available until an explicit retention operation
makes those revisions unreadable.

Tick updates and candle synchronization have separate progress. A late
correction can invalidate the affected candle series; if a conversion
was interrupted between them, the store may contain complete ticks while
some candle series remain pending. A revision-aware read is consistent
with its pinned catalog, not a guarantee that every desired series has
already been calculated.

Instrument classification metadata is current, not itself versioned in the
same way as prices. Price history is not changed by metadata-only edits.

## What a valid store does and does not guarantee

| Check | What it establishes |
| --- | --- |
| Native coverage | Whether expected raw input days are accounted for. |
| Converted coverage | Whether the corresponding logical tick and requested candle partitions are available. |
| Store verification | Catalog and referenced storage consistency, headers, extents and checksums. |
| Strategy compatibility | Whether a consumer has sufficient data, required timeframe/calendar and compatible runtime. |

A successful store verification cannot establish that the provider delivered
all expected ticks, nor that an EA or model has sufficient historical
warm-up. Use all four checks before interpreting an evaluation.

See [import and conversion](import-conversion.md),
[validation](validation.md), [data access](access.md) and
[export and maintenance](maintenance.md).
