# MarketForge – GUI und Installation (Schritt 2)

Der gemeinsame Workflow **Build Suite** baut jetzt nach den erfolgreichen
Python- und C++-Jobs zwei Installer aus deren Artefakten. Es gibt keinen zweiten
C++-Build und keinen zweiten Inference-DLL-Build im Verpackungsschritt.
**Build Python** und **Build C++** bleiben separat startbar und wiederverwendbar.
Automatische Push-/PR-Starts bleiben abgeschaltet.

| Ziel | Auslieferung | Installation |
|---|---|---|
| Windows x64 | `marketforge-v1.0.0-rc1-windows-x64-setup.exe` | Benutzerinstallation unter `%LOCALAPPDATA%\Programs\MarketForge\v1.0.0-rc1` |
| Ubuntu 24.04 x64 | `marketforge-suite_1.0.0~rc1_amd64.deb` | Programmdateien unter `/opt/marketforge`, Aufrufe unter `/usr/bin` |
| Beide | Bisherige Runtime-/SDK-ZIPs und eigene Python-Wheels | Bleiben zusätzlich in den Actions-Artefakten |

Die Versionsformate des Installers werden aus dem einen Manifeststring abgeleitet.
Debians `~rc1` sortiert vor der späteren stabilen Version; Programme und Libraries
melden weiterhin den vollständigen Suite-String `v1.0.0-rc1`. Für Windows entsteht
zusätzlich das technisch vorgeschriebene numerische VERSIONINFO-Feld.

## GUI und Qt

Der native Workflow setzt `MT5SIM_BUILD_GUI=ON` und baut `mt5sim-gui` neben den
bisherigen CLI-/Testzielen. Der zentrale Versionshook versieht auch die GUI mit
Suite-Version und Build-Identität; die vorhandenen Titel-/About-Anzeigen erhalten
dieselbe Version. Die lokale CMake-Option bleibt unverändert erhalten.

Qt und aqtinstall sind in `suite.json` unter `build.qt` gepinnt. Verwendet werden
Qt 6.8.3 und aqtinstall 3.3.0. Der Workflow lädt ausschließlich QtBase, unter Linux
zusätzlich das passende ICU-Archiv. Der SDK-Cache wird über die vorhandene
Cache-Retry-/Fehlerbehandlung wiederverwendet. Ein Cache-Transportfehler wird
weiterhin nicht als bestätigter Cache-Miss behandelt.

Die Windows-Auslieferung verwendet `windeployqt` und nimmt die MSVC-CRT-Dateien
vom Redist-Verzeichnis der ausgewählten Toolchain auf. Unter Linux werden Qt,
ICU und die tatsächlich benötigten Shared Libraries in der privaten Runtime
zusammengestellt. Die Desktop-Plattform ist X11/XCB; unter Wayland wird XWayland
verwendet. Die Plattformplugins `xcb`, `offscreen` und `minimal` werden gezielt
mitgeliefert. Qt-Lizenztexte und die Quellreferenz liegen unter `licenses/qt`.

`qt.conf` und relative Loader-Pfade verweisen ausschließlich auf die ausgelieferte
Runtime. Der native Smoke-Test startet die verschobene GUI mit `--help` und
`QT_QPA_PLATFORM=offscreen`, ohne Qt-SDK-Suchpfade. `--version` wird ebenfalls
geprüft. Das ersetzt noch keinen interaktiven GUI-Funktionstest.

## Windows-Setup

Das Setup verwendet NSIS Modern UI mit der Bezeichnung **MarketForge Suite**,
Startmenüeinträgen und einem Eintrag unter „Installierte Apps“. Es benötigt für
die MarketForge-Dateien keine Administratorrechte und ändert nicht dauerhaft
den globalen PATH.

Die Komponentenwahl bietet:

- Simulator, Inference und EAs als Pflichtteil;
- Einrichtung der Python-Werkzeuge, standardmäßig ausgewählt, mit Profil `base`;
- optional die zusätzlichen Pakete aus Profil `full`;
- optional eine Python-Nachinstallation über `winget`, falls noch keine
  unterstützte Installation existiert.

Vor dem Kopieren der MarketForge-Dateien prüft ein PowerShell-Skript auf
vorhandenes, standardmäßiges 64-Bit-CPython 3.12 bis 3.14 mit GIL. Es nutzt
Registrierung, Launcher und PATH und verhindert automatische Installationen
durch den Python-Launcher während der bloßen Erkennung. Free-threaded,
32-Bit- und ARM-Interpreter werden für diese x64-Auslieferung abgewiesen.

Nur wenn die Nachinstallation ausdrücklich ausgewählt wurde, wird bei Bedarf
`winget install` für die im Manifest gewählte Build-Python-Minorversion aufgerufen.
Ist winget nicht verfügbar, nennt das Setup die manuelle Python-Installation als
nächsten Schritt. MarketForge enthält keinen eingebetteten Python-Interpreter.

Bei Bedarf lässt sich ein konkreter Interpreter beim Setup vorgeben:

```powershell
.\marketforge-v1.0.0-rc1-windows-x64-setup.exe /PYTHON="C:\Pfad\Python314\python.exe"
```

Im Startmenü öffnet **MarketForge Shell** eine Konsole mit den lokalen Programmen
im PATH. **Python einrichten** kann eine übersprungene oder fehlgeschlagene
Einrichtung wiederholen. Für nachträgliche Zusatzpakete kann dort auch
`marketforge-python-setup -Profile full` verwendet werden.

Die Python-Umgebung liegt benutzerspezifisch unter
`%LOCALAPPDATA%\MarketForge\venvs\<Version-Lock>\<Python-Profil>`. Fehlerprotokolle
liegen daneben. Schlägt erst die Paketinstallation fehl, bleiben die bereits
installierten nativen Programme mit ihrem Uninstaller verfügbar; die neue,
unvollständige venv wird entfernt und kann erneut eingerichtet werden.

Der Ordner `integrations\mt5\MQL5\Libraries` enthält die bereits einmal gebaute
Inference-DLL und deren Abhängigkeiten. Das Setup überschreibt keine Dateien in
vorhandenen MetaTrader-Datenverzeichnissen. Dieser Inhalt kann gezielt in das
Datenverzeichnis des gewünschten Terminals übernommen werden. MQL5-EAs bleiben
außerhalb der Suite; die bisherigen SDK-ZIPs bleiben die Entwicklerauslieferung.

## Ubuntu-Installation

```bash
sudo apt install ./marketforge-suite_1.0.0~rc1_amd64.deb
```

APT löst die normalen Systemabhängigkeiten einschließlich `python3-venv` auf.
Es wird kein eigener Python-Interpreter installiert. Die GUI ist anschließend
über das Anwendungsmenü **MarketForge Simulator** oder `mt5sim-gui` erreichbar.

Die Python-Werkzeuge werden anschließend **als normaler Benutzer** eingerichtet:

```bash
marketforge-python-setup
# Alternativ mit den im Manifest deklarierten Zusatzpaketen:
marketforge-python-setup --profile full
marketforge-python-doctor
```

Die Einrichtung wird nicht in einem DEB-`postinst` ausgeführt. Es gibt keine
Pip-Installation als root, keinen Eingriff in die System-Site-Packages und
keine Umgehung von PEP 668. Jeder Benutzer erhält seine eigene venv unter
`${XDG_DATA_HOME:-$HOME/.local/share}/marketforge/venvs/`.

Die eigenen Wheels liegen im Paket. Ihre externen Runtime-Abhängigkeiten werden
bei der Einrichtung aus den Paketquellen geladen; eine Internetverbindung ist
dafür erforderlich. Dabei werden die erfolgreich geprüften Versionen des
passenden Betriebssystems, Python-Minors und Profils als Constraints übernommen.
Die CPU-Torch-Regel bleibt aktiv. Der Installer enthält keine großen externen
Wheelhouses und ist kein vollständig offline installierbares Python-Bundle.

Paketchecksummen, Suite-Version und Commit-Lock werden vor der Installation
überprüft. Eine neue venv wird erst nach erfolgreicher Paket-/CLI-Versionsprüfung
als verwendbar markiert. Dieselbe vollständige Umgebung wird wiederverwendet;
eine fremde oder unvollständige Umgebung wird nicht überschrieben.

## Upgrade und Deinstallation

Ein DEB-Upgrade verwaltet die nativen Dateien über dpkg. Windows legt jede
Suite-Version in einem eigenen Verzeichnis und mit eigenem Uninstaller ab.
Parallele Versionen sind damit möglich. Die jeweils zuletzt eingerichtete venv
gilt für die Python-Aufrufe dieser Version und Baseline.

Die Uninstaller entfernen ausschließlich ausgelieferte Programmdateien und
Verknüpfungen. Python-Interpreter, benutzereigene venvs, Modelle, Marktdaten und
Ergebnisse werden nicht entfernt. Nicht mehr benötigte venv-Versionen können
anschließend ausdrücklich von Hand gelöscht werden.

## Lokal prüfen, ohne Runner-Minuten

Im Suite-Repository:

```bash
python3 -I tools/marketforge.py validate
python3 -I -m unittest discover -s tests -v
python3 -I -m unittest discover -s tests -p installer_integration.py -v
```

Die Installerintegration verwendet kleine Testartefakte. Unter Linux baut und
entpackt sie ein echtes DEB; bei vorhandenem `makensis` kompiliert sie außerdem
den Windows-Installer. Eine echte frische venv wird eingerichtet und erneut
verwendet. Es werden keine Produktions-ML-Abhängigkeiten geladen. Fehlende lokale
Plattformwerkzeuge führen bei den entsprechenden Tests zu einem Skip.

Die teureren Installerintegrationstests laufen in GitHub einmal vor der großen
Matrix und zusätzlich im Windows-Verpackungsjob, statt in jeder Python-Matrixzelle.

Für einen vollständigen lokalen nativen Suite-Build muss nach dem SHA-Lock
auch das Qt-SDK eingerichtet werden. Für die aktuelle Manifestversion unter Linux:

```bash
python3 -I tools/qt_runtime.py install --cache "$PWD/.marketforge/qt"
export MARKETFORGE_QT_ROOT="$PWD/.marketforge/qt/6.8.3/gcc_64"
export MARKETFORGE_QT_LICENSES="$PWD/.marketforge/qt/licenses/6.8.3"
```

Bei einer späteren Änderung von `build.qt.version` sind die beiden Pfade
entsprechend anzupassen. Der lokale Compiler benötigt außerdem die Qt-
Systemvoraussetzungen, insbesondere OpenGL-Entwicklungsdateien und XCB-Cursor.
In GitHub übernimmt der Workflow diese Einrichtung automatisch.

Wer bereits Artefakte eines gemeinsamen Builds heruntergeladen hat, kann die
Pakete ohne Komponenten-Neubau erzeugen. `package-input/python` muss die acht
Artefaktordner **eines** Betriebssystems enthalten, `package-input/native` dessen
natives Artefakt. `.marketforge/lock.json` muss aus genau diesem Lauf stammen:

```bash
python3 -I tools/package_suite.py \
  --native package-input/native \
  --python package-input/python \
  --platform linux \
  --output suite-packaging
```

Für Windows `--platform windows` verwenden; dafür wird NSIS benötigt. Die
Artefakte werden nur kombiniert, nachdem Version, Lock-Prüfsumme, native
Checksummen und die eigenen Wheel-Identitäten geprüft wurden.

## Weitere Schritte

Schritt 3 ergänzt RC → stabile Version, Tag und GitHub Release. Schritt 4 prüft
die realen Installer auf sauberen Zielsystemen einschließlich Upgrade und
Deinstallation. Dieser Patch startet keinen GitHub-Lauf und veröffentlicht nichts.

Technische Referenzen:

- https://doc.qt.io/qt-6.8/windows-deployment.html
- https://doc.qt.io/qt-6.8/linux-deployment.html
- https://aqtinstall.readthedocs.io/en/v3.3.0/cli.html
- https://nsis.sourceforge.io/Docs/Chapter4.html
- https://docs.python.org/3/using/windows.html
