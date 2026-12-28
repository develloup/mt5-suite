# Inputs, presentation metadata and program properties

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Program inputs are an independent optional ABI. They let the GUI and CLI
discover names, types and defaults and apply values chosen by the user.
The host cannot discover arbitrary C++ variables by inspecting their names.

## Input API

Include `<mt5sim/program_inputs_api.h>`. The Input ABI version in the
supplied SDK is 2. A module exports
`mt5sim_get_program_inputs_api()` returning a stable
`Mt5SimProgramInputsApi`.

| Member | Contract |
| --- | --- |
| descriptors | Return a stable array of input descriptors and write its count. |
| set | Set a value identified by original name; nonzero means accepted, zero means rejected. |
| get | Return current value as a C string; return null for an unknown name. |
| reset_defaults | Restore declared program defaults. |

A descriptor contains:

| Field | Role |
| --- | --- |
| group, name | Organization and unique input identity. |
| type | INT, DOUBLE, BOOL or STRING. |
| default_value | Locale-independent textual default. |
| min_value, max_value, step | Optional optimization range metadata. |
| optimize | Whether selected by default where supported. |
| description | Useful explanation of the parameter. |

Range metadata is not a substitute for validating values in set or OnInit.
A user can load a preset or pass an explicit CLI override outside the
suggested sweep range.

The SDK includes locale-independent `parse_integer`, `parse_double` and
`parse_bool` in `<mt5sim/program_input_parse.hpp>`. The numeric parsers
require a complete valid string; the double parser rejects nonfinite
values. Boolean accepts true/false or 1/0.

## Small complete input export

The following can be placed in a separate translation unit of your own EA
and linked into its module. It exposes a diagnostic sample-count setting;
your program logic would read the setting where appropriate. This
example is deliberately independent of the no-input Diagnostic EA tutorial.

```cpp
#include <mt5sim/program_inputs_api.h>
#include <mt5sim/program_input_parse.hpp>
#include <string_view>

namespace {
long long sample_count = 3;
char value_text[] = "3";

const Mt5SimProgramInputDescriptor fields[] = {
    {"Diagnostics", "SampleCount", MT5SIM_PROGRAM_INPUT_INT,
     "3", "1", "5", "1", 0, "Number of observations to inspect"}
};

const Mt5SimProgramInputDescriptor* descriptors(size_t* count) {
    if (count)
        *count = 1;
    return fields;
}

int32_t set(const char* key, const char* text) {
    if (!key || !text || std::string_view(key) != "SampleCount")
        return 0;
    long long parsed{};
    if (!mt5sim::program::parse_integer(text, parsed) ||
        parsed < 1 || parsed > 5)
        return 0;
    value_text[0] = static_cast<char>('0' + parsed);
    sample_count = parsed;
    return 1;
}

const char* get(const char* key) {
    if (key && std::string_view(key) == "SampleCount")
        return value_text;
    return nullptr;
}

void reset_defaults() {
    value_text[0] = '3';
    sample_count = 3;
}
}

extern "C" MT5SIM_PROGRAM_EXPORT
const Mt5SimProgramInputsApi* mt5sim_get_program_inputs_api() {
    static const Mt5SimProgramInputsApi api{
        .api_version = MT5SIM_PROGRAM_INPUTS_API_VERSION,
        .descriptors = descriptors,
        .set = set,
        .get = get,
        .reset_defaults = reset_defaults
    };
    return &api;
}
```

The sample stores a textual value in module-owned state and returns a pointer
valid until mutation/unload. Program logic can expose an accessor within
the module, or put the input state and callbacks in the same source file
as its event handlers. Do not retain a borrowed get pointer across a
subsequent set/reset call.

If linked into diagnostic_ea, update target_sources with the chosen file;
do not add a second program entry point. Merely declaring SampleCount does
not alter the EA's behavior until its event code uses it.

## Presentation metadata

The optional independent presentation ABI version 1 provides integer enum
choices and labels through `mt5sim_get_program_input_presentation_api`.
It can give input names friendly captions and provide a drop-down list.
Choice values are stored as integers; labels are for display. The input
descriptor's original name is the key used in SET, CLI overrides and
profiles.

Return stable arrays of `Mt5SimProgramInputChoice` and
`Mt5SimProgramInputLabel` with matching input names. Include the
presentation API version constant and correct element counts. Do not use
translated labels as serialized values.

## Presets and optimization

The GUI reads descriptors into Inputs, loads and saves SET files and
generates range sweeps for the selected numeric, Boolean and enum inputs.
The CLI consumes current values and explicit overrides, not SET ranges.
See [Inputs and optimization](../simulator/optimization.md) for user-facing
syntax and limits.

A program must reset state between independent optimization runs; module
globals need explicit initialization and resource cleanup. The GUI
complete optimization does not imply a full tester-controller callback
environment.

## Static program properties

`<mt5sim/program_properties_api.h>` exposes a separate version-1 optional
export for source-style MQL5 property name/value declarations. This is
for declarative metadata such as version/description or indicator-specific
property definitions, not mutable EA parameters.

The host validates property names and program-category applicability using
its property catalog. Flag properties use an empty value. Plot configuration
can also be changed via supported indicator runtime calls. Keep these
contracts separate: static properties, input values, indicator descriptors
and event callbacks have different lifetimes and purposes.
