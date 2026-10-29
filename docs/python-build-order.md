# P2 – Abhängigkeiten beim Bauen und Installieren

Die Suite ermittelt aus den pyproject.toml-Dateien eine topologische Reihenfolge. Berücksichtigt werden Pflichtabhängigkeiten, die gewählten Extras und build-system.requires, einschließlich ihrer Plattform-/Python-Marker. Interne Abhängigkeiten sind die ausgewählten Suite-Distributionen bzw. mt5-*; eine fehlende interne Quelle wird vor dem ersten Komponentenbuild konkret gemeldet. Zyklen und interne Direkt-URLs, die die Suite-Auswahl umgehen würden, führen zum Fehler.

Pro Validierungslauf wird eine neue, kumulativ verwendete `.venv-build` angelegt:

1. Buildwerkzeuge installieren und Buildplan erzeugen (`build-plan.json`).
2. Deklarierte Voraussetzungen der nächsten Komponente installieren. Bereits gebaute interne Pakete sind lokal verfügbar und per Versions-Constraint fixiert.
3. Zusätzliche PEP-517-Hook-Anforderungen ermitteln und installieren. Dynamische interne Build-Anforderungen müssen auf bereits gebaute Pakete zeigen; andernfalls müssen sie in build-system.requires aufgenommen werden.
4. sdist bauen, auspacken und daraus das Wheel bauen.
5. Das fertige Wheel in die Build-venv installieren und `pip check` ausführen.
6. Erst danach die nächste abhängige Komponente bauen.

Der Build verwendet `--no-isolation` bzw. `--no-build-isolation`, damit die bewusst vorbereitete Build-venv mitsamt installierten Vorgängern tatsächlich verwendet wird. Fehlende Backend-Abhängigkeiten werden nicht durch eine zusätzliche, leere PEP-517-Umgebung verdeckt. Statische Backend-Anforderungen und Hook-Anforderungen werden ausdrücklich installiert.

Es wird **kein `pip install -e`** verwendet. Editable-Installationen sind für Entwicklung geeignet, binden aber den Quellbaum ein. Diese Prüfung soll nachweisen, dass die distributierbaren Wheels vollständig sind und unabhängig vom Checkout funktionieren. Der Build-Vorgänger wird deshalb aus seinem gebauten Wheel installiert. Selbst dafür sind weder ein Paketindex noch ein veröffentlichter eigener Release erforderlich.

Die Runtime-Prüfung bleibt unabhängig davon: eine weitere frische `.venv`, Offlineinstallation aus der Wheelhouse, pip check, Diagnoseberichte und CLI-Smokes außerhalb der Quellen. Buildwerkzeuge werden nicht in diese Runtime übertragen. Es wird keine bestehende venv aktiviert, gelöscht oder wiederverwendet.

## Der gemeldete mt5-trading-models-Fehler

Die ursprüngliche Ausgabe zeigt drei erfolgreich gebaute Wheels und danach eine fehlende Distribution. Vorheriges Installieren von Common kann kein Wheel für ein nicht existentes anderes Paket erzeugen.

Im vorliegenden Pipeline-Quellstand ist `mt5-trading-models>=0.1.0` eine überholte Pflichtabhängigkeit. Der Pipeline-Code importiert dieses Paket nicht; das heutige mt5-models ist ein deklaratives Konfigurationsrepository ohne Python-Paketdefinition. Der beigefügte Pipeline-Patch entfernt diesen veralteten Eintrag. Er muss im Pipeline-Repository angewendet und in den GitHub-Ref übernommen werden, den die Suite auscheckt. Nur lokale Änderungen beeinflussen den GitHub-Lauf nicht.

Falls ein anderer Quellstand tatsächlich ein Python-Paket dieses Namens benötigt, muss stattdessen dessen reales Quellrepository in die Suite aufgenommen werden. Der Validator erzeugt keine Dummy-Distribution und deaktiviert keine Abhängigkeitsprüfung.

## Tests

Bestehende Tests bleiben ohne zusätzliche Testabhängigkeiten ausführbar:

```bash
python -I -m unittest discover -s tests -v
```

Die Buildplan-Vertragstests verwenden packaging, das die Build-venv ohnehin installiert. Nach einem Lauf beispielsweise unter Linux:

```bash
validation/run/.venv-build/bin/python -I -m unittest discover -s tests -p build_plan_contract.py -v
```

Unter Windows entsprechend `validation\run\.venv-build\Scripts\python.exe`. Bei automatisch benanntem Ausgabeverzeichnis `validation/run` durch den tatsächlichen Laufpfad ersetzen.

Eigenständige End-to-End-Regression:

```bash
python -I tools/validate_python_suite.py --manifest tests/fixtures/build-order/suite.json
```

Das Manifest nennt absichtlich den Consumer vor dem Producer. Der Consumer importiert den Producer bereits beim Laden seines PEP-517-Backends, sowohl für sdist als auch für Wheel. Der Test beweist somit, dass nicht nur sortiert, sondern der Vorgänger vor dem abhängigen Build auch installiert wurde. Anschließend werden beide Wheels in der getrennten Runtime offline installiert und die CLI-Starter geprüft.

Lokal bestanden: fünf Buildplan-Vertragstests, die zehn bisherigen Tests sowie dieser vollständige Zwei-Paket-Test unter Linux/Python 3.12. Die eigentlichen Suitepakete bleiben Python 3.14; Windows und die vollständigen ML-Abhängigkeiten sind weiterhin in den GitHub-Jobs zu prüfen.

Dynamische project.dependencies/optional-dependencies sowie rekursive Selbstabhängigkeiten über eigene Extras benötigen eine gesonderte Planungsstrategie und werden hier ausdrücklich abgewiesen. Die aktuellen statischen Suite-Deklarationen benötigen diese Sonderfälle nicht.
