# Reporting reproducible issues

Report a reproducible Suite defect via the [public issue tracker](https://github.com/develloup/mt5-suite/issues). Keep personal support data and project-private materials out of public issues.

## First isolate the issue

Use the [diagnostic index](index.md). Identify the earliest failing layer and reproduce it with the smallest practical example. Check the version and resolved paths rather than assuming every command in your shell belongs to the same installation.

If only your own strategy fails, reduce it to a minimal program using the same SDK call or feature. If an issue requires confidential information, do not publish that information; explain which public synthetic reproducer or contract is needed instead.

## Evidence per problem type

| Area | Useful evidence |
| --- | --- |
| Installation | OS/architecture, selected release and profile, version/doctor output and first setup error |
| Data Manager / download | Provider ID, native symbol, completed UTC date range, coverage state, job exit/log |
| Store | Source/revision, requested timeframe, status/verify output and relevant conversion diagnostic |
| Simulator | Sanitized command/profile, relevant inputs/report fields, program type/ABI, account and calendar context |
| Native EA or indicator | Minimal user-owned source and build invocation, callback/error detail, SDK release |
| Research | Minimal independently authored query, data context, query hash, diagnostic/event/sample counts |
| ML | Input shape/counts, task/backend, known expected alignment, artifact schema error |
| Native inference | Library family and ABI, model schema/feature count, status/error and small synthetic vector |
| Pipeline | Minimal PISL/YAML, stage ID, plan, cache policy and first stage error |
| Orchestration | Minimal resolved context, run/member ID, child command/log, resume status |

Do not attach entire directories just because they contain useful logs. Copy only relevant excerpts and independently shareable reproducer files.

## Template

```text
Title: [tool] observable symptom

Suite release: v1.1.0 (replace if testing another release)
Component version / build identity:
Operating system and architecture:
Python profile / interpreter (if relevant):
Native SDK or inference backend (if relevant):

Expected:
Actual:

Steps to reproduce using a small shareable input:
1.
2.
3.

Command or GUI settings (sanitized):
Source, symbol, period, timeframe, revision and calendar (if relevant):
Exit status / first error:
Relevant output/log excerpt:
Does it reproduce in a fresh output directory?
Does a simpler public example succeed?
```

Include enough context to interpret the error. Keep time and date formats, numeric sizes, dependency versions and relative relationships between paths meaningful when redacting. Do not include authentication headers, API keys, private repository URLs, personal paths, private research or trading definitions, trained weights, proprietary program binaries or customer data. A hash can aid comparison but does not automatically make associated confidential content shareable.

## After a workaround

Preserve the original reproducer and record the single change that made it work. State whether the workaround avoids the failing path or genuinely corrects the suspected input error. A successful retry is not proof that the original failure was resolved for all configurations.

Keep reproducible experiments and your own software tests in your own project; the suite documentation and issue tracker describe the released tools, not private research content.
