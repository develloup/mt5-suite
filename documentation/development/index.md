# Developer Guide

This guide is for users developing their own applications against
the released MarketForge toolchain: Expert Advisors, indicators,
inference clients, research scripts and automated data/model workflows.
It is not a guide to maintaining the suite repository, its CI jobs,
release automation or internal implementation.

## Choose a development interface

| Goal | Start here |
| --- | --- |
| Organize your own project | [Application projects and interfaces](projects.md) |
| Write native modules or inference clients | [Native application development](native.md) |
| Build research and model automation | [Python and DSL development](python.md) |
| Verify your own program or experiment | [Testing user applications](testing.md) |

Use the [EA and Indicator Development](../sdk/index.md) chapter for
the native SDK contract and the [Model Inference](../inference/index.md)
chapter for prediction and deployment. Use the tool-specific CLI
references and APIs for data, research, pipelines and orchestration.

The guide assumes an installed v1.1.0 SDK/runtime or the matching
released Python packages. You do not need access to the project's
private model or research repositories to build your own applications.

Licensing and the public/private content boundary are explained in
[Open source and licensing](../introduction/licensing.md).
