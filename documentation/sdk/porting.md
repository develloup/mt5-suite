# Porting MQL5 to C++

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketForge allows developers to translate MQL5 programs they own or are
authorized to adapt into native C++23 modules. The SDK preserves useful
MQL5-shaped interfaces while the C++ program supplies an explicit exported
callback table.

Do not include proprietary source, licensed algorithms or third-party
material in a public release unless the relevant permissions and notices
are satisfied. Preserve existing source/edition licenses and attribution
when distributing authorized ports.

## A practical migration procedure

1. Identify program type (EA or Indicator for exposed execution workflows).
2. Record its input variables, property declarations, include paths,
   required runtime functions and external dependencies.
3. Translate .mqh/.mq5 source into C++ headers/source as authorized.
4. Map include paths under `mt5sim/` to the C++ Standard Library.
5. Replace language-specific constructs using the actual SDK types,
   containers and explicit callbacks.
6. Add the Program export, optional input/property/dependency exports and
   indicator descriptor where necessary.
7. Compile first with the released SDK, then test against deterministic
   data and equivalent input settings.
8. Compare calculation/state transitions before evaluating whole-program
   results.

Keep algorithm code separate from ABI binding. Do not add a second
implementation of a missing terminal API in every port. When the runtime
does not provide required functionality, document and test the gap.

## Language mappings

| MQL5 construct | Native C++ approach |
| --- | --- |
| .mqh include | Mirrored `<mt5sim/...hpp>` header. |
| .mq5 executable source | Native .cpp file and module export. |
| `input` declaration | C++ value plus Input API descriptor, setter/getter/reset. |
| `#property` | Optional program-property declarations or indicator descriptor as appropriate. |
| MQL long/ulong | Explicit std::int64_t/std::uint64_t or supported SDK aliases. |
| datetime | SDK datetime (int64 seconds). |
| string | SDK string alias (std::string); handle borrowed char pointers at ABI boundary. |
| dynamic T[] | MqlArray<T> for MQL logical indexing; vector for ordinary C++ storage. |
| fixed array | C++ array/std::array or supported SDK overload as appropriate. |
| event handler | C++ function registered in Mt5SimProgramApi. |
| OnCalculate | Full/short C++ MqlArray signature with OnCalculateBridge. |
| terminal import/library | Explicit native dependency/library integration and compatible ABI. |

Do not assume a platform's C++ long is 64-bit: on MSVC it is 32-bit.
Use explicit fixed-width types for ported MQL long values. When mixing Qt
and MQL types in an advanced external project, the SDK offers
MT5SIM_NO_GLOBAL_ULONG to avoid global alias collision; use
mt5sim::mql_ulong explicitly where needed.

## Release compatibility matrix

| Area | Available in v1.1.0 | Boundary |
| --- | --- | --- |
| Native EA | Program ABI, input data, EA CLI and GUI execution. | Not a direct EX5 interpreter. |
| Native Indicator | Descriptor, buffer binding, calculation bridge, GUI test and attachment. | Renderer/algorithm parity requires separate testing. |
| Standard Library | Mirrored C++ headers and backing implementations. | Header availability is not universal method parity. |
| Trade/account/history | Simulated requests, state and supported transaction/history APIs. | Broker execution/market behavior can differ. |
| Market time series | Runtime clock, data selection, tick/candle and indicator series. | Missing data, visibility and candle boundaries matter. |
| Array semantics | MqlArray and supported array operations. | C++ storage representation and legacy overloads differ. |
| Native custom iCustom | Registered factories and isolated supported Program modules. | Independent Program-module path requires glibc/Linux isolation. |
| Script/Service | Common program-category declaration. | No general front-end execution workflow. |
| Chart/objects and graphics | Supported runtime operations and GUI rendering. | Not every terminal rendering/event/backend behavior. |
| Optimization | Complete GUI sweep, runtime flags and selected frame APIs. | No general controller lifecycle in GUI sweep; no genetic mode. |
| External functionality | Relevant SDK wrappers/classes for files, networking, data and compute. | Runtime configuration and actual API support vary; not all facilities qualified. |

The registry restricting OrderSend/OrderSendAsync in Indicator mode and
indicator property calls to Indicator programs is a deliberate runtime
permission rule, not a full terminal sandbox.

## What not to share across a module boundary

Use the public callback table and stable ABI structures. Do not export
your internal template classes, STL collections or private runtime
objects as a substitute for the Program API. Keep application-level
containers and RAII objects in the compiled module. Avoid dangling string
pointers, stale indicator handles and global state inherited from a prior
test. Reinitialize/reset explicitly.

C++ overload resolution, integer conversions, string handling and object
lifetime are not identical to MQL5. Compile with warnings and test edge
cases for every translated algorithm.

## Porting validation

Record expected behavior of your authorized original by using a controlled
reference environment, including data source, server calendar, symbol
properties, input types, warm-up and execution settings.
Then compare intermediate indicator buffers or order/transaction events at
the same observation times. Use tolerances for floating-point math only
where justified and explicitly documented.

A complete code translation alone does not demonstrate numerical parity,
runtime parity, GUI parity or broker parity. The
[Testing and debugging](testing.md) guide describes these as separate
checks.
