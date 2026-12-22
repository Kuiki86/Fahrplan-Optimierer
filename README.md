# Fahrplan-Optimierer

Plant Fahrgemeinschaften für Lehrkräfte aus Untis-Stundenplänen (A- und B-Wochen): Pläne hochladen, markierte Stellen prüfen, Plan berechnen, als PDF speichern.

**Web-App:** https://kuiki86.github.io/Fahrplan-Optimierer/

- Läuft komplett im Browser (Python über Pyodide/WebAssembly); Stundenpläne und Ergebnisse verlassen den Rechner nicht, es gibt keinen Server und keine Anfragen an fremde Server.
- Beim ersten Besuch werden ca. 50 MB geladen (Python-Laufzeit, Rechenbibliotheken, PDF-Leser), danach aus dem Browser-Cache.
- Schulprofil (Gebäude, Räume, Fächer, Jahrgänge, Dauer der Busaufsicht) ist in der App einstellbar; mitgeliefert ist das Profil der IGS Friesland Nord.
- Lizenz: GNU AGPL-3.0 (`LICENSE`); Drittanbieter siehe `THIRD_PARTY_NOTICES.md`.

Die veröffentlichte Seite liegt in `docs/` und wird mit `webapp/build.py --pyodide-dir … --source-url https://github.com/Kuiki86/Fahrplan-Optimierer --out docs` erzeugt. Im Repository liegen nur synthetische Beispieldaten, keine echten Stundenpläne.

---

# Fahrplan-Optimierer für Claude · Paket V1.7.2 (Engine V1.5.6, Basis V1.5.5)

Dieses Paket enthält den gesamten gespeicherten Plugin-Quellcode (39 Originaldateien), die unveränderte Python-Arbeitskopie, eine Claude-spezifische Skill-Anleitung, ein Manifest und die Entwicklungsübergabe. Die Originaldateien wurden einzeln vom Plugin abgerufen und anhand Bytezahl und FNV-1a-Prüfsumme abgeglichen. Die zusätzlich erstellten Claude-Dateien sind ein Portierungsstart, kein bereits auf Claude freigegebenes Produkt.

## Importieren
- Claude.ai/Claude Cowork: Unter Customize > Plugins > Add > Upload plugin diese ZIP auswählen, sofern verfügbar. Das Archiv enthält genau ein `.claude-plugin/plugin.json`. Neue Aufgabe öffnen und den Skill `fahrplan-optimierer:fahrplan` auswählen oder die Aufgabe beschreiben.
- Claude Code: ZIP entpacken, im Projektordner `claude --plugin-dir .` starten, anschließend `/fahrplan-optimierer:fahrplan` verwenden. Der Plugin-Ordner kann auch separat als Entwicklungsprojekt geöffnet werden.
- Für Weiterentwicklung in Claude zuerst `CLAUDE.md` lesen lassen. Die Installation und Ausführung auf dem jeweiligen Claude-Host muss noch überprüft werden. Python- und Paketverfügbarkeit hängen vom Host ab.

Offizielle Dokumentation: https://claude.com/docs/plugins/overview und https://code.claude.com/docs/en/plugins/create (abgerufen 14.12.2026).

## Lokale Python-Umgebung
Python 3 mit NumPy, SciPy (MILP), PyMuPDF und ReportLab erforderlich. Beispiel:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r skills/fahrplan/requirements.txt
python verify_original.py
python skills/fahrplan/run_tests.py --quick --jobs 1
python skills/fahrplan/run_tests.py --jobs 1 --report reports/regression.json
```

Die Paketversionen in requirements.txt sind vorgeschlagene Mindestversionen, kein getesteter plattformübergreifender Lock. In dieser Sitzung standen Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, PyMuPDF 1.26.7, ReportLab 4.4.9 zur Verfügung.

## Bedienung über die Engine

```bash
python skills/fahrplan/scripts/engine.py batch stundenplan.pdf sammlung.zip > entwurf.json
# Alle Termine visuell prüfen; review.finalize mit bestätigten Events und Entscheidungen aufrufen.
python skills/fahrplan/scripts/engine.py solve geprueft.json > ergebnis.json
python skills/fahrplan/scripts/variants.py geprueft.json > varianten.json
python skills/fahrplan/scripts/export_pdf.py geprueft.json ergebnis.json fahrplan.pdf
```

Vor `solve` muss die echte Sichtprüfung erfolgt sein. `review.finalize` erzeugt die Tagesdaten aus bestätigten Terminen. Keine Prüfpunkte einfach löschen. Details in SKILL.md und REFERENCE_ORIGINAL.md. Für einen Test ohne echte Daten enthält `examples/synthetic_reviewed.json` ausdrücklich synthetische, bereits als Testdaten gekennzeichnete Datensätze.

## Web-Oberfläche (neu in V1.6.0)
`webapp/` enthält eine Browser-Oberfläche, die die unveränderte Python-Engine über Pyodide (WebAssembly) ausführt. Es gibt keine zweite Fachlogik: `webapp/bridge.py` reicht Eingaben an engine, review, audit_engine, changes, change_store, conflicts, global_conflicts, variants und export_pdf weiter und gruppiert nur das auditierte Ergebnis für die Anzeige.

Ablauf in der App: 1 Hochladen (alle Untis-PDFs und ZIP-Sammlungen auf einmal; eingelesen mit `intake.batch` + `engine.parse`, unverändert, PyMuPDF in Pyodide) → 2 Prüfen (Teilnehmende abwählen, jede markierte Stelle per Klick entscheiden – z. B. Busaufsicht mit vorgeschlagener Zeit –, Übersicht mit Originalen abgleichen, Bestätigung, `review.finalize`; Stundenraster wird aus der Vorlage übernommen) → 3 Konfiguration (je Kürzel 3/4/5 Plätze, Kann fahren, Ziel 1–3, Tage fest/nie, Stundenzuordnung, Profil, Zeitbudget, Bestätigung) → 4 Fahrplan (Hin/Rück je Tag, A/B, Fahrer fett, C unterstrichen, Aufsicht blau, Kennzahlen, Audit, Diagnose, Varianten, globale Konfliktprüfung, PDF) → 5 Änderungen (Kürzel/Woche/Tag, Hin-/Ab-Stunde, Früh-/Busaufsicht, fest/flexibel, dauerhaft/beide Wochen/einmalig, Journal speichern/laden, Anwenden mit Reparatur-Solver).

```bash
pip download --no-deps reportlab==4.4.9 -d wheels
python webapp/build.py --reportlab-wheel wheels/reportlab-4.4.9-py3-none-any.whl --pyodide-dir /pfad/zu/pyodide-0.29.5   # -> webapp/dist/ inkl. Laufzeit (ca. 47 MB)
python webapp/tests/test_bridge.py
# UI-Test (Playwright + Chrome, Pyodide-Distribution 0.29.5 lokal entpackt):
python webapp/build.py --reportlab-wheel wheels/reportlab-4.4.9-py3-none-any.whl --pyodide-index /pyodide/ --out /tmp/dist
python webapp/tests/ui_test.py /tmp/dist /pfad/zu/pyodide
```

`webapp/dist/` ist eine statische Seite (index.html, worker.js, zwei JSON-Bündel) und kann als Claude-Artefakt oder später z. B. über GitHub Pages ausgeliefert werden. Seit V1.6.3 liegen Python-Laufzeit und Pakete (Pyodide 0.29.5, gekürzte Paketliste, ca. 47 MB) als eigene Dateien im Artefakt unter `pyodide/`; cdn.jsdelivr.net dient nur noch als Ersatzquelle. Grund: Im Claude-Viewer hing der Start beim Laden vom CDN. Der Viewer liefert keine Archivdateien aus, deshalb heißen .zip/.whl dort *.zip.wasm/*.whl.wasm (gleiche Bytes); der Worker leitet die Anfragen um. Der Ordner `webapp/dist/pyodide/` ist wegen der Größe nicht im Paket-ZIP und wird mit `--pyodide-dir` erzeugt. Die Daten verlassen den Browser nicht. Beim ersten Besuch lädt die App rund 46 MB (Python-Laufzeit, SciPy/NumPy, PDF-Leser); ein Ladebalken zeigt Schritt, MB-Stand und Zeit, der PDF-Leser wird direkt nach dem Start im Hintergrund vorgeladen, und beim nächsten Besuch kommt alles aus dem Browser-Cache. Das Einlesen selbst dauert im Browser etwa 20 ms pro Plan. Einlesen lässt sich abbrechen; der Rechenkern startet dann neu.

## Prüfhilfe beim Import (V1.6.4)
`webapp/assist.py` liest aus derselben PDF-Seite die Lage von Vermerken und schlägt Entscheidungen vor; die Engine bleibt unverändert, alles geht als begründete Entscheidung an `review.finalize`, die Sichtprüfung bleibt Pflicht, jede automatische Entscheidung ist änderbar.
- Vermerk vor der 1. Stunde (GebA/GebB/GebC, C-HuT …) = Frühaufsicht: bei Unterricht ab der 1. Stunde bleibt die Fahrzeit, sonst Ankunft zur 1. Stunde (V1.7.1).
- Bus nach der letzten Stunde = Busaufsicht; Rückfahrt um die im Schulprofil festgelegte Dauer später (IGS: 40 min, V1.7.1). „BUS C“ wird zusätzlich erkannt (Parser sucht nur „Bus“).
- Vermerke während des Unterrichtstags (Jg 10, GebA in einer Pause) = nicht fahrtrelevant.
- Kasten ohne WA/WB = jede Woche, auch schmale Kästen.
- Überlappende Termine derselben Person werden zusammengefasst (für die Fahrt zählt die Anwesenheit); die Oberfläche zeigt, welche.
- Berechnung: Option „Personen mit Früh-/Busaufsicht möglichst gemeinsam fahren lassen“ (Standard an) = `engine.solve(..., duty_first=True)`.

## Schulprofil und Engine V1.5.6 (V1.7.0)
- Schulprofil (`webapp/profiles/igs_friesland_nord.json`, in der App bearbeitbar, im Browser und in der Projektdatei gespeichert): Gebäude mit Standort für die Fahrt (A+B → B, C → C), Raummuster, Fachregeln mit optionalem Jahrgangsbereich, Jahrgangsregeln (Q1 = 12, Q2 = 13). Reihenfolge Raum vor Fach vor Jahrgang. Gelbe Kästen zählen nur als C, wenn das Profil es so festlegt (bei der IGS ist Gelb eine Fachfarbe; die Engine wertet Gelb sonst pauschal als C).
- Engine V1.5.6: einzige Änderung gegenüber V1.5.5 ist die Option `solve(..., changes_priority=True)`: Gebäudewechsel an Fahrtagen direkt nach dem Fahrtag-Ziel. Ohne Option unverändert. `webapp/build.py` lässt nur genau diese Abweichung zu; die Originalreferenz `original-openai/` bleibt unverändert. Test: `test_changes_priority.py`.
- Befund: Die Option `duty_first` der Engine wirkt nur im Reparaturmodus (steht im Block für Vorpläne). Der Schalter dafür aus V1.6.4 wurde entfernt; Aufsichtspersonen zusammenzulegen ist ohnehin das dritte Ziel.

## Lizenz und Datenschutz (V1.7.2)
- Lizenz: GNU AGPL-3.0 (`LICENSE`), weil der PDF-Leser PyMuPDF AGPL-lizenziert ist. Drittanbieter-Komponenten und ihre Lizenzen: `THIRD_PARTY_NOTICES.md`, Lizenztexte in `licenses/`. Die Web-App zeigt in der Fußzeile den Link zum Quellcode (`build.py --source-url`).
- Datenschutz: Die Web-App lädt nichts von fremden Servern – Python-Laufzeit, Pakete und Schriften liegen bei der App (keine Google Fonts, kein CDN). Stundenpläne und Ergebnisse bleiben im Browser; gespeichert wird nur auf ausdrücklichen Wunsch (Download) und das Schulprofil im Browser-Speicher.

## Struktur
- `.claude-plugin/plugin.json`: neu erstelltes Claude-Manifest
- `skills/fahrplan/SKILL.md`: Claude-Workflow
- `skills/fahrplan/scripts/`: aktive Arbeitskopie sämtlicher Originalskripte und Tests
- `skills/fahrplan/REFERENCE_ORIGINAL.md`: vollständige historische Fachanforderungen
- `original-openai/`: unveränderte Referenz des Originalplugins, einschließlich OpenAI-Manifeste
- `skills/fahrplan/run_tests.py`: portabler Teststarter (Testkopien mit temporären Ausgabeorten)
- `verify_original.py`, `ORIGINAL_MANIFEST.json`: Integritätsprüfung
- `reports/`: tatsächlicher Prüfstand
- `CLAUDE.md`: Entwicklungsauftrag, Regeln und nächste Schritte
- `webapp/`: Web-Oberfläche (src, build.py, bridge.py, tests, dist)
- `tests/plugin_check.py`: Strukturprüfung des Plugins
- `examples/synthetic_demo.json`: synthetische Demodaten mit 12 Kürzeln, Aufsichten, B/C-Gebäuden

## Grenzen
V1.5.7 wurde als frühere Projektdatei gefunden, ist jedoch technisch nicht in diese Sitzung kopierbar. Enthalten ist vollständig V1.5.5, nicht V1.5.7. Keine Live-Installation in Claude vorgenommen. Die Web-Oberfläche ist lokal in Headless Chrome getestet; der Betrieb im Claude-Artefakt-Viewer mit Pyodide vom CDN ist noch zu bestätigen. Der Originaltest test_review.py benötigt eine lokale Original-PDF, die absichtlich nicht enthalten ist. Andere Originaltests mit historischen /mnt/data- und /tmp-Pfaden werden durch den neuen Starter in temporären Kopien angepasst. Der ursprüngliche Python-Code bleibt unverändert.
