# Loading native programs and inference dependencies

The Suite's simulator executes native C++ shared-library programs built
against the matching native SDK. Its program API identifies the category
and exposes supported inputs and execution hooks.

## Select the right program

| Type | Supported frontend workflow |
| --- | --- |
| Expert Advisor | CLI run, GUI Single test / Complete optimization and supported Market Watch chart attachment. |
| Indicator | GUI Indicator tester mode and chart attachment. |
| Script / Service | Program types exist in the shared loader/API, but no general Script/Service execution workflow is exposed in these frontends. |
| MetaTrader EX5 / MQ5 | Not directly executable by this native simulator. |

Compile your own native EA using the SDK or use a compatible module from the
released installation. Linux normally uses `.so`, Windows `.dll`. Merely
renaming a file does not convert it to native SDK format. Programs must
match the processor architecture, ABI, platform and dependency requirements.

Only load native code you trust. It executes in the local simulator process;
the historical trade environment is not a security sandbox for arbitrary
native programs.

## Inspect an EA

```bash
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
```

Both commands require an Expert Advisor, not a stand-alone indicator.
They help diagnose loading, program type and declared input metadata;
they do not guarantee valid simulation behavior with every dataset.

## Native dependency search order

For an EA that declares program dependencies, the resolver searches:

1. Directory containing the EA.
2. Explicit repeatable `--library-path` directories in command order.
3. `<project-root>/Libraries`.
4. `<project-root>/MQL5/Libraries` (legacy fallback).

The matching native platform name variants are tried within each directory;
the search is not recursive. Explicit directories must exist. An absolute
dependency name bypasses the directory search. The GUI Environment's
Libraries directory contributes to the search for compatible native
programs; existing explicit paths retain priority.

Operating-system dynamic loader dependencies of the selected library still
must be resolvable by the OS. An added program search path is not a universal
replacement for appropriate runtime library packaging. Avoid sharing
unrelated compiler builds or changing global loader environment variables
to hide a dependency mismatch.

## Use a program with model inference

The native inference library is a separate dependency. A model-aware EA
may additionally require a separately provided local model directory and
backend runtime. These are different kinds of input:

| Input | Meaning |
| --- | --- |
| EA module | Contains the program that handles simulation and makes inference calls. |
| Native inference dependency | Contains inference implementation and supported backend integration. |
| Model directory | User-supplied trained model artifacts and their required metadata. |
| Program input values | Configure the EA, including any model-related parameters it declares. |

An illustrative invocation using the matching model inference EA, library
directory and your own compatible model directory:

```bash
mt5sim-cpp run --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --ea "$INFERENCE_EA" --library-path "$INFERENCE_LIB_DIR" \
  --ea-config "ModelDirectory=$MODEL_DIR" \
  --ea-config TradingEnabled=false \
  --symbol EURUSD --timeframe M5 \
  --start 02.07.2025 --end 02.07.2025 --calendar-mode utc \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/inference-example"
```

Set INFERENCE_EA, INFERENCE_LIB_DIR and MODEL_DIR to existing paths in your
installation and inspect the module's actual declared parameters first.
The example is not a claim that a trained model is shipped or works with
this symbol/timeframe. The example disables trading explicitly because
the module defaults to its specialized execution mode. The model's expected feature, time and input
contracts determine the suitable dataset. Models, proprietary queries and
private orchestration configurations are not included in the public release.

See [Inference](../inference/index.md) for the inference tools and
[SDK](../sdk/index.md) for compiling programs. Record model identity,
configuration and library versions along with each test.

## Missing library?

Read the complete loading error and its candidate paths. Check the
configured Libraries directory, the module architecture, the matching
native dependencies and ABI. In the GUI refresh the program navigator
after installing a module, and stop active replay/test runs before
replacing native program binaries.
