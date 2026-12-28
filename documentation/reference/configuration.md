# Configuration reference

The configuration interfaces in v1.1.0 belong to the tools that consume them. There is no single universal configuration file. A workspace root selects shared directories; it does not select a model definition, data provider or research query.

| Configuration area | Reference |
| --- | --- |
| Root, Python environment, path resolution | [Environment and paths](environment.md) |
| Data sources, instruments, coverage, simulation and EA settings | [Market and simulator configuration](configuration-data.md) |
| Model, research, pipeline and orchestration definitions | [Workflow configuration](configuration-workflows.md) |

## Select the right layer

| Question | Correct layer |
| --- | --- |
| Where are user files and prepared data? | Managed workspace and explicit root/store arguments |
| Which name does a provider use for an instrument? | Instrument mapping |
| Is a date expected to contain raw market data? | Availability policy |
| When does a candle begin? | Calendar mode and boundary configuration |
| What account and symbol properties are simulated? | Simulator TOML and invocation settings |
| Which EA parameters are active? | EA input declaration, SET preset and explicit overrides |
| Which features, labels and model are used? | Model definitions and saved artifacts |
| What operations should run? | Query, pipeline or orchestration configuration |

Keep local overrides separate from reusable definitions. An explicit path is generally the most reliable way to select an input when reproducing a run, but only use options the target command actually accepts. Save effective resolved inputs with results; copying only the top-level configuration file may omit imports, referenced definitions and environment settings.
