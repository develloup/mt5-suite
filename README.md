# MT5 Tools

Supporting tools, utilities and shared configuration files for the MT5 trading
and simulation ecosystem.

This repository collects reusable development and maintenance utilities that
complement the MT5 simulator, market data and trading research projects.

## Repository structure

| Path | Description |
| --- | --- |
| `dukascopy/availability.jsonnet` | Dukascopy-specific historical data availability, weekend rules and market holiday closure candidates. |
| `marketdata/instruments.jsonnet` | Provider-independent instrument catalog, canonical symbols, instrument groups and descriptions. |
| `vscode/` | VS Code extension management script and maintained extension lists. |
| `kdiff3-mql5` | Directory comparison helper for MQL5 sources and their C++ ports. |

## Market data configuration

The Jsonnet files contain configuration and metadata, not historical market data.
They are intended for use with the corresponding market data tools in the MT5
suite.

- `dukascopy/availability.jsonnet` describes provider-specific availability and
  candidate full-day UTC market closures. Closure rules and historical start
  dates are not guarantees of actual tick availability. Use the downloader's
  `--update-closed` option to verify skipped closure candidates where applicable.
- `marketdata/instruments.jsonnet` defines canonical instrument groups and
  descriptions independently of the data provider.

## MQL5-to-C++ source comparison

The `kdiff3-mql5` Bash utility builds a cached symbolic-link tree for the MQL5
sources and maps their extensions to the corresponding C++ extensions:

- `.mqh` → `.hpp`
- `.mq5` → `.cpp`

Other file names and relative paths are preserved.

Requires Bash, KDiff3 and the Linux command-line utilities used by the script.

```bash
./kdiff3-mql5 --help

./kdiff3-mql5 ~/MQL5/Include \
  ~/Projects/Production/mt5-simulator-cpp/include/mt5sim
```

Use `--refresh` after adding, removing or renaming source files and
`--subdir` to restrict the comparison to a relative subdirectory.

Enable recursive comparison and following file links in KDiff3.
Use comparison mode only: merge and write operations may modify the original
source files through the symbolic links.

## VS Code extension management

The Python utility uses the VS Code `code` command and assumes a standard
Linux VS Code installation.

```bash
python3 vscode/vscode-extension-manager.py --help
python3 vscode/vscode-extension-manager.py list
python3 vscode/vscode-extension-manager.py backup
python3 vscode/vscode-extension-manager.py reinstall vscode/vscode-extensions.txt
```

The `backup` command saves the current extension list to
`~/vscode-extensions.txt`. The repository also contains maintained extension
lists that can be supplied explicitly.

**Caution:** The `prune` command uninstalls extensions not present in the
specified list. The `clean` and `reset` commands stop VS Code, move the current
extension directory to a backup (replacing the previous backup when present),
and delete selected VS Code cache and storage directories. Save your work and
back up important settings and extension data before running these commands.

## Related projects

- `mt5-simulator-cpp`
- `mt5-trading-common-py`
- `mt5-trading-pipeline-py`
- `mt5-trading-research-py`
- `mt5-trading-orchestrator-py`
- `mt5-ea-cpp`
- `mt5-indicator-cpp`
- `mt5-inference-cpp`

This repository is a collection of standalone tools and configuration files;
no common build or installation step is required.
