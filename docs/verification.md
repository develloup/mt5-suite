# MarketForge: abschließende Auslieferungsprüfung (Schritt 4)

## Runner kommen aus dem Manifest

`build.linux_runner` und `build.windows_runner` steuern nicht nur die Matrizen, sondern auch Planung, Zusammenstellung und Release-Jobs. Es gibt keine zusätzlichen Runner-Parameter in der Oberfläche. Ein abweichender Manifestpfad wird durch alle wiederverwendbaren Workflows weitergereicht.

Einzige Ausnahme ist `.github/workflows/read-suite.yml`: GitHub wertet `runs-on` aus, bevor der Job Dateien auschecken und lesen kann. Dieser kurze gemeinsame Bootstrap läuft auf `ubuntu-latest`, liest das ausgewählte Manifest am gewählten Suite-Commit und gibt die Runner als Job-Outputs zurück. Er baut und installiert nichts. Die eigentlichen Jobs verwenden `needs.*.outputs.linux_runner` oder die Manifest-Matrix.

GitHub-Dokumentation: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability

## Was Build Suite zusätzlich prüft

Nach den zwei Verpackungsjobs starten zwei neue, frische Runner. Es werden nur die fertigen Installer heruntergeladen; C++ und Python werden dort nicht neu gebaut. Der Prüfer benutzt `build.tool_python` und das Profil `base`. Der vollständige Python-Korridor und beide Profile bleiben durch die 12 bestehenden Python-Zellen abgedeckt; die neue Installationsprüfung dupliziert diese Matrix nicht.

| Prüfung | Windows | Ubuntu |
|---|---|---|
| Echte Installation | NSIS-Setup `/S`, vorhandenes Python explizit über `/PYTHON=...`, Zielpfad mit Leerzeichen | `sudo -n apt-get install` der DEB-Datei; Python-Einrichtung anschließend als normaler Benutzer |
| Systemintegration | Registrierung unter HKCU, Version/Installationsort, vier Startmenü-Verknüpfungen | `/usr/bin`-Launcher und Desktop-Datei |
| Native Programme | CLI/GUI `--version`, GUI `--help` ohne Display, LightGBM, alle EA-Module, Versionsinformationen der installierten DLLs | Entsprechende Prüfungen einschließlich Shared Libraries und sauberem Suchpfad |
| Zusammenspiel | Installierter Simulator + Model-EA + Inference; synthetische EURUSD/M5-Daten; mindestens ein Trade erforderlich | Gleiches Szenario |
| Python | Neue benutzerspezifische venv in einem Pfad mit Leerzeichen/Umlaut; Metadaten, `pip check`, installierte CLI-Launcher mit `--version` und `--help` | Gleiche venv-/CLI-Prüfung; kein Root-venv und keine Änderung des System-Python |
| Erneute Installation | Derselbe Installer; fertige venv wird wiederverwendet, unveränderte Environment-Marker | Dasselbe DEB und dieselbe venv |
| Deinstallation | Echte Deinstallation; Registrierung/Verknüpfungen/gelieferte Programme verschwinden | `apt-get remove`; Programme/Launcher/Desktopeintrag verschwinden |
| Daten | Benutzerdatei und fertige venv bleiben nach Deinstallation erhalten | Dasselbe Verhalten |

Die Testdaten und venvs liegen im temporären Arbeitsverzeichnis des frischen Runners. Nach dem Erhaltungsnachweis entfernt der Prüfer ausschließlich diese eigenen Testdaten. Sie werden nicht als großer Artefaktinhalt hochgeladen. Befehlsprotokoll und pip-Setup-Logs werden vorher gesichert. Ein Fehler bleibt rot; eine teilweise begonnene Installation wird im `finally`-Pfad aufgeräumt.

Eine grafische Interaktion mit dem Simulator und ein echter MetaTrader-Prozess werden dadurch nicht getestet. MQL5-EAs bleiben außerhalb der Suite. Die Python-Autoinstallation über winget ist ein optionaler Benutzerpfad; die CI verwendet das bereits ausgewählte Python und prüft keine Veränderung des Runner-Python.

## Upgrade bewusst auswählen

Für die erste Version:

```json
"verification": {"upgrade_from": null}
```

Die Ausgabe meldet `upgrade: "not_tested_no_previous_version"`. Ein Upgrade wird damit ausdrücklich nicht als getestet ausgewiesen.

Ab einer späteren Version, beispielsweise `v1.1.0-rc1`, kann die bereits veröffentlichte Vorgängerversion festgelegt werden:

```json
"verification": {"upgrade_from": "v1.0.0"}
```

Der Wert muss eine ältere stabile Suite-Version sein. Nach dem Erstinstallationszyklus lädt der Prüfer deren Installer aus dem eigenen GitHub Release, installiert ihn und wechselt auf die aktuelle Version. Die ältere Version und ihre Python-Abhängigkeiten müssen noch installierbar sein. Fehlender Download oder fehlgeschlagener Versionswechsel blockiert den Build; es gibt kein stilles Überspringen. Diese zusätzliche Prüfung braucht entsprechend mehr Installationszeit und Downloads. Windows-Versionen können getrennte Installationsverzeichnisse besitzen; die Prüfung kontrolliert die aktuelle Version und entfernt danach beide Testinstallationen. Sie behauptet keine automatische Migration bestehender Benutzerdaten.

## Freigabe und Berichte

`marketforge-validation-<Runner>` enthält insbesondere `installation.json`, `commands.log`, gegebenenfalls Python-Setup-Logs, die installierten Binärversionen und den Replay-Bericht. `summary.json` bleibt bei Fehlern `success: false`.

Die Zusammenstellung erwartet jetzt 18 erfolgreiche Zellen: 12 Python, zwei C++, zwei Installer, zwei Installationsprüfungen. Fehlende, falsche oder unvollständige Installationsnachweise verhindern das Speichern einer erfolgreichen RC-Baseline. Release Suite prüft diese Zellen ebenfalls und legt zusätzlich `installation-verification.json` in die stabile GitHub Release.

Änderungen am Inhalt des Manifests gehören zu einer neuen RC-Baseline. Reine Korrekturen am Suite-Tooling können über **Release Suite** mit dem bereits geprüften RC verwendet werden: Das gesamte Manifest wird gegen die ursprüngliche Datei im RC-Commit geprüft; die Modul-SHAs und die gemessenen Abhängigkeitsversionen bleiben aus dem RC-Lock eingefroren. Der neue Tooling-Commit wird separat dokumentiert. Den vorhandenen RC-Datensatz nicht überschreiben und dafür keinen erneuten Build-Suite-Lauf unter derselben RC-Version starten.

## Lokal prüfen, ohne Runner-Minuten

Im Suite-Verzeichnis:

```bash
python3 -I tools/marketforge.py validate
python3 -I -m unittest discover -s tests -v
python3 -I -m unittest discover -s tests -p installer_integration.py -v
python3 -I -m unittest discover -s tests -p release_integration.py -v
```

Die Installer-Tests bauen, sofern verfügbar, ein echtes NSIS-Setup und ein DEB mit kleinen Testinhalten; sie installieren diese Pakete nicht ins lokale System. Sie prüfen außerdem die neue lokale venv mit Fixture-Wheels. CMake/C++ und NSIS müssen für die entsprechenden Tests vorhanden sein; fehlende optionale Testwerkzeuge werden als `skipped` ausgewiesen. `actionlint .github/workflows/*.yml` prüft die Workflow-Dateien, wenn actionlint lokal installiert ist.

Optional, nach bereits vorhandenem `.marketforge/lock.json`:

```bash
python3 -I tools/check_installation.py --installers installer-input --output installation-local
```

Ohne `--execute` wird nur der Prüfplan ausgegeben. Es werden weder Dateien installiert noch Pakete heruntergeladen. `--execute` ist auf wegwerfbare GitHub-hosted Runner beschränkt, da der echte DEB-Test `/opt/marketforge` und die Paketverwaltung benutzt.

Erst danach **Build Suite** einmal bewusst manuell starten. Dieser Patch startet keinen Workflow und veröffentlicht keine Release. Der tatsächliche Betrieb der ausgelieferten Installer muss in diesem Lauf noch bestätigt werden.
