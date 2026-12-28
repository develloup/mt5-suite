# Tutorials

Choose a task and follow it from inputs through commands to an
observable result. These learning paths connect the detailed
tool chapters without requiring access to the project's private
strategies, model definitions, orchestration definitions or research
queries. All examples are for v1.1.0.

## Learning paths

| Goal | Tutorial | What you produce |
| --- | --- | --- |
| Prepare historical data | [Your first market data](market-data.md) | Verified MarketStore series or a disposable synthetic store |
| Run a historical simulation | [Your first backtest](backtest.md) | EA run report and effective settings |
| Ask a data-driven question | [Your first research query](research.md) | Validated MRQL and a timestamp-aware result |
| Fit and deploy a model | [Training and deploying your first model](machine-learning.md) | Canonical model artifact, test evaluation and native vector check |
| Automate processing | [Your first pipeline and orchestration](automation.md) | PISL/ORSL sources, resolved runs and resume evidence |
| Build your own native code | [Your first EA and indicator](sdk.md) | Compatible EA/indicator modules, observable callback/plot behavior |

Use the [installation and verification guide](../getting-started/index.md)
before starting. Linux/Bash commands below assume an initialized
MarketForge Terminal; where shell syntax differs, Windows users can
follow the platform-specific instructions in the linked tool chapters.

## Select the data path

- **Historical EA test:** acquire real EURUSD data for the short
  example range. This requires provider access and converted ticks.
- **Offline data, research and preparation:** use independently
  generated TESTFX samples in a new disposable directory. This does
  not need provider access.
- **Model training:** generate the supplied 180-candle sample.
  The selected LightGBM dependency and native library must exist
  in the appropriate released environment.

The synthetic data samples have different lengths and purposes.
The 24-candle ResearchStore is not the 60-candle automation example
or the 180-candle model example. Do not mix their inputs implicitly.
The tutorials do not require a live trading account.

## How to verify progress

Each tutorial describes observable evidence, such as a stored
series, completed run, compiled definition, valid artifact or
numeric check. A successful smoke test establishes a tool contract;
it is not evidence that an EA or a model will make money.

Keep each experiment in its own workspace or use a unique output
directory. Do not delete production data, overwrite existing
models or publish private outputs just to reproduce an example.

The individual tool guides provide the complete option and API
references. For independent development with the SDK or Python
interfaces see the [Developer Guide](../development/index.md).
