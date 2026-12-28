# Trading, market data and indicator APIs

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The C++ SDK has a public module boundary and a set of C++ wrapper headers
for terminal-style operations. Understanding this division avoids coupling a
program to private simulator data structures.

## Program boundary

| Public header | Responsibility |
| --- | --- |
| `mt5sim/program_api.h` | Program category, callback table, indicator transport and descriptor. |
| `mt5sim/program_export.h` | Windows module export decoration. |
| `mt5sim/mql5/runtime_api.hpp` | Host-provided runtime callback table. |
| `mt5sim/mql5/runtime.hpp` | Per-module runtime binding and access. |
| `mt5sim/program_inputs_api.h` | Input and presentation exports. |
| `mt5sim/program_dependencies_api.h` | Required/optional native dependency declarations. |
| `mt5sim/program_properties_api.h` | Static program properties. |

Runtime ABI version **41** is declared by the supplied v1.1.0 header.
The Program API itself has no separate version field. The binding
implementation accepts a specific compatibility case of a program requesting
runtime 40 with host 41. This is not a general binary compatibility promise;
compile new modules with the exact installed SDK.

Do not hand-fill or override a runtime version to disguise a mismatched
layout. Host and module must agree about structures, pointers, alignment
and callback signatures.

## Event contracts

| Event | Program context |
| --- | --- |
| OnInit | Initialize supported EA/indicator instances and validate inputs. |
| OnDeinit(reason) | Tear down a program instance and its resources. |
| OnTick | EA observes replayed historical prices. |
| OnCalculate | Indicator processes available chart history. |
| OnTimer | Supported timer event when configured. |
| OnTrade / OnTradeTransaction | Supported simulated trade events. |
| OnChartEvent | Chart-related events when a frontend delivers them. |
| OnBookEvent | Callback identifier exists; check actual event support. |
| OnTester | Return a custom tester result where invoked. |
| OnTesterInit / OnTesterPass / OnTesterDeinit | Controller-related callbacks; not connected to the GUI complete optimization batch. |
| OnStart | Script/service category; not a generally exposed executable workflow in this release. |

A function being present in a callback table does not establish that every
frontend sends that event. Consult the corresponding runtime contract and
test the target workflow.

## Wrapper families

| Operation | Relevant header |
| --- | --- |
| Current symbol, period, errors, Print | `mql5/common.hpp` |
| Quotes, symbol properties and selection | `mql5/symbol.hpp` |
| Ticks, candles and series attributes | `mql5/series.hpp` |
| Account properties | `mql5/account.hpp` |
| Position properties | `mql5/position.hpp` |
| Trade requests and order/deal history | `mql5/trade.hpp` |
| Indicator handles and CopyBuffer | `mql5/indicators.hpp` |
| Indicator buffer/plot configuration | `mql5/custom_indicators.hpp` |
| MQL array semantics | `mql5/array.hpp`, `mql5/mql_array.hpp` |
| Chart and object interactions | `mql5/chart.hpp` |
| Files, terminal, time, network and database | Corresponding headers under `mql5/`. |

All paths in the table are relative to `include/mt5sim/`.
See [Standard Library](standard-library.md) for higher-level classes.

## Runtime ownership

Call SDK runtime wrappers only while the host has bound a valid runtime
for the current program. Keep binding local to the loaded module via
`mt5sim::mql5::set_runtime`. Calling `runtime()` before binding throws
a C++ error. Do not store a reference to a temporary callback-provided
data view past its valid lifetime.

Keep module-owned data (input state, containers, indicator bridge state)
alive as long as the host can use it. Registered indicator buffer
callbacks remain valid until deinitialization/unbinding. Do not pass C++
containers or objects through the plain C descriptor exports or assume
different compiler runtimes can share object layout. Use the actual SDK
wrapper/ABI types; legacy compatibility types are not a general C API.

Handle failures before crossing exported event callbacks. Avoid throwing
exceptions through arbitrary native ABI callbacks, including buffer
allocation callbacks. The host owns the runtime; a module must not delete
it or directly manipulate its account/market-data internals.

## Errors and permissions

Use the actual wrapper's result and `GetLastError()` where appropriate.
ResetLastError before a diagnostic operation if needed; a stale error from
an earlier call is not a new failure. For trade requests also inspect
the trade result retcode even when the Boolean call succeeded.

Program-category permissions matter. The runtime guards trade request
calls against Indicator execution and restricts SetIndexBuffer and
indicator/plot-specific property calls to Indicator programs. Unsupported
access can report error 4014 (function not allowed). This permission
catalog is not a comprehensive sandbox or complete MQL5 audit.

The SDK's external file/network/database functionality is separate from
the virtual trading environment. Only load programs that you trust.
