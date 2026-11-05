# P29: DSL release validation and staging (mt5-suite)

This patch adds an **opt-in release gate**. Existing suite workflows and
`suite.json` are intentionally not modified without a current checkout of
`mt5-suite`. The stage can be wired into the Python suite validation after
installing `mt5-trading-common`, `mt5-trading-pipeline` and
`mt5-trading-orchestrator` with the existing release mechanism.

Required inputs:
- P28 `mt5-models` checkout, including P27 validators.
- P28 `mt5-orchestrations` checkout, including P27 validators.
- Installed P21+ compilers, including the P24 pipeline fixes.
- The suite's existing cross-repository authentication and pinned SHA checkout
  should be used. Do **not** independently clone unpinned default branches.

Example with already checked-out sibling repositories:

```sh
python tools/validate_dsl_release.py \
  --models-root ../mt5-models \
  --orchestrations-root ../mt5-orchestrations \
  --output-dir /tmp/mt5-suite-dsl-release
```

This fails closed on any P28 YAML parity or P27 loader/reference failure,
then creates separate PISL/ORSL build outputs and checks **all 32 entries**
against their source and generated SHA-256 hashes and their committed YAML
reference hashes. The output directory must not exist and must be outside
source repositories. It contains:

```
mt5-models/...                         # 8 YAML and DSL export manifest
mt5-orchestrations/...                 # 24 YAML and DSL export manifest
dsl-release-manifest.json              # manifest hashes and counts
```

The script runs no training/simulations and does not update committed YAML.
The output directory can be packaged by the existing release toolchain after
validation. This patch does not claim to wire a new job into GitHub Actions or
release packaging; that requires the current suite workflow and manifest files.

Unit tests: `python -m pytest -q tests/test_validate_dsl_release_p29.py`.
