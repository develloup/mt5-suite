# Open source and licensing

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketForge distinguishes the toolchain from the inputs, domain-specific
content and outputs that may be used with it.

## Toolchain licensing

The project's licensing policy for independently authored, project-owned
toolchain code and documentation is GPL-3.0-or-later wherever possible.
Existing valid license grants and third-party notices are preserved. Portions
derived from other projects retain the terms applicable to those portions.

For an installed component, consult its actual license, notices and
redistributed source information. The Suite's policy does not replace the
license of every dependency, ported source file, data file or asset.

| Material | How to determine its terms |
| --- | --- |
| Project-owned toolchain code | Component license and notices |
| Third-party or ported code | Original license and applicable notices |
| Bundled runtime dependencies | Their redistributed license information |
| Public documentation and examples | License and any specific notices accompanying them |
| Provider data | The provider's applicable access and redistribution terms |

Access to a package, repository or historical dataset must not be interpreted
as unrestricted permission to redistribute every item it contains.

## Public and private boundaries

The tools are designed to work with model, pipeline, query and orchestration
specifications without requiring the author's proprietary specifications to
be distributed with them.

| Public toolchain documentation | Excluded project content |
| --- | --- |
| Supported language syntax and compiler interfaces | Existing concrete production model and pipeline definitions |
| Execution engines and their configuration contracts | Existing proprietary orchestration definitions |
| Research interfaces and independently authored examples | Existing research queries, investigations and strategy logic |
| Model artifact contracts and inference APIs | Derived private model artifacts, generated configurations and private research results |
| Neutral tutorials created for publication | Internal datasets, evaluation results and production experiments |

The private content is not part of the public release policy. This is a
distribution boundary, not a claim that every tool output automatically has
the same license as its inputs or the tool itself.

## Examples and user content

Use your own configurations and data for practical work, or examples
explicitly provided for the public handbook. The illustrative workflows in
this introduction are newly authored and do not specify a profit-seeking model
or disclose an existing research approach.

A public documentation example should contain only the material needed to
understand the tool, with any necessary data and license information. Do not
copy private queries, strategy settings, identifiers, model artifacts or
production outputs into issue reports or shared examples.

See [the Suite repository](https://github.com/develloup/mt5-suite) for
project-level license and third-party information, and
[release scope](../release-scope.md) for the version and publication policy of
this handbook.
