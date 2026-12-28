# Data sources

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A data source describes where the observations originate, not simply where
their files are placed. A symbol shared by two providers does not necessarily
represent exactly the same quote stream, session or tradable instrument.

## Available acquisition routes

| Provider / input | Acquisition | Native output | Direct MarketStore import |
| --- | --- | --- | --- |
| Dukascopy | Data Manager or Dukascopy CLI commands | Registered daily Parquet archive | Yes |
| HistData | HistData CLI downloader/update/status | Original monthly tick ZIP archives | Requires separate normalization to registered daily tick files |
| MetaTrader 5 | MetaTrader tick downloader with a compatible terminal and Python adapter | Yearly native CSV files | Requires normalization/partitioning into the registered daily input layout |
| Authorized external tick data | Prepare a supported native layout and metadata | Daily CSV or Parquet | Yes, if compatible with the registration and tick contract |

Only Dukascopy is an implemented provider selection for downloads in Data
Manager v1.1.0. The HistData and MetaTrader command-line acquisition tools
are separate. They are not missing simply because they are absent from
the GUI provider selector.

MarketStore's converter does not infer a parser or instrument mapping from
a directory or filename. Naming a folder after a provider is not a
registration.

See [Dukascopy](dukascopy.md), [other sources](other-sources.md) and
[native input format](native-inputs.md).

## Source selection

Record the provider identity, its native symbol, the interval and the
availability/calendar policy before comparing data. Source identity is
part of a stored dataset key.

If two providers have data for the same instrument, select one explicitly
for processing or simulation. For another symbol in the same multi-symbol
run, a different provider can be selected. Do not silently fill missing
ticks or candles for one instrument with observations from a different
provider.

For example, even if a broker and another provider both use EURUSD, their
bid/ask prices and trading sessions may differ. The toolchain preserves
these differences instead of declaring the observations interchangeable.

Instrument aliases can make organization and discovery easier, but they
do not modify price streams or establish financial equivalence.
See [instrument configuration](instruments.md).

## Data access and terms

MarketForge is not the source of the market prices. Use provider access
consistent with the applicable terms and your permissions, and verify
historical coverage at the provider. A packaged discovery list does not
guarantee that a requested instrument or interval remains accessible.

Never include provider archives or third-party data in a public release or
example unless redistribution is permitted. The tutorial dataset in
[native input format](native-inputs.md) is independently authored synthetic
data for illustrating the format.
