# P33: Offline DSL dependency closure

The Linux tool-Python base matrix cell retains the complete validated
wheelhouse during `validate_python_suite.py`. **Only after validation succeeds**,
`tools/minimize_dsl_wheelhouse.py` resolves a dry-run installation of all five
Suite wheels. Pip is invoked with `--isolated --no-index --only-binary=:all:
--ignore-installed --dry-run --report`, plus constraints derived from the
validated `environment.json`. This obtains a *transitive dependency closure*
without a hand-maintained dependency list or any online resolution.

Every candidate in pip's report must be a local wheel from the validated
artifact, with the same version recorded in `environment.json`. The tool
rejects unexpected versions, URL schemes, duplicate distributions, missing
Suite wheels, and unresolved dependencies **before deleting any wheels**.
Only external wheels not selected by this plan are removed. The five Suite
wheels and environment report remain unchanged.

`validation/run/dsl-wheelhouse-selection.json` records SHA-256 of the base
report, each Suite wheel, each retained external wheel, and original/removed
counts. It is uploaded with other `validation/run/*.json` files.

The DSL job requires this selection manifest (`--require-selection`) and
verifies it **before creating** its runtime. The resulting runtime provenance
also records the SHA-256 of the selection manifest. P32's local/standalone
installer remains backward compatible when `--require-selection` is omitted.

## Local diagnostic commands

After the validated Linux/base Python job has populated `validation/run/`:

```bash
python -I tools/minimize_dsl_wheelhouse.py --artifact validation
python -I tools/install_dsl_runtime.py \
    --artifact validation --venv /tmp/p33-dsl-venv \
    --provenance /tmp/p33-runtime.json --require-selection
```

Do not run the minimizer twice: a second run is intentionally rejected.
Never minimize the wheelhouse *before* the full Python validation completes.

## Scope and limits

- This optimization applies only to the Linux tool-Python `base` profile
  supplying the DSL job; all other matrix cells are unchanged.
- No PyTorch or other heavyweight dependency is unconditionally excluded:
  any package required transitively by the five Suite wheels remains included.
- Full-wheelhouse construction and validation still need their original disk
  budget. This reduces post-validation artifact upload, download, and storage.
- An actual GitHub Actions build using the production wheelhouse must still be
  verified separately from local tests and synthetic-wheel smoke checks.
