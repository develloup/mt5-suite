# DSL publication boundary

The public Suite ships the generic DSL compilers, model and pipeline engines, research and orchestration tools. Private content from `mt5-models`, `mt5-orchestrations` and `mt5-research-queries` is not a release input. No compiled configuration archive, DSL build attestation or dedicated DSL wheelhouse is published. Workspace paths and user-authored definitions remain supported.

Historical locks and published assets are unchanged. Historical DSL rebuilds require the original Suite commit and authorization to access the private content; the current public CI no longer offers a DSL rebuild workflow. Historical helper code remains for reading legacy evidence, not for new public releases.

Use a new RC version for the changed release graph. Do not resume a draft created with the former private-content graph.
