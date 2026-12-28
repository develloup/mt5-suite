# Native application development

A native program uses public SDK headers, exported targets
and a supported runtime or inference ABI. Build an independent
CMake project using the SDK supplied with the installed release.

## Select the artifact type

| Artifact | Interface | Runtime |
| --- | --- | --- |
| EA module | MT5Sim Program API and EA event callbacks | Simulator |
| Indicator module | Program API, indicator descriptor and calculation bridge | Simulator chart or indicator tester |
| Inference client | C inference ABI and loaded compatible backend | Your native application |
| EA using inference | Both program API and inference API/binding | Simulator with compatible model |
| Independent data reader | Supported Common C++ SDK | Your native application |

A native module is not a Python pipeline stage. An EA loaded by
the simulator is not the same binary as a genuine MetaTrader
Expert Advisor. Match the ABI of the intended host.

## Build your own project

Start from [SDK build](../sdk/build.md).
Use the actual SDK installation and discover exported targets:

- `MT5Sim::plugin_api` and `MT5Sim::sdk` for native program modules.
- `MT5TradingCommon::common` for independent data access when needed.
- `MarketForge::inference_headers` for inference API headers.
- `mt5::inference` for a standalone linked client using the
  selected compatible backend package.

The individual [inference deployment guide](../inference/deployment.md)
defines how to consume the packaged header and library interfaces.
The four production inference backends are separate native libraries;
an application selects the compatible family, not a universal model
driver that switches on filename.

Use C++23 with the matching compiler, architecture and runtime
library. Build outside the installed suite. Install custom EA and
indicator modules only in the user-selected workspace. Do not mix
different release header and shared library versions.

## Implement and test in layers

For an EA, register the static callback table and bind the host
runtime. Validate inputs and resource readiness in initialization;
use tick and completed-bar events according to your requirements.
Release resources on deinitialization.

For an indicator, export a compatible descriptor and bind buffers.
Test plotting and calculation separately, especially with a
changed final bar, a new bar and a history reset.

For inference, first load the library and canonical model artifact.
Compare a fixed vector against the Python predictor. Only then
feed completed candle features or integrate prediction and policy
into an EA. A model's native vector contract does not prove that the
corresponding candle feature pipeline is implemented.

## Where to find full examples

- [Independent diagnostic EA](../sdk/expert-advisor.md).
- [Custom indicator](../sdk/indicator-development.md).
- [Authorized MQL5 porting](../sdk/porting.md).
- [C++ vector prediction](../inference/prediction.md).
- [Completed-candle inference](../inference/candles.md).
- [EA integration](../inference/integration.md).
- [Your first EA and indicator](../tutorials/sdk.md).

The result of this workflow is your own program or model
consumer, not a new suite release.
