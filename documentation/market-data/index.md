# Market Data

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Market data is the common foundation for local simulation, research and model
training. MarketForge tools download or import source observations, prepare
them in **MarketStore**, and let you inspect the result before passing it on
to downstream applications.

## Choose a workflow

| Goal | Use |
| --- | --- |
| Manage historical data graphically | [MarketForge Data Manager](data-manager.md) |
| Understand available providers | [Data sources](sources.md) |
| Download or update Dukascopy data | [Dukascopy](dukascopy.md) |
| Obtain HistData or MetaTrader data | [Other data sources](other-sources.md) |
| Organize instrument groups, symbols and aliases | [Instrument configuration](instruments.md) |
| Describe expected acquisition days and check gaps | [Data availability](availability.md) |
| Understand tick and candle timestamps | [Trading calendars and timeframes](calendar.md) |
| Understand the storage and data access contract | [MarketStore](marketstore.md) |
| Convert data into the prepared store | [Import and conversion](import-conversion.md) |
| Register an external daily tick dataset | [Native input format](native-inputs.md) |
| Produce individual tick and candle files | [Standalone file conversion](standalone.md) |
| Inspect and compare data | [Validation](validation.md) |
| Export historical ticks and maintain storage | [Export and maintenance](maintenance.md) |
| Read data from Python or C++ applications | [Programmatic data access](access.md) |

## The two data layers

```mermaid
flowchart LR
    Provider["Data provider"] --> Native["Native archive"]
    Native --> Convert["Incremental conversion"]
    Convert --> Store["MarketStore"]
    Store --> Sim["Trading simulator"]
    Store --> Research["Research and ML tools"]
    Store --> Export["Portable tick export"]
```

A native archive preserves source observations and provider-specific
coverage metadata. MarketStore is the indexed representation that the
simulator and compatible downstream tools use. There is no need to download
the same history independently for every simulation.

Neither provider availability nor the existence of files guarantees that all
requested observations are present. Verify native coverage, conversion state
and store integrity separately.

## Choose the interface

Data Manager is convenient for selecting instruments, inspecting coverage,
downloading and converting Dukascopy data. The command-line tools use the
same underlying application services and are suited to scripted recurring
jobs, file conversion, export and storage maintenance. You may switch
between the graphical and command-line workflows using the same workspace.

The native simulator is a separate application. It reads a prepared store
and does not download the data that it needs during a backtest.

To prepare your first small archive, follow the
[Getting Started example](../getting-started/quick-start.md).
