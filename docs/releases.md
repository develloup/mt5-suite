# MarketForge – RC bis stabile Release (Schritt 3)

Die Quelle für die Version bleibt `suite.json`. Im Actions-Dialog gibt es keine
Eingaben für Versionsnummern oder Komponenten-Refs. `Release Suite` bekommt wie
die Build-Workflows nur den Manifestpfad.

## Normaler Ablauf

| Phase | Aktion | Ergebnis |
|---|---|---|
| RC 1 | `version: "v1.0.0-rc1"` und Komponentenstände im Manifest committen; **Build Suite** starten | Vollständiger RC-Build mit SHA-Lock, ZIPs, Wheels, Setup und DEB als kurzlebige Actions-Artefakte |
| Weitere RCs | Änderungen vornehmen, Version beispielsweise auf `v1.0.0-rc2` erhöhen, committen und **Build Suite** starten | Neue unabhängige geprüfte Baseline; keine RC-Tags und keine GitHub Releases |
| Auswahl | Beispielsweise der erfolgreiche `v1.0.0-rc6` ist der gewünschte Stand | Dessen Baseline liegt dauerhaft im Branch `marketforge-candidates` |
| Promotion | **Release Suite** auf dem gewünschten Tooling-Commit mit unverändertem RC-Manifest starten | Stable-Version `v1.0.0` wird automatisch aus dem Manifeststring abgeleitet |
| Stable-Build | Bestehendes **Build Suite** wird wiederverwendet | Gleiche Komponenten-SHAs und externe Runtime-Versionen; Programme, Wheels und Installer werden mit der stabilen Version neu erzeugt |
| Veröffentlichung | Nach grünem Gesamtbuild und vollständiger Artefaktprüfung | Annotierter Tag `v1.0.0`, GitHub Release und alle Release-Dateien |

Ein lokal grüner Werkzeugtest ist noch kein gespeicherter erfolgreicher RC.
Vor der Promotion muss **Build Suite** einmal vollständig für den ausgewählten
RC gelaufen sein. Andernfalls endet der Release-Workflow vor den teuren Builds.

Die RC-Version wird nicht umbenannt und ihre Artefakte werden nicht zu stabilen
Dateien erklärt: Die stabile Version steht tatsächlich neu in Programmen,
Bibliotheken, Paketmetadaten und Installern. Der bisherige RC-Datensatz bleibt
als Herkunftsnachweis erhalten; seine Actions-Artefakte dürfen nach 14 Tagen
ablaufen. Die Promotion benötigt diese alten Binärartefakte nicht.

## Manifest- und Git-Zustand

Bei der Promotion liest der Workflow zuerst das ursprüngliche Manifest am
aufgezeichneten RC-Commit. Das **gesamte aktuelle JSON-Dokument** muss identisch
sein: alle Felder, Repository-/Pfadangaben, Refs oder expliziten SHAs, Runner,
Python-Versionen, Extras, Abhängigkeiten und zusätzliche Metadaten. JSON-Formatierung
und die Reihenfolge von Objektschlüsseln sind unerheblich. Fehlende, zusätzliche
oder geänderte Inhalte werden mit dem betroffenen Manifestpfad gemeldet.

Der RC-Lock wird zusätzlich gegen dieses ursprüngliche Manifest geprüft. Refs
werden dabei nicht erneut aufgelöst; sämtliche Modul-SHAs kommen unverändert aus
der erfolgreichen RC-Baseline. Explizit im ursprünglichen Manifest gepinnte SHAs
müssen mit dem RC-Lock übereinstimmen. Die gemessenen externen Python-Versionen
werden wie bisher für den stabilen Neubau fixiert.

Der Commit des **Suite-Toolings** darf abweichen. Der Workflow erzeugt einen
Branch `marketforge-release/v1.0.0-tooling-<vollständige Tooling-SHA>` mit genau
einem neuen Commit auf diesem Tooling-Stand. Der neue Commit ändert ausschließlich:

- das ausgewählte Manifest: finale Version `v1.0.0`, eingefrorene Komponenten-SHAs
  und geprüfte Python-Abhängigkeitsversionen;
- `releases/v1.0.0.json`: unveränderter ursprünglicher RC-Lock und verwendeter
  Tooling-Commit als Herkunftsnachweis.

Das generierte Manifest und der Release-Lock dokumentieren getrennt:

| Feld | Bedeutung |
|---|---|
| `promotion.source_suite_commit` | Ursprünglicher Tooling-/Suite-Commit des erfolgreichen RC |
| `promotion.tooling_commit` | Für diesen stabilen Neubau ausgewählter Tooling-Commit |
| `suite_commit` im Lock | Neuer stabiler Promotionscommit, der tatsächlich ausgecheckt wird |
| `promotion.candidate_digest` | Unveränderter Digest der erfolgreichen RC-Baseline |

Ein älterer unveröffentlichter Promotionsbranch bleibt erhalten. Bei korrigiertem
Tooling verwendet der Workflow den neuen eindeutig benannten Branch, ohne alte
Branches zu verschieben oder zu löschen. Ein Wiederanlauf mit demselben
Tooling-Commit verwendet denselben Branch; widersprüchliche Inhalte dort werden
weiterhin abgelehnt.

Die Komponenten-Repositories erhalten keine Versionscommits. Die Versionen werden
wie bisher in den Build-Arbeitskopien gesetzt. Interne Python-Paketpins wechseln
von RC auf stabil; externe Paketversionen bleiben gleich. Der stabile Neubau samt
Installationsprüfungen läuft weiterhin vollständig. Ein erneuter RC-Komplettbuild
ist bei unverändertem Manifest nicht erforderlich.

Der abschließende Suite-Tag zeigt auf den stabilen Promotionscommit; `main`
wird nicht automatisch umgeschrieben. Bereits vorhandene stabile Tags werden
niemals auf einen neuen Tooling-Stand verschoben. Eine bereits veröffentlichte
Release wird anhand ihrer ursprünglichen Provenienz und Asset-Digests nur lesend
geprüft, auch wenn der Aufruf von neuerem Tooling kommt. Ältere veröffentlichte
Provenienznachweise ohne separates `tooling_commit` bleiben prüfbar.

Für den aktuellen Fall bleibt **v1.0.0-rc2** unverändert: Tooling-Korrektur committen,
pushen und direkt **Release Suite** mit `suite.json` starten. **Build Suite** muss
für diese reine Tooling-Korrektur nicht erneut als RC laufen.

## Credentials

`SUITE_READ_TOKEN` bleibt unverändert: lesender Contents-Zugriff auf die neun
privaten Quellrepositories. Er wird zum Checkout und zur Ermittlung ihrer
Commit-Historien verwendet.

Für **Release Suite** wird zusätzlich das Secret `SUITE_RELEASE_TOKEN` benötigt.
Das Fine-grained PAT muss das **Suite-Repository und alle im Manifest enthaltenen
eigenen Modul-Repositories** abdecken:

| Recht | Einstellung |
|---|---|
| Repository-Auswahl | `mt5-suite` und alle Repositories aus `components` |
| Contents | Read and write |
| Workflows | Read and write |
| Metadata | Automatisches Read-Recht |
| Actions / Administration / weitere Rechte | Nicht erforderlich |

Der Token erzeugt den Promotion-Commit/Branch, Tag und Release und lädt die
Release-Dateien hoch. Für die Git-Referenz-Operationen verwendet diese Implementierung die von GitHub
dokumentierte Berechtigungskombination aus Contents und Workflows write.
Der Release-Zugang erhält außerdem Contents-Schreibzugriff auf die eigenen Module,
um dort die Release-Tags anzulegen. Die bereits eingerichteten Workflows-Rechte
können unverändert bleiben. Alternativ ist ein geeigneter GitHub-App-Installationstoken möglich.

Dieser schreibende Token wird **nicht** an die wiederverwendeten Komponenten-
Builds weitergegeben. Dort bleibt nur der lesende Quelltoken verfügbar. Fehlt
das Release-Secret, schlägt die Vorbereitung vor Beginn der Build-Matrix fehl.

## Vier Jobs im Release-Controller

1. **prepare**: RC-Datensatz prüfen, Stable-Manifest und Herkunftsdatei erzeugen,
   Promotion-Commit exakt wiederverwenden oder anlegen, Stable-Lock bereitstellen.
2. **build**: **Build Suite** mit diesem Lock und diesem Suite-Commit aufrufen.
   Python, C++, Installer und gemeinsame Sammlung nutzen dieselbe Baseline.
3. **stage**: Vollständigkeit und Prüfsummen erneut prüfen, alle Laufzeitpins mit
   dem RC vergleichen, Release Notes und Python-Installationsdateien erzeugen.
   Die fertig vorbereiteten Release-Dateien werden als Actions-Artefakt abgelegt.
4. **publish**: Tag anlegen, einen Draft erzeugen, Dateien hochladen und deren
   serverseitige SHA-256-Digests/Größen prüfen. Erst danach wird der Draft als
   stabile Release veröffentlicht.

Die Release-Dateien und Notes bleiben bei einem Publish-Retry identisch: Es wird
das bereits fertige Stage-Artefakt verwendet. Vorhandene identische Uploads werden
übersprungen; andere Dateien werden nicht mit `--clobber` ersetzt. Ein Abbruch
hinterlässt einen Draft, keine scheinbar vollständige stabile Release.

Bei einem Uploadfehler **Re-run failed jobs** im selben Lauf verwenden. Dadurch
werden weder die Komponenten neu gebaut noch die Notes mit inzwischen anderen
Labels neu generiert. Einen neu gestarteten kompletten Lauf mit abweichenden
Dateihashes auf denselben Draft lässt der Publisher bewusst nicht überschreiben.

Ist dieselbe Release bereits veröffentlicht und stimmen Baseline, Assetliste,
Digests und Größen, endet ein erneuter Start erfolgreich ohne erneute Builds.

## Release-Dateien

Die GitHub Release enthält die bisherigen nativen Runtime-/SDK-ZIPs, die einmal
gebaute MT5-Inference-DLL-Auslieferung, Windows-Setup, Ubuntu-DEB und zusätzlich:

| Datei | Zweck |
|---|---|
| Drei eigene universelle `.whl` | Common, Pipeline und Research in der stabilen Python-Version |
| `marketforge-python-base.txt`, `marketforge-python-full.txt` | Installation aus öffentlichen Release-URLs |
| `marketforge-python-base-local.txt`, `marketforge-python-full-local.txt` | Installation zuvor heruntergeladener Wheels, auch bei privaten Repositories |
| `suite.lock.json` | Vollständige stabile Quell-/Build-Baseline mit RC-Herkunft |
| `python-dependencies.json` | Tatsächlich installierte Versionen aller geprüften Python-Matrixzellen |
| `CHANGELOG.md`, `release-changes.json` | Vollständige Commits und Autoren über Suite und neun eigene Quellrepos |
| `GITHUB_NOTES.md`, `RELEASE_NOTES.md` | GitHub-generierte PR-Notes und kombinierter Release-Text |
| `INSTALL.md` | Passende Pip-/Download-Aufrufe für diese Version |
| `SHA256SUMS.txt`, `release-assets.json` | Datei-Prüfsummen und Größen für den geprüften Upload |

Die vollständige Commit-Liste wird paginiert über die GitHub-API gelesen und
nicht auf die ersten 100 Einträge begrenzt. Co-Autoren werden berücksichtigt.
Bei Folge-Releases wird jeweils gegen die Quell-SHAs der vorherigen stabilen
Release verglichen; neue Repositories beginnen mit ihrer erreichbaren Historie.
Bei einer sehr langen Liste enthält der Release-Text einen Link auf das volle
Changelog, damit die GitHub-Textlänge nicht zur stillen Kürzung führt.

Native Drittanbieter wie vcpkg und LightGBM werden mit ihren gepinnten SHAs
aufgeführt. Ihre gesamten Fremdprojekt-Historien werden nicht als eigene
MarketForge-Beiträge kopiert.

## Python mit pip installieren

Für private Suite-Repositories verwendet pip nicht automatisch die Anmeldung von
`gh`. Daher zuerst die eigenen Wheels und Requirements über GitHub CLI laden:

```bash
gh release download v1.0.0 --repo develloup/mt5-suite \
  --pattern '*.whl' --pattern 'marketforge-python-*.txt' --dir marketforge-python
cd marketforge-python
python3 -m venv .venv
.venv/bin/python -m pip install -r marketforge-python-base-local.txt
```

Unter Windows einen unterstützten vorhandenen Interpreter verwenden, etwa
`py -3.14 -m venv .venv`, anschließend
`.venv\Scripts\python.exe -m pip install -r marketforge-python-base-local.txt`.
Für die deklarierten Extras die jeweilige `full`-Datei wählen.

Die Requirements wählen die geprüften externen Versionen anhand von Plattform
und Python-Minor. Torch verweist bei CPU-Policy direkt auf das passende geprüfte
Wheel im offiziellen CPU-Index. Ein globaler zusätzlicher Index für alle Pakete
wird dafür nicht eingetragen. Die eigenen universellen Wheels werden nur einmal
abgelegt; inhaltliche Unterschiede zwischen Matrixzellen führen zum Fehler.
Normale Zeilenenden und der Build-Generator-Text dürfen sich unterscheiden.

Internet für externe Python-Pakete bleibt erforderlich. Die normalen Setup-/DEB-
Installationswege aus Schritt 2 bestehen unverändert weiter.

## Lokal testen, ohne GitHub-Veröffentlichung

```bash
python3 -I tools/marketforge.py validate
python3 -I -m unittest discover -s tests -v
python3 -I -m unittest discover -s tests -p release_integration.py -v
```

Die Release-Protokolltests verwenden eine reine In-Memory-GitHub-Implementierung.
Sie erzeugen keinen echten Branch, Tag, Upload oder Release und benötigen keine
Secrets. Die Integration prüft einen vollständigen stabilen Test-Artefaktsatz,
Änderungserkennung und eine reale Offline-Pip-Installation der eigenen
Test-Wheels in einer neuen venv.

Erst ein manueller Start von **Release Suite** führt die beschriebenen externen
Schreibaktionen aus. Schritt 4 ergänzt den abschließenden Test der echten
Auslieferung einschließlich Installation und Upgrade auf den Zielsystemen.

Technische Referenzen:

- https://docs.github.com/en/rest/git/refs
- https://docs.github.com/en/rest/git/trees
- https://docs.github.com/en/rest/releases/releases
- https://cli.github.com/manual/gh_release_upload


## Gleicher Release-Tag in allen beteiligten Modulen

Nur bei der **stabilen Release** erhalten alle Repositories aus `components`
denselben Tag wie die Suite, beispielsweise `v1.0.0`. Der Modultag zeigt auf die
jeweilige vollständige Commit-SHA aus dem geprüften Release-Lock. Externe
Abhängigkeiten wie vcpkg und LightGBM werden nicht getaggt. RC-Builds und die
Promotion erzeugen keine Modultags.

Vor dem stabilen Neubau liest der Release-Workflow alle erwarteten Tags und
Quellcommits mit `SUITE_RELEASE_TOKEN`. Bereits vorhandene Tags mit abweichender
Ziel-SHA führen früh zum Abbruch. Diese Vorprüfung legt keine Tags an und kann
Schreibrechte oder Tag-Regeln nicht ohne einen Schreibversuch garantieren.

Erst nach erfolgreichem stabilem Build und vollständiger Prüfung der hochgeladenen
Entwurfsdateien werden fehlende Modultags als annotierte Tags angelegt. Die
Annotation enthält Suite-Repository und Suite-Commit, Komponentenkennung,
Quell-SHA und Lock-Digest. Das Actions-Log zeigt ebenfalls Repository, Tag und
vollständige Quell-SHA. Danach werden alle Modultags erneut geprüft; erst dann
wird der GitHub-Release-Entwurf veröffentlicht.

Passende vorhandene Tags werden übernommen. Tags werden niemals verschoben oder
gelöscht. Die Versionspatches bleiben wie bisher Änderungen der Build-Arbeitskopie;
der Modultag markiert den ursprünglichen Quellcommit und enthält keinen neuen
Versionscommit.

Mehrere Repositories können nicht atomar getaggt werden. Scheitert ein späteres
Tagging etwa an einem Token-Recht oder einer Tag-Regel, bleiben bereits erstellte
Tags bestehen und die Suite bleibt ein Entwurf. Ein erneuter Release-Suite-Lauf
akzeptiert die passenden Tags und ergänzt nur die fehlenden. Eine bereits
veröffentlichte Release wird nur lesend geprüft; fehlen dort Tags oder wurden sie
verändert, wird dies als Fehler gemeldet und nicht still repariert.

Manifestformat, Paketliste, RC2-Version und die Build-Python-/Build-C++-Workflows
bleiben durch diese Ergänzung unverändert.
