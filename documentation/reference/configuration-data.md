# Market and simulator configuration

## Market data files

| File | Location / scope | Purpose |
| --- | --- | --- |
| `instruments.jsonnet` or `instruments.json` | MarketStore root | Base instrument mapping, groups and descriptions |
| `instruments.local.json` | MarketStore root | Local mapping overlay |
| `availability.jsonnet` or `availability.json` | Native archive | Base availability policy |
| `availability.local.json` | Native archive | Local availability override |
| `marketdata.json` | External/native archive | Native format and layout registration |
| `catalog.sqlite` | MarketStore root | Store-managed catalog, not a user configuration file |

### Instrument schema

The base mapping uses schema version 1 with `groups` (group path to symbol list), `descriptions` (canonical symbol to text), and `sources` (source ID to native/canonical symbol mapping). A local overlay changes selected metadata without renaming actual data files. Synchronization updates metadata, not raw or converted coverage. See [instrument configuration](../market-data/instruments.md).

### Availability schema

Availability settings describe expected UTC dates, not the contents of converted candles. Profiles contain inclusive `available_from`/`available_to` bounds and `closed`/`open` rules. Group membership uses `groups.<name>.symbols`. The supported selectors include exact dates, inclusive ranges, weekdays, annual dates and supported named holidays. Local profiles replace corresponding base profiles; do not assume arbitrary recursive rule merging. Existing data and confirmed empty observations are distinct from uncovered closure or availability decisions. See [availability](../market-data/availability.md).

### Provider selection

Source and symbol form part of logical store identity. Selecting the canonical name alone does not determine the data provider. Use the actual registered provider and native symbol; avoid combining different sources into a single instrument's time series. Different instruments may resolve to different providers as described in [source resolution](../market-data/sources.md).

## Simulator

| Mechanism | Controls |
| --- | --- |
| `Config/config.toml` in the managed root | Simulator paths, provider mappings, calendar, account and symbol defaults |
| Standalone `~/.mtsim/config.toml` (see standalone caveat) | Standalone simulator configuration |
| GUI INI test profile | Test setup, input values, ranges and graphical tester settings |
| EA/indicator SET preset | Program input values and optional optimization metadata |
| CLI `--ea-config KEY=VALUE` | Repeatable explicit EA input override |

See [simulator configuration](../simulator/configuration.md) for a complete minimal TOML example, supported symbol settings and precedence. See [SDK inputs](../sdk/inputs.md) for declaring your own program parameters.

### Calendar keys

| Mode | Additional required context |
| --- | --- |
| `utc` | No alternate clock |
| `timezone` | IANA `broker_timezone` |
| `fixed-offset` | `broker_offset_minutes` |
| `mt5-boundaries` | `boundary_dir`, exactly one timezone or fixed offset, optional `boundary_extension` |

Changing the calendar changes aggregation boundaries and can change feature inputs, even with identical ticks. Rebuild or select data consistent with the new calendar; do not simply relabel timestamps. Match training and inference calendar semantics.
