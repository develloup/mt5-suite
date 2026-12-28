# EA & Indicator Development

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The MarketForge C++ SDK lets you write native Expert Advisors (EAs) and
indicators for the [Trading Simulator](../simulator/index.md). It exposes
MQL5-style runtime functions, the ported Standard Library headers and
program-module contracts in C++23. It is not a compiler for MQ5 or EX5
programs.

## Choose a development task

| Task | Guide |
| --- | --- |
| Install the SDK and verify the toolchain | [Getting started with the C++ SDK](getting-started.md) |
| Configure a separate CMake project | [Building and deploying programs](build.md) |
| Write a minimal EA | [Expert Advisor tutorial](expert-advisor.md) |
| Declare inputs, choices and program properties | [Inputs and metadata](inputs.md) |
| Understand runtime interfaces and program lifetimes | [Trading, market data and indicator APIs](api.md) |
| Read quotes, ticks and candle series | [Time series and arrays](series.md) |
| Submit and inspect simulated trade requests | [Trading and account APIs](trading.md) |
| Use indicator handles from an EA | [Indicator consumption](indicator-handles.md) |
| Build a native indicator and plot data | [Indicator development](indicator-development.md) |
| Find the supplied native indicator modules | [Native indicator catalog](indicator-catalog.md) |
| Find Standard Library headers | [Standard Library](standard-library.md) |
| Translate an authorized MQL5 program | [Porting MQL5 to C++](porting.md) |
| Use external shared libraries or inference | [Native dependencies](dependencies.md) |
| Verify program behavior and diagnose problems | [Testing and debugging](testing.md) |

## Component boundaries

| Component | Role |
| --- | --- |
| mt5-simulator-cpp | Owns the simulator runtime, public MQL5-style SDK and Program ABI. |
| mt5-trading-common-cpp | Provides native data/calendar and MarketStore access. |
| mt5-ea-cpp | Native EA producer programs using the simulator SDK. |
| mt5-indicator-cpp | Native indicator producer programs using the same SDK. |
| mt5-inference-cpp | Separate native inference library and API for model consumers. |

The SDK supplied with Suite v1.1.0 contains the public CMake packages,
headers and compatible binary dependencies. You do not need access to
the producer repositories to create a new native module.

```mermaid
flowchart LR
    Program["Your C++ EA / indicator"] --> ABI["Program ABI and SDK wrappers"]
    ABI --> Runtime["Simulator runtime"]
    Runtime --> Common["Common / MarketStore"]
    Program --> Dependency["Optional native library"]
```

Write ordinary C++ code within the program and use the SDK wherever it
interacts with the virtual terminal. The program runtime belongs to the
host. Do not copy simulator-internal implementations into a new module
or create a second runtime to access the host's data.

The tutorials use small original examples for diagnostics and visual
calculation; they contain no proprietary models or trading strategies.

## Recommended sequence

1. Build the examples shipped with the matching SDK.
2. Build the independent tutorial EA and check its ABI with `mt5sim-cpp`.
3. Run a small deterministic historical test.
4. Build the tutorial indicator and inspect its output.
5. Add inputs, data access, order requests or dependencies only after the
   minimal program works.
6. Maintain separate numerical and runtime tests for any port.

Documented API groups are a compatibility guide, not a guarantee of
complete MetaTrader behavior for every function or overload.
