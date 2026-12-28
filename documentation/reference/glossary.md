# Glossary

| Term | Meaning in the suite |
| --- | --- |
| ABI | Application binary interface; host/module binary compatibility contract. |
| API | Callable or programmable interface. |
| Artifact | Produced file or directory consumed by another stage or retained for analysis. |
| Anchor | Selected event from which research metrics or forward horizons are measured. |
| Ask | Quoted asking price. |
| Availability | Rules and observations determining expected, recorded, closed or unavailable raw data dates. |
| Backtest | Evaluation of trading logic on historical market data in the simulator. |
| Backend | Implementation family used for training or native inference. |
| Bid | Quoted bidding price. |
| Broker calendar | Clock and boundary rules determining trading-period aggregation. |
| Candle | Aggregate of market observations over a timeframe bucket. |
| Canonical symbol | Shared instrument identity mapped from provider-specific names. |
| Catalog | MarketStore index of logical data and physical storage. |
| Closed day | Uncovered UTC day excluded by an applicable closure rule. |
| Confirmed empty | Recorded successful provider interaction with no available observations for a day. |
| Data resolver | Component that selects the registered source and identity for a requested instrument. |
| Dataset | Aligned collection of features, targets and relevant metadata for model processing. |
| Discovery | Research operation searching candidate relationships or patterns according to a declared query. |
| EA | Expert Advisor; compatible native program implementing trading logic. |
| Execution profile | Orchestration definition describing execution settings for workloads. |
| Feature | Input used by a model or computed in a feature pipeline. |
| Fold | One defined train/evaluation partition in a repeated temporal evaluation. |
| Forward horizon | Future observation interval measured from a selected research event. |
| Forward test | Evaluation on a separate forward period according to the test configuration. |
| Frame | Optimization-pass result data exchanged through supported tester frame APIs. |
| Inference | Applying a trained model to input to produce predictions. |
| Indicator | Program or calculation producing time-series values from market or other input. |
| Label | Target used for supervised training. |
| Leakage | Information from future/evaluation data incorrectly entering fit or training inputs. |
| MarketStore | Indexed prepared market-data storage used by suite components. |
| Market Watch | Simulator view of available/selected market instruments and their data context. |
| Model artifact | Persisted trained model and supporting metadata/definitions/state in a compatible contract. |
| Model definition | Declared market, dataset, feature, preprocessing, training and related settings. |
| MRQL | Market research query language supported by the research tool. |
| Native archive | Source-side raw data layout read by the converter, before prepared storage. |
| Orchestration | Coordination of workloads and executions, including configured experiments. |
| ORSL | Orchestration source language compiled to orchestration configuration. |
| Parity | Agreement between outputs of different paths under corresponding inputs and contracts. |
| PISL | Pipeline source language compiled to pipeline configuration. |
| Pipeline | Composition of processing stages connecting input, transformations and artifacts. |
| Point | Instrument specification's price unit; not interchangeable with absolute slippage. |
| Preprocessing state | Fitted transform parameters that must be reused for corresponding evaluation/inference. |
| Provider | Source of market observations. |
| Provenance | Recorded identities and settings linking a result to its inputs and processing. |
| Release | Published stable distribution of the suite. |
| Replay | Historical tick processing in the simulator for the requested interval. |
| Revision | MarketStore catalog/data snapshot identity used for consistency and reproducibility. |
| SDK | Headers and interfaces for creating compatible user programs. |
| Segment | In storage: a physical data structure managed by MarketStore; in research: a selected group of events. |
| Sequence | Ordered window of observations used by a sequence model. |
| SET | Preset format for declared program input values and supported optimization ranges. |
| Slippage | Difference in execution price represented by the configured execution semantics. |
| Spread | Difference between ask and bid. |
| Stage | Individual processing operation in a pipeline. |
| Store | Prepared indexed market-data root, distinct from raw source archives. |
| Study | Research configuration covering multiple cases and/or instruments. |
| Symbol | Identifier of an instrument in the relevant provider or canonical namespace. |
| Tick | Timestamped market observation, typically including bid/ask. |
| Timeframe | Candle bucket specification such as M5 or H1. |
| Trading session | Period during which a market is treated as open under the applicable rules. |
| UTC | Coordinated Universal Time, used for stored market timestamps. |
| Validation | Depending on context: schema/format check or evaluation on held-out data. |
| Warm-up | Earlier history used to initialize program or indicator state. |
| Workload | Task coordinated by an orchestration. |
| Workspace | User root containing data, configuration, modules, environments and results. |
