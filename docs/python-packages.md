# Python-Pakete der MarketForge Suite

Die Suite liefert fünf eigene Python-Distributionen in beiden Profilen (`base`, `full`) aus:

| Manifest-Komponente | Quellrepository | Python-Distribution | Aufgabe |
|---|---|---|---|
| `common_py` | `mt5-trading-common-py` | `mt5-trading-common` | Gemeinsame Daten- und ML-Funktionen |
| `models_py` | `mt5-trading-models-py` | `mt5-trading-models` | Modelldefinitionen laden, JSON-Schema und Semantik prüfen; `mt5-model-check` |
| `pipeline_py` | `mt5-trading-pipeline-py` | `mt5-trading-pipeline` | Pipeline-Ausführung |
| `research_py` | `mt5-trading-research-py` | `mt5-trading-research` | Research-Werkzeuge |
| `orchestrator_py` | `mt5-trading-orchestrator-py` | `mt5-trading-orchestrator` | Experiment-, Modell- und Simulatorläufe koordinieren; `mt5-orchestrate` |

## Models ist eine Laufzeitbibliothek

`mt5-trading-models-py` ist nicht das Repository persönlicher trainierter Modelle. Es enthält Python-Code, typisierte Modelldefinitionen, Loader und Validierungsschemas. Der Orchestrator deklariert `mt5-trading-models` und `mt5-trading-pipeline` als verpflichtende Abhängigkeiten; das Models-Paket gehört deshalb in die Suite.

Das Models-Wheel enthält den Python-Code und die Schemas, insbesondere das kanonische `model-2.0.schema.json`. Die Verzeichnisse `models/examples` und `models/migrated` außerhalb von `src` werden nicht in die installierte Laufzeit kopiert. Sie können als Quellbeispiele im Source-Archiv enthalten sein. Trainierte Modellartefakte, Markt-/Trainingsdaten sowie separate `mt5-models`- und `mt5-orchestrations`-Repositories bleiben externe Benutzerdaten.

## Durchgehender Build- und Auslieferungsvertrag

- `suite.json` enthält jetzt neun eigene Quellrepositories: fünf Python, vier C++.
- Der gemeinsame SHA-Lock umfasst alle neun Quellen. Die neuen Checkouts verwenden denselben `SUITE_READ_TOKEN` und die gelockten Commit-SHAs.
- Der Python-Buildplan berechnet die Reihenfolge anhand der tatsächlichen Abhängigkeiten. Models und Pipeline werden vor dem Orchestrator gebaut und installiert.
- Die vorhandene Checkout-Vorbereitung setzt auch für beide neuen Pakete die gemeinsame Suite-Version, den Python-Korridor und exakt passende interne Abhängigkeiten. Für `v1.0.0-rc2` gilt beispielsweise `mt5-trading-models==1.0.0rc2`.
- Der unterstützte Korridor bleibt Python 3.12, 3.13 und 3.14. Die ursprünglich mit `>=3.14` angelieferten Projektmetadaten werden ausschließlich im vorbereiteten Suite-Checkout auf `>=3.12,<3.15` gesetzt. Die Quellrepositories werden nicht umgeschrieben.
- CLI-Smokes und Versionsnachweise, Installer/DEB, die frische Benutzer-venv, Release-Wheels, Requirements-Dateien und RC-Promotion umfassen alle fünf Distributionen. Fehlende oder doppelte Wheels bleiben ein Fehler.
- Zusätzliche Runner oder Matrixzellen sind nicht erforderlich.

## Nächster Kandidat

Der bereits grüne Kandidat `v1.0.0-rc1` beschreibt den alten Umfang. Die Erweiterung wird deshalb als `v1.0.0-rc2` gebaut. Die aufgezeichnete RC1-Baseline wird weder gelöscht noch verändert. RC2 muss vor einer stabilen Release einmal vollständig grün durch **Build Suite** laufen. Ein alleiniger Build-Python-Lauf zeichnet keine vollständige neue Suite-Baseline auf.

Vor dem Lauf das vorhandene Fine-grained-Token `SUITE_READ_TOKEN` um lesenden Contents-Zugriff auf **beide neuen privaten Repositories** ergänzen, sofern sie noch nicht ausgewählt sind. Zusätzliche Schreibrechte sind hierfür nicht notwendig.
