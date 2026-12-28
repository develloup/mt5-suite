# Programmatic data access

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Python research and data tools and native C++ simulation use compatible
readers rather than decompressing every historical container at startup.
The data contract is shared; do not implement a separate storage parser
in an ordinary EA or research script.

## Read a fixed snapshot in Python

The public reader accepts a MarketStore root and an optional retained
catalog revision. It uses UTC Unix milliseconds and half-open intervals.
It is read-only and does not create a store or run conversion.

Example using the user's own prepared EURUSD archive, reading a bounded
UTC range and printing its record count:

```python
import os
from datetime import datetime, timezone

from mt5_trading_common.market_store.reader import MarketStoreReader

start = int(datetime(2025, 7, 2, tzinfo=timezone.utc).timestamp() * 1000)
end = int(datetime(2025, 7, 3, tzinfo=timezone.utc).timestamp() * 1000)

with MarketStoreReader(os.environ["MT5_STORE"]) as reader:
    print("Snapshot revision:", reader.revision)
    print("Available tick series:", reader.tick_datasets())
    count = sum(
        len(block)
        for block in reader.iter_ticks("dukascopy", "EURUSD", start, end)
    )
    print("Ticks:", count)
```

Use the context manager to release the read lease and database handle.
For long periods, iterate blocks rather than collecting the whole dataset
into memory. A zero record count in a time interval must be interpreted
using the provider and converted coverage, not treated automatically as
a closure.

Read canonical UTC candles using the same selected source:

```python
with MarketStoreReader(os.environ["MT5_STORE"]) as reader:
    for block in reader.iter_candles("dukascopy", "EURUSD", "M5", start, end):
        print(len(block))
```

This continuation uses names defined by the preceding Python example.
A requested timeframe must be present in the store. For consumers that
aggregate from UTC M1, verify the required M1 coverage.

## Resolve instrument aliases

The reader exposes `instruments()` for visible instrument classifications
and sources, and `resolve_instrument()` to resolve a canonical name
to one visible provider/native symbol pair. It reports missing or ambiguous
source selections. Pass the resolved source identity to tick/candle access;
do not substitute the canonical name blindly if it differs from the native
identity.

Specify a retained revision on opening the reader to reproduce a known
snapshot. A revision outside the store's retained range is an error.
Metadata can change separately from the price revision, so capture the
chosen provider/native symbol as part of the run configuration.

## Calendar-aware consumption

The higher-level MarketDataProvider API associates a symbol with one
source and calendar; it rejects ambiguous source selections. It can
read ticks and UTC candles and provide bounded calendar-based candle
aggregation from UTC M1. Use the consumer interface for calendar-specific
time handling rather than shifting stored timestamps or writing another
copy under the same dataset key.

## Native C++ components

`mt5-trading-common-cpp` provides the native storage and calendar contracts
consumed by the simulator. The installed C++ SDK exposes the supported
headers and exported CMake target `MT5TradingCommon::common`.

An EA running within the simulator normally accesses market data through the
supported simulator runtime API. A native application needing direct store
access should use the released Common C++ reader API and its lifetime rules.
Use the C++ SDK corresponding to the installed Suite version; refer to
[EA & Indicator Development](../sdk/index.md).

Both Python and native consumers use compatible data identities, UTC
millisecond storage and validated format contracts. They should not change
the catalog or payload files directly. Source acquisition and store
conversion remain separate processing operations.
