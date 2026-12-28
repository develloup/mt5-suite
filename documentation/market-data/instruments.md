# Instrument configuration

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Instrument metadata associates canonical names with groups, descriptions
and concrete source identities. The metadata layer organizes instruments; it
does not modify data prices, rename existing datasets or make two providers'
instruments economically identical.

## Identity model

```mermaid
flowchart TD
    Canonical["Canonical instrument: EURUSD"] --> A["Provider A / native EURUSD"]
    Canonical --> B["Provider B / native EURUSD"]
    A --> DA["Independent data series A"]
    B --> DB["Independent data series B"]
```

The canonical symbol is the name used for classification and discovery.
A store dataset is addressed by its exact provider/native symbol identity
and data kind/timeframe. If multiple sources resolve to a canonical
instrument, select exactly one visible source to consume; the resolver
rejects missing or ambiguous identities.

A configured instrument without visible data can appear in Data Manager,
but it is not thereby available for historical execution.

## Base configuration

Place `instruments.jsonnet` (preferred) or `instruments.json` in the
**MarketStore root**, alongside the catalog. The optional schema fields are:

| Property | Meaning |
| --- | --- |
| `schema_version` | Configuration schema identifier, currently 1. |
| `groups` | Slash-delimited group path → array of canonical symbols. |
| `descriptions` | Canonical symbol → descriptive text. |
| `sources` | Provider ID → mapping of native symbols to canonical symbols. |

A neutral illustration in JSON:

```json
{
  "schema_version": 1,
  "groups": {
    "Forex/Majors": ["EURUSD"]
  },
  "descriptions": {
    "EURUSD": "EUR/USD demonstration instrument"
  },
  "sources": {
    "dukascopy": {
      "EURUSD": "EURUSD"
    }
  }
}
```

This example names one documented symbol and does not establish an alias
between distinct financial products. Only map alternative provider symbols
after verifying their meaning and the intended use.

If both base files exist, Jsonnet takes precedence. It is evaluated using
the supplied Python dependency; no external Jsonnet executable is necessary
in the managed environment. A malformed or invalid config is an error,
not a reason to ignore it.

## Synchronize the catalog

After creating the store and placing the desired base configuration next to
its catalog, run:

```bash
mt5-sync-instruments --store-dir "$MT5_STORE"
```

This imports supplied metadata and discovers visible data sources. Normal
conversion also synchronizes metadata. A missing store must be created
through the conversion or supported Data Manager workflow first.

The catalog stores instrument rows and provider aliases separately from
historical series. Repeating synchronization is safe. Omitting entries
from a base config is not an implicit deletion of historical metadata.
Unsupplied classifications fall back to Unclassified. Provider IDs must
match the catalog's actual identities.

An explicit configuration import bypasses the normal local overlay:

```bash
mt5-sync-instruments --store-dir "$MT5_STORE" --config /path/to/instruments.json
```

Replace the example path with the intended file.

## Local editing

Data Manager writes sparse changes to `instruments.local.json` in the store,
without modifying the base configuration.

Use the Instruments menu:

- **Add instrument…** or **Edit instrument…**: set symbol, group and description.
- **Manage groups…**: rename a populated group or move a subtree. Assign an
  instrument to a new group path to introduce that group.
- **Manage provider mappings…**: edit explicit provider-to-canonical aliases.
- **Apply saved metadata to MarketStore**: retry publication of saved
  configuration if the previous catalog synchronization failed.

Equivalent CLI edits use one of the mutually exclusive operations per
invocation:

```bash
mt5-sync-instruments --store-dir "$MT5_STORE" \
  --set-instrument EURUSD "Forex/Majors" "EUR/USD"
mt5-sync-instruments --store-dir "$MT5_STORE" \
  --map-source dukascopy EURUSD EURUSD
```

The `--rename-group OLD NEW` option changes an existing populated group and
its descendants. Review the intended paths before applying.

Local configuration save and catalog publication are separate operations.
If the file save succeeded but synchronization failed, retry
`mt5-sync-instruments --store-dir "$MT5_STORE"` instead of editing the
catalog using SQLite commands.

## Metadata and data independence

Writing metadata does not change the stored tick or candle revisions. A
provider mapping also does not activate a new downloader. An availability
group controls when data acquisition is expected; it is a separate concept
from the slash-delimited instrument display group.

Use [availability rules](availability.md) to define expected dates and
[data access](access.md) to consume a selected provider identity.
