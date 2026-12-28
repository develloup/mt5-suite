# The C++ Standard Library and SDK header layout

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Standard Library is exposed using the original MQL5 directory
hierarchy **under mt5sim/**. A native header uses the .hpp extension.
This keeps ported C++ includes distinct from installed system headers.

## Include migration examples

| MQL5 include | Native C++ include |
| --- | --- |
| MovingAverages.mqh | `<mt5sim/MovingAverages.hpp>` |
| Object.mqh | `<mt5sim/Object.hpp>` |
| Trade/Trade.mqh | `<mt5sim/Trade/Trade.hpp>` |
| Trade/PositionInfo.mqh | `<mt5sim/Trade/PositionInfo.hpp>` |
| Arrays/ArrayDouble.mqh | `<mt5sim/Arrays/ArrayDouble.hpp>` |
| Indicators/Trend.mqh | `<mt5sim/Indicators/Trend.hpp>` |
| Expert/Expert.mqh | `<mt5sim/Expert/Expert.hpp>` |

Only `include/mt5sim/` is installed for the simulator SDK. Do not install
or import bare `Trade/`, `Arrays/`, `Math/` or similar directories into a
global C++ include tree. CMake's exported targets provide the correct include
root.

## Find functionality by family

| Directory | Typical use |
| --- | --- |
| Arrays, Generic | Array, collection, comparison and sorting classes. |
| Strings | String helper classes. |
| Trade, Expert | Trade, account, position and expert framework classes. |
| Indicators | Series and indicator wrapper classes. |
| Charts, ChartObjects | Chart abstractions and supported drawing objects. |
| Canvas, Controls | Canvas rendering, GUI controls and associated event/state abstractions. |
| Graphics, WinAPI | Ported graphics/math and Windows-like types/functions. |
| Files, Tools | File classes and utility helpers. |
| Math | Mathematical and statistical facilities, fuzzy and ALGLIB-related implementations. |
| OpenCL | SDK-side OpenCL classes/wrappers, subject to runtime/build capabilities. |
| mql5 | Fundamental types, functions, runtime access and supporting implementations. |

The presence of a header is useful evidence of a source surface; it is
not proof that every corresponding original method, backend or event is
implemented equivalently. Some classes expose C++-specific implementations
or compatibility behavior. Inspect the exact released header and class
contract that your program uses.

The runtime wrappers in `mt5sim/mql5/` and the mirrored library headers in
`mt5sim/Trade/` etc. do not create an alternate program runtime.
Both reach the same host when terminal operations are required.

## Built-in functions versus native indicator programs

Do not confuse:

- Built-in indicator constructors and runtime calculation blocks.
- Standard Library indicator wrappers under `mt5sim/Indicators/`.
- Separately compiled native Indicator programs (from the indicator
  producer or your own code).

An indicator header is not a stand-alone loadable indicator library.
Conversely an installed .so/.dll module is not a C++ include dependency.
Use [Indicator consumption](indicator-handles.md) or
[Indicator development](indicator-development.md) for the corresponding
workflow.

## Assess compatibility before porting

1. Locate the native header matching each include.
2. Compile a small standalone probe against your released SDK.
3. Inspect method signatures, return/ownership contracts and errors.
4. Compare actual numeric behavior with a small independent reference.
5. Exercise host-side operations in a real replay when needed.

Math or collection classes can often be tested without a host, whereas
file, chart, trade and runtime indicator calls can depend on the current
runtime or specific platform/build facilities. Do not mistake compile
success for behavior parity.

See [Porting MQL5 to C++](porting.md) for the release's compatibility
boundaries and language mappings.
