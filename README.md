# MarketForge Suite (mt5-suite)

MarketForge Suite is a modular trading research and development toolchain for
Linux and Windows. It brings historical market data, a native C++ trading
simulator, research, machine learning and workflow automation together in a
common environment for developing and evaluating MetaTrader 5-style trading
strategies.

**[Download the latest stable release](https://github.com/develloup/mt5-suite/releases/latest)**
· **[User handbook](https://develloup.github.io/mt5-suite/)**
· [Report an issue](https://github.com/develloup/mt5-suite/issues)

The tools can be used independently or as a complete workflow, from downloading
market data and investigating trading ideas to training models and evaluating
strategies on historical data.

## What is included?

| Tool | What you can do with it |
| --- | --- |
| [MarketForge Data Manager](documentation/market-data/data-manager.md) | Download and update historical market data, manage instruments and inspect data availability and coverage through a graphical interface. |
| [MarketStore](documentation/market-data/marketstore.md) | Convert and organize historical ticks and candles in a shared, indexed data store for simulation, research and model training. |
| [MarketForge Simulator](documentation/simulator/index.md) | Run historical backtests with native Expert Advisors, replay ticks, inspect charts and indicators, and perform strategy testing and optimization. Available as a GUI and a command-line application. |
| [EA & Indicator SDK](documentation/sdk/index.md) | Develop your own Expert Advisors and indicators in C++ using the simulator's MetaTrader-style APIs, or port existing MQL5 source programs to compatible native modules. |
| [Market Research](documentation/research/index.md) | Investigate market behavior, formulate hypotheses, identify events and patterns, and evaluate forward outcomes using MRQL, classic queries and study matrices. |
| [Machine Learning](documentation/machine-learning/index.md) | Generate features and labels, prepare datasets, train and evaluate tabular or sequence models, and produce predictions and compatible model artifacts. |
| [Native Model Inference](documentation/inference/index.md) | Integrate trained models with C++ applications and Expert Advisors using compatible LightGBM, XGBoost, CatBoost or PyTorch inference backends. |
| [Pipelines (PISL)](documentation/pipelines/index.md) | Define repeatable data preparation, training, prediction and evaluation workflows with reusable stages, a pipeline language and artifact caching. |
| [Orchestration (ORSL)](documentation/orchestration/index.md) | Coordinate model and simulator workloads, run experiments across markets and periods, and evaluate and compare results. |

The market-data tools support Dukascopy, HistData, MetaTrader-specific
acquisition and registered external tick archives, subject to the applicable
provider and platform requirements. MarketStore gives the tools a common
foundation without requiring each application to maintain its own converted data.

## How the tools work together

```mermaid
flowchart TD
    Data["Historical market data"] --> Manager["Data Manager / conversion"]
    Manager --> Store["MarketStore"]
    Store --> Research["Market Research"]
    Store --> ML["Machine Learning"]
    Store --> Simulator["Trading Simulator"]
    Research -. informs .-> ML
    Research -. informs .-> EA["Expert Advisors / Indicators"]
    ML --> Model["Trained model"]
    Model --> Inference["Native Inference"]
    Inference --> EA
    SDK["C++ SDK"] --> EA
    EA --> Simulator
    Simulator --> Results["Backtests and evaluation"]
    Pipeline["PISL pipelines"] -. automate .-> ML
    Orchestration["ORSL orchestration"] -. coordinates .-> Pipeline
    Orchestration -. coordinates .-> Simulator
```

You do not need machine learning, research queries or an orchestration to
run a conventional EA backtest. The simulator also works with compatible
prepared historical data without a running MetaTrader 5 terminal.

## Releases and installation

Download the installer or SDK for your platform from the
[GitHub Releases](https://github.com/develloup/mt5-suite/releases) page.
Each stable Suite release brings together compatible versions of the native
applications, SDK, Python tools and inference libraries.

| Platform / package | Distribution | Purpose |
| --- | --- | --- |
| **Windows x64** | `marketforge-v<version>-windows-x64-setup.exe` | Interactive per-user installer with simulator, native inference runtimes, SDK, optional Python setup and desktop/Start Menu shortcuts. |
| **Linux x86-64** | `marketforge-suite_<version>_amd64.deb` | Debian-format application package for compatible Ubuntu-based environments. Includes native applications, SDK and Python setup tooling. |
| **Standalone C++ SDK – Linux/Windows** | `marketforge-v<version>-sdk-<platform>-x64-all-backends.zip` | SDK headers, compatible runtime libraries and native inference backends for developing your own C++ applications and modules. |
| **Python packages** | Python distributions / managed environment | Market data, Models, Research, Pipeline and Orchestrator packages used by the Python toolchain. |

The precise asset names, supported platforms, interpreters and compatibility
requirements are specified by the selected release. Install from these public
release assets; no component source checkout is required for ordinary use. Verify downloaded
assets using the published checksum information. Use matching release
versions of the simulator, SDK and native libraries.

### Windows

1. Download and run the Windows installer.
2. Select your program and data directories and optional Python components.
3. Launch **MarketForge Simulator** from the Start Menu.
4. To use the Data Manager, research, machine learning or automation tools,
   configure the managed Python environment and open **MarketForge Terminal**.

See the [Windows installation guide](documentation/getting-started/installation-windows.md).

### Linux

Download the corresponding `.deb` package and install it using APT.
For example, for the v1.1.0 package:

```bash
sudo apt install ./marketforge-suite_1.1.0_amd64.deb
```

Launch the simulator from the desktop application menu or run:

```bash
mt5sim-gui
```

For the Python-based tools, configure the managed Python environment
as your normal user:

```bash
marketforge-python-setup --profile base
marketforge-terminal
```

See the [Linux installation guide](documentation/getting-started/installation-linux.md)
and [Python environment](documentation/getting-started/python-environment.md)
for supported prerequisites and optional dependencies.

### Your workspace

The installation keeps application binaries separate from user data.
Historical archives, MarketStore, your own EAs, indicators, model artifacts,
definitions, configuration, logs and results live in the selected workspace.

The native simulator does not require the Python environment. Data Manager,
research, machine learning, pipelines and orchestration use the managed
Python toolchain. Historical data and existing private strategies or
trained models are not supplied automatically.

## Getting started

| If you want to ... | Start here |
| --- | --- |
| Install and configure the Suite | [Installation and requirements](documentation/getting-started/installation.md) |
| Download and prepare historical data | [Data Manager quick start](documentation/getting-started/quick-start-data-manager.md) |
| Run your first historical backtest | [First backtest](documentation/getting-started/quick-start-backtest.md) |
| Develop an EA or indicator | [C++ SDK](documentation/sdk/getting-started.md) |
| Conduct market research | [First research experiment](documentation/research/workflow.md) |
| Train and evaluate a model | [First ML experiment](documentation/machine-learning/workflow.md) |
| Integrate model inference | [First native prediction](documentation/inference/quick-start.md) |
| Automate processing and experiments | [First pipeline](documentation/pipelines/workflow.md) and [first orchestration](documentation/orchestration/workflow.md) |

## Documentation

The [MarketForge Suite handbook](https://develloup.github.io/mt5-suite/)
documents the latest reviewed stable release, not the current development
branch. Until the first GitHub Pages publication, the handbook is available
directly in the [documentation directory](documentation/index.md) of this
public repository.

It includes installation guides, tool-specific documentation, tutorials,
a developer guide for your own programs and workflows, a command-line and
configuration reference, and troubleshooting.

See [Tools at a glance](documentation/getting-started/toolbox.md) for the
available applications and commands, or [Troubleshooting](documentation/troubleshooting/index.md)
if you encounter a problem.

## Project access and support

This repository is the public entry point for MarketForge Suite. It provides
release downloads, the user handbook and the issue tracker for the entire
toolchain.

Only this Suite repository is currently public. Access to the private
component sources is not required to install and use the distributed
applications, run the Python tools or develop your own compatible EAs
and indicators using the released SDK. Start with the installer or SDK for your platform
rather than attempting to clone component repositories.

For questions and reproducible problems with any released tool, use the
[MT5 Suite issue tracker](https://github.com/develloup/mt5-suite/issues).

## License and publication scope

Copyright (c) 2026 Develloup.

The independently authored, project-owned toolchain code and documentation
are licensed under the [GNU General Public License, version 3 or later](LICENSE)
(`GPL-3.0-or-later`). Third-party code, data and assets retain their own
terms. Existing valid license grants are unaffected; see
[third-party notices and licensing scope](THIRD_PARTY_NOTICES.md).

The public release policy covers the toolchain and independently authored
public examples. Existing private models, concrete pipelines, orchestration
definitions, research queries and derived artifacts remain proprietary and
are excluded from the intended public distribution. Users can create and
run their own definitions and models using the supplied tools.

**Publication note:** The existing DSL release job has not yet been adapted
to this exclusion policy. Public release publication must wait until the
release boundary is enforced.

MarketForge Suite is intended for research, development and historical
evaluation. It is not a brokerage service or a guarantee of future trading
performance.
