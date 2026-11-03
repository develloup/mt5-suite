# P4 – Weniger Plattenbedarf auf Standard-Runnern

Folgepatch auf P3 im Repository mt5-suite. Es werden keine größeren Runner gebucht und keine zusätzlichen Dienste eingerichtet. Workflow, Checkout-Variablen und Token bleiben unverändert.

## Anwenden

```bash
cd ~/Projects/Production/mt5-suite
git apply --check /pfad/mt5-suite-p4-disk-usage.patch
git apply /pfad/mt5-suite-p4-disk-usage.patch
python -I -m unittest discover -s tests -v
```

Danach committen, pushen und den vorhandenen Workflow neu starten.

## Änderungen

- Alle pip-Aufrufe erhalten ausdrücklich --no-cache-dir. Eine Umgebungsvariable allein wäre für pip --isolated nicht ausreichend.
- Der Build läuft weiterhin geordnet in einer frischen .venv-build. Nach dem letzten Komponentenbuild wird diese Umgebung entfernt, bevor die Runtime-Wheelhouse heruntergeladen wird.
- Es gibt keine zusätzliche .venv-resolver mehr. Die neue Runtime-venv übernimmt die Auflösung mit pip; vor der Offlineinstallation sind darin nur die pip-Bootstrapwerkzeuge vorhanden, keine Anwendungspakete oder Buildwerkzeuge.
- Entpackte sdists werden nach ihrem Wheel-Build entfernt. Eigene Wheels werden für die Build-Auflösung nach Möglichkeit per Hardlink statt als zusätzliche Dateikopie bereitgestellt.
- Jeder Unterprozess erhält ein eigenes temporäres Verzeichnis. Dieses wird unmittelbar nach Ende des Prozesses aufgeräumt, einschließlich Resten fehlgeschlagener pip-Downloads.
- Die Wheelhouse wird nach der Offlineinstallation entfernt. Nach den Berichten und CLI-Smokes wird auch die Runtime-venv entfernt.
- Eigene Wheels, Quellarchive und Diagnoseberichte bleiben für die bestehenden Actions-Artefakte erhalten. Systemverzeichnisse, fremde venvs, SDKs und globale Runner-Caches werden nicht pauschal gelöscht.

## CPU-Torch

suite.json (python.torch) enthält jetzt ausdrücklich:

```json
"torch": {"variant": "cpu"}
```

Nur wenn ein ausgewähltes Paket Torch verlangt, wird vor dem Build ein kompatibles CPU-Wheel aus https://download.pytorch.org/whl/cpu aufgelöst. Die aus den aktiven Paketanforderungen stammenden Versionsbeschränkungen bleiben erhalten. Ein direkter lokaler pip-Constraint fixiert dieses Wheel für Build und Wheelhouse-Auflösung. Andere Pakete werden weiterhin vom normalen Index bezogen. Es wird kein zusätzlicher Index mit konkurrierenden Torch-Angeboten gemischt.

Die tatsächlich gewählte CPU-Version wird im summary.json dokumentiert. Das CPU-Wheel wird nach Aufbau der Runtime-Wheelhouse entfernt. Die Offlineinstallation verwendet ausschließlich deren Pakete. Gibt es für Plattform/Python/Versionsanforderungen kein kompatibles CPU-Wheel, schlägt der Lauf fehl; es erfolgt kein stiller Rückfall auf ein großes GPU-Wheel und kein Python-Downgrade.

Ein ausdrücklich deklarierter direkter Torch-URL kann nicht stillschweigend umgebogen werden; in diesem Fall wird die CPU-Konfiguration mit einer konkreten Fehlermeldung abgewiesen. Für eine bewusst andere Prüfung lässt sich variant auf pypi setzen. Das kann wieder deutlich mehr Plattenplatz benötigen.

Diese CI-Konfiguration prüft CPU-Torch, keine GPU-Ausführung. Andere deklarierte Backends und ihre Abhängigkeiten bleiben erhalten; Pakete werden nicht mit --no-deps installiert, um den Platzfehler zu verstecken. GPU-Abhängigkeiten anderer Backends werden durch diese Torch-Auswahl nicht automatisch verändert.

## Speicherdiagnose

Die Konsole meldet freie GiB an den großen Übergängen. disk-usage.json enthält die Messwerte in Bytes und wird durch den bestehenden Artefakt-Upload (*.json) mitgenommen.

Für lokale Diagnose oder spätere Paketierung gibt es optionale Schalter:

```bash
python -I tools/validate_python_suite.py --profile base --keep-environments --keep-wheelhouse
```

Die Standard-CI verwendet diese Schalter nicht. Auch mit diesen Schaltern werden jedes Mal neue Umgebungen angelegt; bestehende Ausgabeverzeichnisse werden weiterhin abgewiesen. Die Buildplan-Tests können bei Bedarf aus einer mit --keep-environments erhaltenen Build-venv gestartet werden. Ohne den Schalter existiert diese nach dem Lauf absichtlich nicht mehr.

Bei Fehlern werden soweit möglich ebenfalls nur die vom Lauf erzeugten großen Verzeichnisse entfernt; Fehlerberichte und Logs bleiben. Ein Bereinigungsfehler überschreibt keinen ursprünglichen Buildfehler und wird im summary.json festgehalten.

## Prüfung

- Vierzehn Driver-/UTF-8-/Speicher-Vertragstests bestanden.
- Vollständiger Zwei-Paket-Lauf mit abhängigem PEP-517-Backend, lokaler CPU-Wheel-Bindung, echter pip-Auflösung/Installation, separater Offline-Runtime und CLI-Smokes bestanden. Für diesen kleinen Test wurde nur der externe Torch-Download durch ein minimales Test-Wheel ersetzt; keine echte Torch-Berechnung wurde damit geprüft.
- Nach dem Lauf sind Build-/Runtime-venv, CPU-/Runtime-Wheelhouse, entpackte Quellen und Prozess-Temporärverzeichnisse entfernt; beide eigenen Wheels und sdists sowie Berichte bleiben vorhanden.
- Patch-Anwendung gegen P1 plus P2/P3 geprüft und resultierende Dateien verglichen.

Lokal Linux/Python 3.12 geprüft. Windows, Python 3.14, die tatsächlichen CPU-Wheels und die gesamte ML-Suite müssen im GitHub-Lauf erneut geprüft werden. Der Patch reduziert gleichzeitig belegte Kopien; eine pauschale Garantie für beliebig große künftige Paketabhängigkeiten gibt es nicht.
