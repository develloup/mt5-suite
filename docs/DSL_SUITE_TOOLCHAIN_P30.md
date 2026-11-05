# P30 – DSL-Release-Gate in der MarketForge Suite

## Release-Vertrag

`suite.json` führt unter `dsl_sources` zwei zusätzliche **Quell-Repositories**:
`models` (`develloup/mt5-models`) und `orchestrations`
(`develloup/mt5-orchestrations`). Sie sind keine installierbaren Python-
Komponenten. Der vorhandene Suite-Lock friert ihren `ref` über denselben
GitHub-Resolver auf einen **vollen Commit-SHA** ein und prüft kollidierende
Checkout-Pfade. Ein Stable-Release übernimmt exakt diese beiden SHAs vom RC.
Die beiden DSL-Repositories erhalten keine automatisch erzeugten Runtime-Tags.

## Build-Suite

Der neue Job `dsl` wartet auf die erfolgreichen Python-Matrix-Builds. Er lädt
fünf bereits validierte Suite-Wheels aus der Linux-/Tool-Python-/Base-Zelle,
checkt beide DSL-Quell-Repositories anhand der **gelockten** Commit-SHAs aus
und installiert die Compiler-Wheels. Der Code im Werkzeug
`tools/run_dsl_release.py` vergleicht den aktuellen Git-HEAD beider
Quell-Checkouts erneut mit dem Lock, bevor das P29-Gate ausgeführt wird.

Das Gate führt beide P28-Checks und P27-Loader-/Cross-Repository-Prüfungen aus,
kompiliert die **32** YAML-Ausgabedateien und validiert deren Manifeste.
`tools/package_dsl_release.py` erzeugt daraus das reproduzierbare Archiv:

`marketforge-<version>-dsl-configurations.zip`

Darin sind 32 YAML-Dateien, zwei Repository-Manifeste und das
`dsl-release-manifest.json` enthalten. ZIP-Einträge sind sortiert und
haben feste Zeitstempel. Fremde Dateien, Symlinks, unsichere Pfade,
Dubletten und fehlerhafte Hashes werden abgewiesen.

Der Artefakt-Satz `marketforge-dsl` enthält darüber hinaus:
- `summary.json` (Erfolg, Lock-Digest, ZIP-SHA256)
- `marketforge-versions.json` (Suite-Version und Lock-Digest)

## Assembly und Stable-Promotion

`marketforge.py collect` behandelt `marketforge-dsl` als **Pflichtzelle**.
Fehlende/abweichende Archive verhindern die Suite-Assembly.
`release_suite.py stage` übernimmt das ZIP als **eigenständiges Release-Asset**
und prüft dessen Hash erneut. Die bestehende Linux-DEB- und Windows-Installer-
Logik konsumiert weiterhin die bisherigen Runtime-Artefakte; das DSL-ZIP
ist ein zusätzliches Konfigurations-Release, nicht Bestandteil des Installers.

## Lokal

Nach dem Checkout der durch `suite.json` festgelegten Quell-Repositories
in die dort konfigurierten Pfade und Installation der Compiler-Pakete:

```bash
python -I tools/run_dsl_release.py \
  --lock .marketforge/lock.json \
  --checkout-root . \
  --output-dir dsl-release
```

`dsl-release` darf noch nicht existieren. Der Suite-Lock muss vorher durch
`prepare-suite`/`marketforge plan` erstellt worden sein. Es werden keine
produktiven YAML-Referenzen überschrieben und keine Handelsläufe gestartet.

Die testsichernde Werkzeugprüfung erfolgt ohne Checkout/Netzzugang:

```bash
python -I -m unittest discover -s tests -v
```

## Grenzen

- Der Job benutzt den bisherigen `SUITE_READ_TOKEN`-Vertrag (GitHub App oder
  Fine-Grained Token, sofern benötigt), keinen neuen Repository-Zugang.
- YAML-Dateien werden nicht in das Windows-Setup oder Linux-DEB aufgenommen.
- Der automatische Workflow wurde lokal anhand seiner Verträge geprüft;
  ein vollständiger GitHub-Actions-Run kann nur auf dem Runner erfolgen.
