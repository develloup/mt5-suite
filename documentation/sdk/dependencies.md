# Native dependencies and inference

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

An EA can declare native libraries through the independent Program
Dependencies API. The simulator resolves them before using their
interfaces. It does not interpret the dependency's application-level
purpose.

## Declaration contract

Include `<mt5sim/program_dependencies_api.h>` and optionally export
`mt5sim_get_program_dependencies_api()`. The version in the SDK is 1.

A Mt5SimProgramDependency contains a library identity and a required flag.
The returned Mt5SimProgramDependenciesApi contains api_version, count
and a pointer to stable descriptors. A nonzero required flag indicates
a missing dependency must fail loading. Optional dependencies need a
defined fallback or explicit unavailable result.

A declaration does not automatically call the library or verify its own
ABI. It makes the dependency known to the host resolver.

## Search and load

The simulator searches the program's directory, explicit --library-path
directories, project Libraries and legacy MQL5/Libraries in order. Absolute
names bypass the directory search. A library's own operating-system
dependencies still need to resolve using the packaging/loader rules.

Use the platform-specific interface in the supplied example code to
locate the already-loaded native symbol and check the returned API
table/version. Keep the corresponding library alive while those function
pointers/handles are used. Destroy any provider-created objects using that
provider's documented destruction functions before deinitialization.

See [Loading native programs](../simulator/programs.md).

## Inference client versus program dependency

The SDK packages lightgbm, xgboost, catboost and pytorch inference families
as independent alternatives.

| Consumer | CMake linkage |
| --- | --- |
| EA that resolves a declared inference dependency | MT5Sim::sdk and MarketForge::inference_headers; platform symbol lookup as needed. |
| Standalone inference client | mt5::inference for one selected family. |
| Developer's own compatible provider | MarketForge::inference_headers and an appropriately exported C API. |

Do not link a model-aware EA against a same-name backend DLL and also
expect the simulator to freely select a different declared backend.
Do not load multiple same-name backend implementations in one process.

The SDK helper selects the default lightgbm package for standalone linking.
To configure a different standalone backend use, for example:

```bash
cmake -S . -B build-xgboost -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DMARKETFORGE_SDK_ROOT="$MARKETFORGE_SDK_ROOT" \
  -DMARKETFORGE_INFERENCE_BACKEND=xgboost
cmake --build build-xgboost --parallel
```

This is a configure/build example for a project that includes the SDK helper;
selecting a family at build time is not equivalent to loading a specific
trained model at runtime.

The shipped examples include a no-trade inference EA, standalone client
and a small custom provider with a unique filename. Review these examples
for exact API version and symbol lookup. Do not replace the shipped
mt5_inference libraries with a tutorial provider.

## Model lifecycle

A model-aware program needs the actual local compatible model artifacts,
metadata and feature input contract. These are separate from headers,
libraries and Program Dependencies API. A correct native load does not
mean a model is present or has the right data features.

Bind the runtime/dependency, validate model artifacts and input dimensions,
create the provider/model object, then use it only in its valid lifetime.
Handle errors at each step and release resources even on a failed
initialization. Do not let inference callback failures appear as valid
zero predictions.

Private models, research definitions and pipelines are not needed to
build the SDK examples and are not published as part of this public
documentation. Use your own authorized model for testing.

See [Model Inference](../inference/index.md) for the inference-specific
interface and integration documentation.
