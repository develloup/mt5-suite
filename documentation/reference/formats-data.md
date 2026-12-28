# Market data and time formats

## Physical and logical formats

| Format / file | Producer or owner | Consumer / constraint |
| --- | --- | --- |
| Provider-native raw archive | Downloader or external source | Converter using registered native layout |
| Daily CSV or Parquet tick files | External archive | Registered archive reader; correct time and field mapping |
| `marketdata.json` (schema 1) | User/archive setup | Native archive reader |
| `catalog.sqlite` and store segments | MarketStore | MarketStore clients; catalog and segments form one consistent store |
| CSV / Parquet / portable raw BIN | MarketStore tick export | Compatible external consumers; export is not the store's internal segment structure |
| Exported MT5 bar boundaries | Boundary export command | Calendar mode `mt5-boundaries` |
| Standalone candle/tick files | Standalone conversion commands | File validation, comparison and compatible processing tools |

An arbitrary ZIP file containing historical quotes is not directly a registered daily tick file. See [native input registration](../market-data/native-inputs.md) for layout and JSON metadata, [standalone tools](../market-data/standalone.md) for their conversion contract and [MarketStore](../market-data/marketstore.md) for logical identity. Do not edit SQLite rows or segment files as a substitute for maintenance commands.

## Time conventions

| Field or context | Meaning |
| --- | --- |
| `time_msc` or native `timestamp` where defined | Unix UTC milliseconds |
| Native `time` datetime input | Convert explicit timezone to UTC |
| Candle opening time | Identifies the candle bucket under the chosen calendar |
| Store intervals | Half-open ranges: start included, end excluded |
| Provider date requests | Inclusive UTC dates where documented by the downloader |
| Simulator `--start` / `--end` | Inclusive DD.MM.YYYY calendar dates |
| Warm-up | Earlier history available to initialize indicators and other state; distinct from replay or event interval |

Supported timeframe codes are M1, M2, M3, M4, M5, M6, M10, M12, M15, M20, M30, H1, H2, H3, H4, H6, H8, H12, D1, W1 and MN1. A calendar day or month is not necessarily a fixed number of milliseconds under a timezone or actual MT5 boundaries. See [calendar modes](../market-data/calendar.md).

## Exchange data without losing identity

When exporting or importing, retain provider, instrument, time interval, timeframe, calendar, price fields and units. Do not substitute ask for bid, seconds for milliseconds, or a candle's close time for its opening time. Inspect field mappings and run [data validation](../market-data/validation.md) before consuming an external file.
