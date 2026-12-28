# Registering an external tick archive

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The indexed importer reads supported native daily CSV or Parquet files
described by `marketdata.json`. The Dukascopy download workflow creates its
native metadata automatically. Use this guide if you already have
authorized historical ticks from another source and need to register a
normalized daily archive.

## Input requirements

- Independent native input directory, not inside MarketStore.
- Uppercase native symbol directories with one year directory per year.
- Daily CSV or Parquet files with the configured date layout.
- Timestamps normalized to UTC milliseconds (or unambiguous ISO UTC
  timestamps accepted by the converter).
- Valid bid and ask fields. Optional fields must use the corresponding
  source-independent field names or supported aliases.
- Consistent ascending timestamp order; equal timestamps are allowed and
  preserve input order.
- A source identity and metadata that reflect the actual dataset.

A raw HistData ZIP, yearly MetaTrader CSV or arbitrary collection of candle
files is not itself this input contract. Normalize it independently before
registering the tick files. Do not falsely label a non-Dukascopy dataset as
Dukascopy to bypass format checks.

## Small synthetic example

Create a **new disposable workspace** with the following files. These are
independently authored synthetic demonstration prices; they are not
historical observations and must not be used to evaluate a strategy.

```text
NativeExample/
├── marketdata.json
└── TESTFX/
    └── 2025/
        └── 07.02.csv
```

Contents of `marketdata.json`:

```json
{
  "schema_version": 1,
  "kind": "ticks",
  "source": "synthetic",
  "layout": {
    "type": "symbol-year-day",
    "symbol_directory": "{symbol}",
    "year_directory": "{year}",
    "file_pattern": "{date}.{format}",
    "date_format": "%m.%d"
  },
  "formats": {
    "default": "csv",
    "available": ["csv"]
  }
}
```

The source ID is a short lowercase provider/collection identifier. Keep
the chosen ID stable for this dataset. The metadata describes the input
archive, not the on-disk MarketStore format.

Contents of `TESTFX/2025/07.02.csv`:

```csv
time,bid,ask
2025-07-02T00:00:00Z,1.1000,1.1002
2025-07-02T00:00:30Z,1.1001,1.1003
2025-07-02T00:01:00Z,1.1002,1.1004
2025-07-02T00:01:30Z,1.1001,1.1003
```

The input includes two observations within each of two M1 candle buckets.
Optional volume fields are omitted instead of inventing a volume.

Run from the disposable parent directory in the configured environment:

```bash
mt5-convert update --input-dir ./NativeExample \
  --store-dir ./ExampleStore --create --source synthetic \
  --symbol TESTFX --start-year 2025 --end-year 2025 \
  --type all --timeframes M1 --candle-workers 1 --compression-workers 1

mt5-convert status --store-dir ./ExampleStore --source synthetic --symbol TESTFX
mt5-convert verify --store-dir ./ExampleStore
```

`ExampleStore` must not exist for the first command. On a subsequent
incremental update omit `--create`. The example store contains four tick
records and two M1 candles; it is deliberately not a demonstration of data
provider coverage or a tradable broker symbol.

## Field mapping

The tick converter recognizes timestamp columns in this priority:

| Column | Meaning |
| --- | --- |
| `time_msc` | Unix UTC milliseconds. |
| `timestamp` | Unix UTC milliseconds, as in the Dukascopy archive. |
| `time` | Datetime input converted to UTC; supply explicit time zone. |

Recognized price/volume names include `bid` / `bidPrice`,
`ask` / `askPrice`, `bid_volume` / `bidVolume`, and
`ask_volume` / `askVolume`. Optional canonical fields include
`last`, `volume`, `volume_real` and `flags`. Field-presence information
is retained so that absent fields do not become genuine zero observations.

For generic provider archives, verify timestamp units and date partition
boundaries before adding metadata. Normalize consistently, preserve the
original raw archive, and use [individual file validation](validation.md)
before conversion. Declaring UTC in a format description cannot change
incorrect original timestamps.

A coverage SQLite reference is optional for an independently normalized
source. Do not fabricate provider-completion records for data that have not
been verified. The automated Dukascopy coverage policy applies to its own
native archive, not to this synthetic example.
