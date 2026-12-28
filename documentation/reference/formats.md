# File formats and language references

This chapter identifies the released file interfaces and the consumer that interprets them. A common filename extension does not imply a common schema.

| Area | Reference |
| --- | --- |
| Native data archives, prepared storage and time conventions | [Market data and time formats](formats-data.md) |
| Dataset, model, research and runtime output contracts | [Artifacts and results](formats-artifacts.md) |
| Query and workflow languages | [Language contracts](#language-contracts) |

## Language contracts

| Language / representation | Consumer | Authoritative user chapter |
| --- | --- | --- |
| MRQL / JSON-v2 | Research query engine | [MRQL](../research/mrql.md) |
| Classic research definition | Classic query runner | [Classic](../research/classic.md) |
| PISL (.pisl) | Pipeline compiler; generated YAML consumed by runner | [PISL](../pipelines/pisl.md) |
| ORSL (.orsl) | Orchestration compiler; generated YAML consumed by loader | [ORSL](../orchestration/orsl.md) |
| Native C++ module | Simulator or native host with compatible SDK/ABI | [Developing native programs](../development/native.md) |

Do not send MRQL to the PISL compiler, a PISL source directly to an ordinary YAML loader, or an ORSL execution profile to the model trainer. Each parser accepts its own language and schema.

## Compatibility checklist

1. Identify producer and intended consumer, not merely extension.
2. Check schema/version identifiers within the file where provided.
3. Check required fields, path resolution rules, time conventions and feature ordering.
4. Use the relevant validator or loader checks.
5. Keep associated files together and record release, source data and configuration identity.
