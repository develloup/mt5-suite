# Getting Started

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

This chapter takes you from the v1.1.0 release download to a first local
historical simulation. You do not need a source checkout, a MetaTrader
account or an existing model definition for the basic workflow.

## Choose an installation

| If you want to … | Install or configure … |
| --- | --- |
| Run the native simulator and its bundled EA/indicator modules | Native Suite installation |
| Download, convert and inspect market data using Data Manager | Suite and managed Python tools |
| Use research, model, pipeline or orchestration tools | Suite and managed Python tools |
| Develop a native EA, indicator or inference integration | Matching C++ SDK and compiler; Python setup only for workflows that need it |

The managed installer separates its installed application from your data and
generates a per-user Python environment. You can install the native simulator
first and add Python later.

## Installation sequence

1. [Check requirements and select a release asset](installation.md).
2. Install on [Linux](installation-linux.md) or [Windows](installation-windows.md).
3. [Set up the Python environment](python-environment.md) if you need Python tools.
4. Understand your [workspace and data directories](workspace.md).
5. [Verify the installation](verification.md).
6. Complete the [quick start](quick-start.md) using Data Manager, command-line
   tools and the simulator.

```mermaid
flowchart TD
    Download["v1.1.0 installer"] --> Native["Native installation"]
    Native --> VerifyNative["Verify simulator and paths"]
    Native --> Python["Managed Python setup"]
    Python --> Terminal["MarketForge Terminal"]
    Python --> DM["Data Manager"]
    DM --> Data["Prepared market data"]
    Terminal --> Data
    Data --> Sim["First backtest"]
    VerifyNative --> Sim
```

If you already have compatible MarketStore data, you can skip the download
and conversion steps and use the native simulator directly.

## Additional resources

- [Tools at a glance](toolbox.md): select a utility by its task.
- [Updating and uninstalling](maintenance.md): keep workspace files while
  replacing the installed version.
- [Troubleshooting](../troubleshooting/index.md): diagnose failures before
  attempting another installation.
