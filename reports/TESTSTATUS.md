# Prüfstand 14.12.2026 · Paket V1.6.0 (Engine V1.5.5 unverändert)

Umgebung: Linux, Python 3.13.18, NumPy 2.3.5, SciPy 1.18.1, PyMuPDF 1.26/2.x (`fitz`), ReportLab 5.0.1; Browser-Tests mit Google Chrome headless, Pyodide 0.29.5 (Python 3.13.2, SciPy 1.14.1), ReportLab 4.4.9 im Browser.

## Integrität
- `verify_original.py`: 39 Originaldateien bestätigt (Größe, FNV-1a, SHA-256).
- Arbeitskopie `skills/fahrplan/scripts/` byte-identisch mit `original-openai/skills/fahrplan/scripts/`. Die Engine wurde nicht verändert.
- Die Web-App prüft beim Start im Browser die SHA-256 aller 11 geladenen Engine-Dateien gegen `ORIGINAL_MANIFEST.json`; `webapp/build.py` bricht bei Abweichung ab.

## Regression (vollständig, nicht Schnellmodus)
`run_tests.py --jobs 2 --timeout 400`: **19 PASS, 0 FAIL, 0 TIMEOUT, 1 SKIP** (`reports/regression.json`). SKIP: `test_review.py` benötigt die Original-PDF, die absichtlich nicht enthalten ist. Damit sind gegenüber dem Stand vom Vormittag auch test_dense, test_export_large, test_export_rows, test_repair, test_oracle (36 Enumerationsvergleiche), test_variants, test_layout, test_preferences und test_joint_wishes nachweislich bestanden.

## Stresstest 30 Personen (`scripts/stress.py`, 3 Seeds, je 300 Tagesdatensätze)
Alle drei Seeds `optimal`, 7/7 Stufen bewiesen, Audit bestanden, PDF 4 Seiten (`reports/stress_30_personen.log`):
- Seed 42: 27,7 s, Kennzahlen [0,0,1,108,0,-164,7] – identisch mit FORMULA.md
- Seed 43: 17,1 s, [0,0,2,108,0,-138,2]
- Seed 44: 4,9 s, [0,0,3,108,0,-144,7]

## Web-Oberfläche
- `webapp/tests/test_bridge.py` (nativ): bestanden – Validierung, Lösen/Audit/Ansicht, Kapazität 3/5, Fahrerwünsche, Varianten, globale Konfliktprüfung, Änderungen inkl. Ablehnung durch die Engine, Journal, Prüf- und Exportsperre.
- `webapp/tests/ui_test.py` (Headless Chrome, Pyodide lokal bereitgestellt): siehe `reports/ui_test.log` / `ui_results.json`. Kernaussage: Die im Browser berechneten sieben Kennzahlen stimmen exakt mit der nativen Engine auf denselben Daten überein (Status optimal). Geprüft wurden u. a. Freigabesperre ohne Bestätigung, Tagesauswahl fest/nie, PDF-Export, Varianten, globale Konfliktprüfung, Journal, Ablehnung „Keine Fahrt trotz Aufsicht“, Anwenden geänderter Pläne, Projekt speichern/laden mit Neu-Audit, Ablehnung manipulierter Projektdateien, Terminprüfung aus Entwurf, Telefon-Layout ohne Überlauf, keine Konsolenfehler.
- Upload: synthetische Untis-PDFs (8 Kürzel, einzeln + ZIP + Duplikat, `webapp/tests/make_untis_fixtures.py`) werden im Browser eingelesen; Kürzel- und Terminzahl identisch mit nativem `intake.batch`; Bridge-Test vergleicht den kompletten Entwurf mit der nativen Ausführung (identisch) und prüft eine defekte Datei. UI-Test gesamt (V1.6.2): 49/49 bestanden, inkl. gedrosseltem Netz (6 MB/s und 200 KB/s): Ladebalken mit MB-Angaben, Fortschritt „Plan x von n“, Abbrechen mit Neustart des Rechenkerns. `webapp/tests/cache_test.py`: mit normalem Browserprofil wird jede große Datei genau einmal geladen, nach Neuladen nichts erneut. Messung im Browser: Parser ca. 20 ms je Plan; Ladezeit dominiert (Laufzeit 11,6 MB, SciPy/NumPy/Pillow ca. 20 MB, PyMuPDF 16,8 MB).
- V1.6.3 im nachgebauten Claude-Viewer (artifact-emulator, Stand 22.12.2026): Engine startet aus den Artefakt-Dateien in 6 s, Upload (ZIP + PDF, 6 Pläne) 0,9 s, Plan optimal mit bestandenem Audit. UI-Test 49/49, Cache-Test bestanden.
- V1.7.0 (Engine V1.5.6): Regression 20/20 (inkl. test_changes_priority.py), Bridge-Tests mit Schulprofil-Regeln, UI-Test 54/54 (Browser-Kennzahlen = native Engine mit changes_priority), Cache-Test, nachgebauter Viewer: Start 6 s, Upload, optimaler Plan.
- V1.6.4: Prüfhilfe gegen Vorgaben der Testpläne (Frühaufsicht/Bus/Jg 10/ohne WA-WB) in `test_bridge.py`; Engine-Ergebnis ohne Ergänzungen identisch mit nativem Lauf. UI-Test 50/50; im nachgebauten Viewer Upload → Prüfung → optimaler Plan.
- Artefakt-Viewer (früher): Seite und Rechen-Worker starten unter der Sicherheitsrichtlinie des Viewers. Das Laden von Pyodide vom CDN konnte in dieser Arbeitsumgebung nicht geprüft werden, weil deren Netzwerk cdn.jsdelivr.net sperrt.

## Claude-Plugin
`tests/plugin_check.py` (Strukturprüfung nach der offiziellen Manifest-Referenz): keine Fehler; Hinweis: `CLAUDE.md` im Plugin-Root wird von Claude Code nicht als Kontext geladen (Entwicklungsdatei, bewusst belassen). Das maßgebliche `claude plugin validate` und eine Installation auf einem echten Claude-Host wurden in dieser Sitzung nicht ausgeführt.

## Nicht nachgewiesen / offen
- Reale kontrollierte Importprüfung mit echten Untis-PDFs (benötigt Originale mit Berechtigung).
- `claude plugin validate`, Installation in Claude.ai/Cowork und Claude Code.
- Laden der Web-App im echten Artefakt-Viewer mit Pyodide vom CDN (Seite veröffentlicht, privat).
- Upload mit echten Untis-PDFs (bisher nur synthetische Vorlagen im unterstützten Layout).
- V1.5.7 liegt nicht vor.
