# Tools at a glance

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

This index helps you choose a command or application in v1.1.0. It
lists the 44 Python console entry points declared by the five component
packages in the maintained functional baseline, plus the native tools
and managed launchers. It is not a full argument reference.

Run the commands from [MarketForge Terminal](python-environment.md)
after setting up the Python tools. Provider-specific operations can require
additional supported dependencies, data access or a terminal connection;
availability of a command does not mean all remote data are accessible.

## Native applications

| Tool | Purpose |
| --- | --- |
| `mt5sim-cpp` | Native simulator CLI, EA inspection and historical simulation |
| `mt5sim-gui` | Native simulator GUI, chart and Strategy Tester workflows |
| `mt5-inference-cli` | Native inference command-line interface |

See [Trading Simulator](../simulator/index.md) and
[Model Inference](../inference/index.md).

## Managed setup and launchers

| Linux command / Windows CMD launcher | Purpose |
| --- | --- |
| `marketforge-python-setup` / `marketforge-python-setup.cmd` | Create or select a valid per-user Python environment |
| `marketforge-python-doctor` / `marketforge-python-doctor.cmd` | Inspect the installed Python environment |
| `marketforge-terminal` / `marketforge-terminal.cmd` | Enter the release-specific workspace and terminal |
| Windows Developer Terminal | Select the compatible SDK/compiler context |

## Data acquisition and inspection

See the [corresponding guide](../market-data/index.md).

| Command | Purpose |
| --- | --- |
| `mt5-data-manager` | Graphical data management, coverage, download and conversion |
| `mt5-sync-instruments` | Synchronize instrument metadata |
| `mt5-convert` | MarketStore conversion, status, verification and maintenance |
| `mt5-download-dukascopy-ticks` | Download Dukascopy raw ticks |
| `mt5-update-dukascopy-ticks` | Update an existing Dukascopy archive |
| `mt5-status-dukascopy-ticks` | Inspect Dukascopy download coverage |
| `mt5-list-dukascopy-symbols` | Discover Dukascopy instruments |
| `mt5-migrate-dukascopy-symbol-paths` | Migrate legacy Dukascopy symbol directory naming |
| `mt5-download-histdata-ticks` | Download HistData ticks using the supported provider integration |
| `mt5-update-histdata-ticks` | Update a HistData archive |
| `mt5-status-histdata-ticks` | Inspect HistData archive coverage |
| `mt5-download-mt5-ticks` | Acquire ticks through the MetaTrader provider interface |
| `mt5-convert-ticks` | Convert tick files |
| `mt5-convert-candles` | Convert candle files |
| `mt5-view-data` | Inspect market data |
| `mt5-validate-data` | Validate market data |
| `mt5-compare-data` | Compare market datasets |
| `mt5-export-bar-boundaries` | Export MetaTrader-aligned bar boundary information |
| `mt5-sec-edgar-probe` | Probe SEC EDGAR provider integration |
| `mt5-download-sec` | Download supported SEC data |

## Model preparation, training and prediction

See the [corresponding guide](../machine-learning/index.md).

| Command | Purpose |
| --- | --- |
| `mt5-generate-features` | Generate feature data |
| `mt5-generate-labels` | Generate training labels |
| `mt5-generate-training-dataset` | Assemble training datasets |
| `mt5-split-training-dataset` | Split datasets |
| `mt5-preprocess-training-dataset` | Preprocess training data |
| `mt5-train-model` | Train a supported model |
| `mt5-predict-model` | Generate model predictions |
| `mt5-build-sequences` | Build sequence-model inputs |
| `mt5-train-sequence-model` | Train a supported sequence model |
| `mt5-predict-sequence-model` | Predict with a sequence model |
| `mt5-convert-pytorch-checkpoint` | Convert a supported PyTorch checkpoint |
| `mt5-model-check` | Validate model specifications |
| `mt5-create-benchmark-run` | Create a benchmark run |
| `mt5-compare-benchmarks` | Compare benchmark results |

## Research, pipelines and orchestration

See the [corresponding guide](../architecture/languages.md).

| Command | Purpose |
| --- | --- |
| `mt5-research` | Execute supported research/query workflows |
| `mt5-compile-pisl` | Compile PISL specifications |
| `mt5-run-pipeline` | Execute a pipeline |
| `mt5-run-ml-folds` | Run ML fold evaluations |
| `mt5-analyze-ml-folds` | Analyse fold results |
| `mt5-export-ml-signals` | Export supported ML signal representations |
| `mt5-audit-ml-signal-hours` | Inspect signal distribution by time |
| `mt5-compare-evaluations` | Compare evaluation results |
| `mt5-compile-orsl` | Compile ORSL specifications |
| `mt5-orchestrate` | Coordinate orchestration execution |

The individual tool guides and [CLI reference](../reference/cli.md)
describe the supported arguments and complete workflows. Use each installed
command's `--help` for its actual syntax. No existing proprietary models,
queries, pipelines or orchestration inputs are needed to consult this index.
