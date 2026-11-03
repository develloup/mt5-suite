# MarketForge Suite

MarketForge fasst Common, Models, Pipeline, Research, Orchestrator, Simulator, Inference und C++ EAs unter einer gemeinsamen Auslieferungsversion zusammen. Der Repositoryname `mt5-suite` und die vorhandenen Programmnamen bleiben bestehen.

## Manifest und Workflows

`suite.json` ist die einzige gepflegte Konfiguration: Suite-Version als String, neun Quellrepositories mit Ref oder vollständiger Commit-SHA, native Abhängigkeiten, Python-Korridor, Profile und Runner. Die bisherigen `suite-python.json` und `suite-cpp.json` entfallen. `.marketforge/python.json` und `.marketforge/cpp.json` sind ausschließlich generierte Arbeitsdateien.

| Actions-Name | Datei | Einsatz |
|---|---|---|
| Build Suite | `.github/workflows/build-suite.yml` | Ein gemeinsamer RC-Build für Python und C++; SHA-Lock, Installer/DEB, Vollständigkeitsprüfung und gemeinsames Artefakt |
| Build Python | `.github/workflows/build-python.yml` | Separater Python-Testlauf; außerdem wiederverwendbarer Teil von Build Suite |
| Build C++ | `.github/workflows/build-cpp.yml` | Separater nativer Testlauf; außerdem wiederverwendbarer Teil von Build Suite |
| Release Suite | `.github/workflows/release-suite.yml` | Erfolgreichen Manifest-RC zur stabilen Version bauen, taggen und veröffentlichen |

Der interne Workflow **Read Suite Configuration** liest zuerst das ausgewählte Manifest. Nur dieser kleine Bootstrap-Job hat `ubuntu-latest` als Startpunkt: GitHub muss einen Runner zuweisen, bevor der Checkout und das Lesen von `suite.json` möglich sind. Alle Planungs-, Build-, Verpackungs-, Prüf-, Abschluss- und Veröffentlichungsjobs verwenden danach `build.linux_runner` beziehungsweise die manifestgenerierten Matrizen.

Alle vier öffentlich startbaren Workflows haben ausschließlich `workflow_dispatch` und `workflow_call`. Ein Push startet keinen kostenpflichtigen Build. In Actions wird nur der Manifestpfad ausgewählt; Versionen und Repository-Refs werden im Manifest gepflegt. Das interne `lock_artifact` der beiden wiederverwendbaren Workflows verbindet sie mit dem Controller und ist kein Versionsparameter.

Vor dem ersten Lauf die neun Repositorynamen in `suite.json` prüfen. `SUITE_READ_TOKEN` bleibt das vorhandene Secret mit Contents-Lesezugriff auf diese privaten Repositories. Die früheren `MT5_*_REPOSITORY`-Variablen werden nicht mehr ausgewertet. Der gemeinsame Workflow schreibt mit dem normalen `GITHUB_TOKEN` eine erfolgreiche Baseline in dieses Suite-Repository; sein Abschlussjob hat dafür `contents: write`.

## Ein gemeinsamer RC-Stand

1. In `suite.json` beispielsweise `"version": "v1.0.0-rc1"` setzen und die gewünschten Komponentenstände eintragen. Für eine im Review bereits vollständig feste Baseline `ref` durch `commit` mit vollständiger SHA ersetzen. Die mitgelieferten `main`-Refs sind Startwerte und keine bereits geprüfte Release-Baseline.
2. Die Manifest- und Suite-Änderungen committen. Der Build-Rezept-Commit gehört zum Lock.
3. **Build Suite** manuell starten. Vor den teuren Jobs laufen die lokalen Vertragstests; danach löst der Controller alle noch symbolischen Refs genau einmal auf.
4. Python und C++ erhalten denselben `lock.json`. Jeder Quellcheckout wird vor der Versionsübernahme gegen seine gelockte SHA geprüft.
5. Erst wenn alle Matrixjobs erfolgreich sind und dieselbe Suite-Version und Lock-Prüfsumme melden, wird das gemeinsame Artefakt erstellt. Die kleinen SHA-Baselines und aufgelösten Python-Runtime-Versionen werden dauerhaft unter `candidates/v1.0.0-rc1.json` im Branch `marketforge-candidates` abgelegt. Der Branch wird bei Bedarf angelegt; er enthält keine Binärpakete.

Ein bereits erfolgreicher RC wird nicht überschrieben. Änderungen am Inhalt von `suite.json` erfordern eine neue RC-Baseline. Reine Suite-Tooling-Korrekturen dürfen dagegen mit **Release Suite** direkt auf dem vorhandenen RC aufsetzen, sofern das gesamte Manifest unverändert ist; der verwendete Tooling-Commit wird getrennt dokumentiert. Bei gleicher Baseline werden gespeicherte externe Python-Runtime-Versionen als Constraints wiederverwendet. Der Workflow **Release Suite** baut aus der ausgewählten erfolgreichen RC-Baseline die stabile Version und veröffentlicht sie. Ablauf und das dafür benötigte Suite-Release-Secret stehen in [docs/releases.md](docs/releases.md).

Die RC-Binärartefakte bleiben standardmäßig 14 Tage in Actions. Der Git-Baseline-Datensatz überlebt diese Frist. Ein fehlgeschlagener Job kann im selben Actions-Lauf erneut gestartet werden. Für einen neuen Lauf werden Artefakte voriger Läufe noch nicht als fertige Komponenten übernommen. Vorhandene native Abhängigkeitscaches und deren Fehlerbehandlung bleiben aktiv.

## Version in den Paketen

| Stelle | Für `v1.0.0-rc1` |
|---|---|
| Suite-Lock, Artefakte, CLI `--version` | `v1.0.0-rc1` |
| Python-Distribution und interne Paketabhängigkeiten | `1.0.0rc1` gemäß Python-Versionierung |
| Native Shared Library / EA | Export `const char* marketforge_build_info()` mit Version, Quell-SHA und Lock-Prüfsumme als JSON |
| Windows EXE / DLL | Zusätzlich VERSIONINFO mit vollständigem Versionsstring; das vorgeschriebene numerische Feld wird intern abgeleitet |

Die Versionsübernahme erfolgt **nach dem Checkout** in den wegwerfbaren Arbeitskopien. Der zentrale Hatchling-Adapter setzt Python-Metadaten, pinnt eigene Paketabhängigkeiten und erzeugt CLI-Einstiegspunkte mit `--version`. Normale Aufrufe werden an den vorhandenen Einstiegspunkt weitergereicht. Versionierte Dateien werden auch in sdists und Wheels aufgenommen. Nicht unterstützte Buildbackends und dynamische Versionierung führen zum Fehler statt zu teilweise versionierten Paketen.

Für C++ wird ein gemeinsamer CMake-Hook nur für die vier eigenen Komponenten aktiviert. Er ergänzt Versionsinformationen direkt in die gebauten Programme und Shared Libraries. Bestehende ABI-Nummern, SOVERSION und CMake-Paket-Kompatibilitätsversionen bleiben eigene Verträge. Der normale lokale Komponentenbuild ohne diesen Hook bleibt unverändert. Die SDK- und Inference-ABI wird nicht erweitert.

Nach dem Build werden tatsächlich installierte Python-Distributionen und CLI-Ausgaben sowie die ausgelagerten nativen Programme und Bibliotheken geprüft. Ein Dateiname allein gilt nicht als Versionsnachweis.

## Build-Matrix und Installationsprüfung

| Bereich | Matrix / Verhalten |
|---|---|
| Python | Ubuntu 24.04 und Windows 2022; jeweils 3.12, 3.13, 3.14 und Profile base/full: 12 Jobs |
| C++ | Ubuntu 24.04 und Windows 2022: 2 Jobs; Qt-GUI, LightGBM, Common als Shared Library, getrennte Komponentenbuilds |
| Installationstest | 2 zusätzliche frische Runner, manifestgesteuert; native Programme und Python base mit `build.tool_python`, ohne Neubau |
| Installer | 2 kurze Verpackungsjobs nach den Builds; Windows-Setup und Linux-DEB aus denselben Artefakten, ohne Komponenten-Neubau |
| Python-Installation | Neue kumulative Build-venv, sdist → Wheel, sofortige Installation vor abhängigen Builds, anschließend Offlineinstallation in neue Runtime-venv |
| Native Prüfung | Vorhandene CTest-Verträge, SDK-Consumer, verschobene Runtime, DLL/EA-Laden und Handelsreplay; zusätzlich Versionskontrolle |

Der Python-Korridor wird in die eigenen Paketmetadaten als `>=3.12,<3.15` übernommen. Ein fehlendes Drittanbieter-Wheel bleibt ein Fehler; der Workflow wechselt weder still die Python-Version noch zu einem Quellbuild. Die Erweiterung des Korridors ist durch die Matrix zu bestätigen. `full` nutzt die expliziten Extras aus dem Manifest, unter Windows zusätzlich `mt5`. Die CPU-Torch-Regel bleibt erhalten.

Jeder Job bewahrt eigene Wheels/Quellarchive beziehungsweise native ZIPs und Diagnoseberichte auf. `summary.json`, `commands.log`, `cli-smoke.json`, `environment.json` und `marketforge-versions.json` liegen je nach erreichter Buildstufe im entsprechenden Actions-Artefakt. Drittanbieter-Wheelhouses und venvs werden weiterhin nicht hochgeladen. Die gemeinsame Sammlung enthält zusätzlich `suite.lock.json`, `python-dependencies.json` und `SHA256SUMS.json`.

Ein SHA-Lock reproduziert den Quellstand, keine bitidentischen Binärdateien: Hosted-Runner-Images, Compiler und verfügbare externe Buildwerkzeuge können sich ändern. Aufgelöste Runtime-Abhängigkeiten werden protokolliert und bei Wiederholung eines erfolgreichen RC gepinnt; vollständige Wheel-Hash-Locks und eine archivierte Toolchain sind hier noch nicht enthalten.

## Lokal vor GitHub prüfen

Python 3.12 oder neuer genügt für die Suite-Werkzeuge:

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

Der native Versionstest baut bei vorhandenem Linux-CMake und C++-Compiler ein kleines Programm und eine Shared Library. Er benötigt keine ML-Pakete. Die übrigen lokalen Vertragstests benötigen keinen GitHub-Zugriff.

Für einen echten lokalen Komponentenbuild zuerst die Suite-Änderungen committen. `gh` benötigt Lesezugriff auf die Quellen; alternativ vollständige Komponenten-SHAs direkt ins Manifest eintragen. Danach:

```bash
python -I tools/marketforge.py freeze
```

Die Repositories anschließend unter den im Lock angegebenen Pfaden auf die dort angegebenen SHAs auschecken, einschließlich der nativen Dependencies für einen C++-Build. Die Arbeitskopien müssen sauber sein. Dann wahlweise:

```bash
python -I tools/marketforge.py prepare --scope python
python -I tools/validate_python_suite.py --profile base --output validation/local-base
```

oder mit der bekannten nativen Toolchain:

```bash
python -I tools/marketforge.py prepare --scope cpp
python -I tools/build_cpp_suite.py build
```

Vorhandene Ausgabeverzeichnisse werden nicht wiederverwendet. Die lokale Vorbereitung schreibt keine Änderungen in die Quellrepositories zurück. Native Details stehen in [docs/cpp-build.md](docs/cpp-build.md).

## Installation und nächste Schritte

Schritt 2 ist enthalten: GUI und Qt-Runtime, Windows-Setup und Ubuntu-DEB sowie benutzerspezifische Python-venvs. Optionen, lokale Tests und Installationsaufrufe stehen in [docs/distribution.md](docs/distribution.md). Die eigenen Wheels sind im Installer enthalten; externe Python-Abhängigkeiten werden bei der Einrichtung über das Internet geladen. Ein vollständig offline installierbares Python-Bundle wird noch nicht erzeugt.

Schritt 3 ist ebenfalls enthalten: **Release Suite** übernimmt RC-Promotion, Stable-Neubau, annotierten Tag, GitHub Release, vollständige Commit-/Autorenlisten und installierbare Python-Release-Dateien. Siehe [docs/releases.md](docs/releases.md).
Schritt 4 ergänzt die tatsächliche Installations-, Reinstallations- und Deinstallationsprüfung auf zwei frischen Runnern. Ein optionaler Versionswechsel wird über `verification.upgrade_from` im Manifest festgelegt; ohne Vorgängerversion wird kein erfolgreicher Upgrade-Test behauptet. Ablauf und lokale Vorprüfungen: [docs/verification.md](docs/verification.md).

Nur der ausdrücklich manuell gestartete **Release Suite** veröffentlicht eine stabile Release. Die Build-Workflows allein erzeugen weiterhin Actions-Artefakte; Push-/PR-Trigger bleiben deaktiviert. MQL5-EAs bleiben außerhalb der Suite. Die Inference-DLL wird weiterhin nur einmal gebaut.

Python 3.15 ist vorerst zurückgestellt. Die Wiederaufnahme erfolgt erst nach einer separaten Kompatibilitätsprüfung.

Die Python-Auslieferung umfasst fünf Pakete einschließlich Models-Laufzeit und Orchestrator. Abgrenzung, Abhängigkeiten und RC2-Umstellung: [docs/python-packages.md](docs/python-packages.md).
