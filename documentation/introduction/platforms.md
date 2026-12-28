# Platforms and MetaTrader 5

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

## Execution environments

There are three different environments to distinguish. Installing one does
not automatically make the others available.

| Environment | Purpose | Typical prerequisites to check |
| --- | --- | --- |
| Suite user installation | Run the distributed tools on a supported platform | Matching release assets, system/runtime dependencies |
| Python tooling environment | Data preparation, research, training and workflow execution | Supported Python version, installed packages and optional provider dependencies |
| Native development environment | Build EAs, indicators and native integrations | Compatible C++ compiler, build tools and matching SDK |

The project targets Linux and Windows. Exact distributions, CPU architecture,
Python versions, supported compilers, optional runtimes and installer features
must be taken from the [stable release](https://github.com/develloup/mt5-suite/releases/latest)
and its [installation guide](../getting-started/installation.md). A supported
Python interpreter does not imply that every native library or data provider is
available on the same platform.

## When do you need MetaTrader 5?

| Task | Relationship to the MetaTrader 5 terminal |
| --- | --- |
| Import data from a non-MetaTrader provider or compatible local archive | No terminal is inherently required by the task. |
| Use an existing local prepared dataset | The data reader must be compatible with the store; a terminal is not needed simply to read historical files. |
| Run a local C++ simulation | The simulator supplies its own execution environment; select a compatible native EA. |
| Acquire data through a MetaTrader-specific adapter | Follow that adapter's platform, terminal and connection requirements. |
| Integrate a native library in MetaTrader 5 | The actual terminal, platform and integration contract must support the library. |

Do not confuse the Suite's local historical simulation with a broker's live
execution environment. The Suite does not provide a brokerage account or a
substitute for market-data subscriptions.

## MQL5 and native C++

MetaTrader 5 normally executes MQL5 programs compiled for its own runtime.
The Suite's C++ simulator uses native plugins built against its SDK. A native
EA and an MQL5 EA can have analogous lifecycle callbacks and trading concepts,
but their binary formats and runtime interfaces are different.

A compiled MetaTrader EA is therefore not a drop-in native simulator plugin.
Porting requires compatible source material, translation of the required
logic to C++, and validation of the functions and semantics used by that
program against the supported SDK.

Before porting, list the EA's dependencies: time-series functions, indicators,
trading operations, libraries, event callbacks and external services. Check
the [SDK and porting guide](../sdk/porting.md) and rebuild against the exact
installed SDK when required.

## Why simulator and terminal results may differ

| Boundary | What to compare |
| --- | --- |
| Market data | Provider, symbol mapping, bid/ask observations, data gaps |
| Candle construction | Timeframe, calendar, time zone and boundary policy |
| Account | Currency, initial state and symbol trading properties |
| Execution | Supported order types, fill assumptions, costs and event handling |
| Strategy implementation | Logic, parameter values, numeric behaviour and API support |

Even matching historical prices does not establish full parity when account
settings, calendars or execution rules differ. Consult
[simulation compatibility](../simulator/results.md) before interpreting a
difference as a defect.
