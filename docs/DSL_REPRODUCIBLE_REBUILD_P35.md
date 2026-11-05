# P35 – Rebuild a published DSL release

P35 checks whether the 32 released YAML configurations and the complete DSL
release ZIP can be **reproduced byte for byte** from a pinned Suite lock and
its checked-out PISL/ORSL source repositories. It neither publishes a release
nor downloads packages or performs trading/simulation.

## Inputs

Obtain from the **same trusted published release**:

- `suite.lock.json` (authoritative locked Suite manifest, including five compiler
  commits and both DSL source commits).
- `marketforge-<version>-dsl-configurations.zip`.
- `marketforge-<version>-dsl-python-runtime.json`.
- `marketforge-<version>-dsl-build-attestation.json`.

The Suite lock is maintained by the release process and **must be obtained from
an authoritative trusted source**; the three published DSL assets alone do not
establish the lock's authenticity. Validate/checkout the exact commits specified
in this lock, using the usual Suite checkout mechanism. Install the exact DSL
runtime using P32/P33's offline installer, with its validated, minimized
wheelhouse. Execute the verifier with that venv's Python interpreter.

```bash
./dsl-venv/bin/python -I tools/rebuild_dsl_release.py \
  --lock /secure/release/suite.lock.json \
  --checkout-root . \
  --published-archive /secure/release/marketforge-v1.0.0-dsl-configurations.zip \
  --published-runtime /secure/release/marketforge-v1.0.0-dsl-python-runtime.json \
  --published-attestation /secure/release/marketforge-v1.0.0-dsl-build-attestation.json \
  --output-dir /tmp/mt5-dsl-rebuild
```

The output directory must not exist. The command first checks the published ZIP,
its embedded manifests, the attestation and the lock; then compares the actual
installed non-bootstrap distributions with the published runtime. It invokes
the **existing locked P30 build** (including `git rev-parse HEAD` checks and
P27/P28 validations), verifies the rebuilt attestation and compares the rebuilt
ZIP, runtime report and attestation byte for byte. A mismatch causes a nonzero
exit status. On mismatch, rebuilt files are intentionally retained for diffing.

This checks **rebuild reproducibility**, not independent authenticity: SHA-256
attestations are unsigned. It also does not recreate the Python interpreter or
wheelhouse from release assets; these must be provisioned and independently
verified before running the check.
