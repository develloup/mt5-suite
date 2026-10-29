# MT5 Suite – Stufe 1: saubere Python-Paketinstallation

Dieses Starter-Repository prüft Common Python, Pipeline Python und Research Python unter Linux und Windows. Es baut Release-Pakete und installiert sie mit ihren deklarierten Abhängigkeiten in eine **neue `.venv` pro Lauf**. Es verändert oder löscht keine vorhandene Entwicklerumgebung.

## Auf GitHub starten

1. Neues Repository `mt5-suite` anlegen und den Inhalt dieses Verzeichnisses einschließlich `.github/` übernehmen.
2. Die Quellrepositories werden standardmäßig beim gleichen GitHub-Owner gesucht: `mt5-trading-common-py`, `mt5-trading-pipeline-py`, `mt5-trading-research-py`.
3. Falls Owner/Namen abweichen, unter Settings → Secrets and variables → Actions → Variables die vollständigen `owner/repo`-Werte setzen: `MT5_COMMON_REPOSITORY`, `MT5_PIPELINE_REPOSITORY`, `MT5_RESEARCH_REPOSITORY`.
4. Bei privaten Quellrepositories ein Secret `SUITE_READ_TOKEN` mit ausschließlich lesendem Zugriff auf deren Inhalte hinterlegen. Das normale GITHUB_TOKEN ist auf das Workflow-Repository begrenzt. Bei öffentlichen Quellrepositories reicht normalerweise das vorhandene Token. Credentials werden nicht in den Checkouts gespeichert.
5. Actions → **Python package installation (clean venv)** → Run workflow. Die drei Ref-Felder wählen die zu prüfenden Quellstände. Für reproduzierbare Vergleiche vollständige Commit-SHAs eintragen. `main` ist nur der Startwert für laufende Entwicklungsprüfungen.

Der Workflow startet auch bei Änderungen seiner eigenen Dateien. Er startet in dieser ersten Stufe noch nicht automatisch bei Änderungen in einem anderen Repository. Für spätere Release-Läufe werden alle Suite-Komponenten über ein eingefrorenes Manifest gemeinsam versioniert; hier werden die tatsächlich ausgecheckten SHAs bereits protokolliert.

Der Validator führt Python-Buildsysteme und CLI-Imports der ausgewählten Quellen aus. Nur vertrauenswürdige Quellstände verwenden. Der Workflow verwendet `pull_request`, nicht `pull_request_target`; Forks erhalten keine privaten Checkout-Secrets.

## Matrix

| Betriebssystem | Python | Profil |
|---|---|---|
| Ubuntu 24.04 x64 | 3.14 | base |
| Ubuntu 24.04 x64 | 3.14 | full |
| Windows Server 2022 x64 | 3.14 | base |
| Windows Server 2022 x64 | 3.14 | full |

`base` installiert ausschließlich die Pflichtabhängigkeiten der ausgewählten Pakete.
`full` aktiviert die in `suite-python.json` angegebenen Extras. Im vorhandenen Common-Stand sind das IO, Dukascopy, Playwright-Anbindung, ML, Konvertierung und Viewer; unter Windows zusätzlich `mt5`. Die Auswahl ist explizit und kann für neue Extras erweitert werden. `full` bedeutet diese Auswahl, nicht automatisch jedes mögliche Extra aller Repositories. Die Python-Paketinstallation von Playwright installiert noch keinen Browser und führt keine Downloads beim Datenprovider aus.

Die aktuell vorhandenen Pflichtabhängigkeiten bleiben unverändert. Wenn beispielsweise Torch oder CatBoost als Pflichtabhängigkeit deklariert sind, werden sie auch im base-Profil installiert. Die Matrix soll diese Vertragsprobleme sichtbar machen, nicht durch vorinstallierte Werkzeuge ausgleichen.

## Ablauf

1. Eine neue kumulative `.venv-build` anlegen und Buildwerkzeuge installieren.
2. Die internen Abhängigkeiten aus pyproject.toml einschließlich gewählter Extras, Plattform-Marker und build-system.requires topologisch sortieren (`build-plan.json`).
3. Voraussetzungen einer Komponente installieren, deren sdist und daraus ihr Wheel bauen, das Wheel sofort in die Build-venv installieren und pip check ausführen. Erst danach den nächsten abhängigen Build starten.
4. Interne Pakete bleiben auf die bereits gebauten lokalen Versionen fixiert. Fehlende eigene Quellen, Zyklen und inkompatible Versionsanforderungen führen zu einem Fehler.
5. In einer separaten Resolver-venv die Runtime-Wheelhouse aufbauen. Danach eine weitere neue `.venv` für die Offlineinstallation ohne Buildwerkzeuge erstellen.
6. pip check, Installationsreport, pip inspect, pip freeze sowie Import-/CLI-Smokes außerhalb der Quellen ausführen.

Es werden keine Editable-Installationen verwendet: Die Prüfung soll die tatsächlich gebauten Release-Pakete und ihre Vollständigkeit testen. Die Build-venv wird nur innerhalb eines Laufs kumulativ verwendet; beim nächsten Lauf entstehen neue Umgebungen. Bereits existierende Ausgabeverzeichnisse werden abgewiesen.

Die Einzelheiten, der separate Pipeline-Metadatenfehler und ein Zwei-Paket-Test mit echtem Backend-Import sind in [docs/python-build-order.md](docs/python-build-order.md) beschrieben.

## Ergebnisse

Jeder Matrixjob lädt eigene Wheels/Quellarchive und Diagnoseberichte als Actions-Artefakt hoch – auch bei einem fehlgeschlagenen Validierungslauf. Die großen Drittanbieter-Wheelhouses und die venvs werden nicht hochgeladen.

| Datei | Inhalt |
|---|---|
| summary.json | Erfolg/Fehler, Plattform, Python-Version, Profil, Quell-SHAs |
| commands.log | Vollständige Build-/Installationsausgabe |
| installation.json | Aufgelöste Paketinstallation von pip |
| environment.json | Installierte Pakete und deren Metadaten |
| installed.txt | Tatsächlich installierte Versionen |
| cli-smoke.json | CLI-Import- und --help-Ergebnisse, einschließlich Fehler |
| dist/ | Eigene `.whl` und `.tar.gz` |

Die Berichte entstehen je nach erreichter Stufe. Ein Abbruch bei der Paketauflösung kann noch keinen Runtime-/CLI-Report erzeugen. `installed.txt` ist ein Audit des Laufs, noch kein portabler Release-Lockfile; lokale Wheel-URLs können enthalten sein.

## Bekannter Befund der hier vorliegenden Quellen

Im Pipeline-Archiv `mt5-trading-pipeline-py(20261028-101216).zip` steht noch `mt5-trading-models>=0.1.0` als Pflichtabhängigkeit. Der Quellcode importiert dieses Paket nicht; das aktuelle `mt5-models` enthält deklarative Konfigurationen und kein installierbares Python-Projekt. Der Validator meldet das als fehlende interne Distribution.

Der separat beiliegende `mt5-trading-pipeline-py-dependency-cleanup.patch` entfernt diese veraltete Abhängigkeit aus genau diesem Quellstand. Im Pipeline-Repository erst `git apply --check /pfad/zum/patch` verwenden und die Änderung anschließend in den geprüften GitHub-Ref übernehmen. Ist die Abhängigkeit inzwischen schon entfernt, ist der Patch nicht erneut anzuwenden. Konfigurationsdateien werden weiterhin über ihre expliziten Repository-/Projektpfade geladen.

## Lokal verwenden

Im Root dieses Starter-Repositories eine geeignete Python-3.14-Installation verwenden. Die Quellrepositories können unter `sources/` ausgecheckt oder ihre Pfade in einer eigenen Manifestkopie eingetragen werden. Pfade sind relativ zum Manifest, nicht zum aktuellen Arbeitsverzeichnis.

```bash
python tools/validate_python_suite.py --profile base
python tools/validate_python_suite.py --profile full
```

Jeder Aufruf legt ein anderes Verzeichnis unter `validation/` an, darin jeweils eine neue `.venv`. Es muss nichts aktiviert werden; der Driver verwendet die jeweiligen Interpreter explizit. Unter Windows kann alternativ `py -3.14` zum Start des Drivers verwendet werden.

```bash
python -I -m unittest discover -s tests -v
```

## Grenzen dieser ersten Stufe

Eine erfolgreiche Installation und `pip check` beweisen nicht, dass jede tatsächlich verwendete Drittanbieterbibliothek direkt deklariert ist: transitive Abhängigkeiten können fehlende direkte Deklarationen noch verdecken. Die CLI-Smokes finden viele solcher Probleme, decken aber noch nicht jeden dynamisch geladenen Factory-/Backend-Pfad ab. Unbekannte Extras führen zum Fehler; sie werden nicht stillschweigend ignoriert.

Noch nicht enthalten sind die vollständigen fachlichen pytest-Suites, echte Markt-/Trainingsläufe, Browserinstallation, C++-Builds, Installer oder automatische Veröffentlichung. Bestehende Tests mit pytest-pythonpath=src wären kein ausreichender Nachweis für installierte Wheels; deren Integration muss mit unverdeckter Paketinstallation gesondert erfolgen. Die bestehende Linux-Entwicklerumgebung wird nicht als Beweis für die saubere Paketinstallation verwendet.

Vor dem ersten echten Matrixlauf ist keine vollständige Windows-/Python-3.14-Kompatibilität der Suite behauptet. Der Lauf soll gerade die fehlenden Deklarationen und nicht verfügbaren Wheels ermitteln. Ein fehlendes Drittanbieter-Wheel bleibt ein konkreter Befund; es gibt keinen stillen Quellbuild und keinen stillen Python-Downgrade.

## Lokal geprüft

- Standardbibliotheks-Tests des Drivers einschließlich Schutz vor Wiederverwendung, Fehlerreport und fehlenden internen Paketen.
- Kleines unabhängiges Testpaket: sdist → Wheel → Wheelhouse → neue Runtime-venv → Offlineinstallation → pip check → CLI-Smoke.

Der lokale Prüfhost verwendet Python 3.12/Linux; das Testpaket erlaubt diese Version. Die eigentliche Suite verlangt weiterhin Python 3.14. Windows und die vollständigen Suite-Abhängigkeiten werden erst in deinen GitHub-Jobs geprüft.

## Referenzen

- https://docs.github.com/en/actions/tutorials/build-and-test-code/python
- https://github.com/actions/setup-python
- https://github.com/actions/upload-artifact
- https://pip.pypa.io/en/stable/cli/pip_check/
- https://pip.pypa.io/en/stable/cli/pip_inspect/
