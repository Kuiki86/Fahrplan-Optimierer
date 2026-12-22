# Fahrplan-Optimierer – Claude-Entwicklungsübergabe
Stand: 14.12.2026 (Paket V1.6.0). Gesicherte Basis: Original-Plugin V1.5.5 vom 04.12.2026, Engine unverändert. Eine neuere Entwicklungs-ZIP V1.5.7 ist im Projekt Fahrpläne verzeichnet, konnte aber in dieser Sitzung nicht kopiert werden. Nicht als enthalten behandeln.

## Arbeitsauftrag
Lies README.md, skills/fahrplan/SKILL.md, skills/fahrplan/REFERENCE_ORIGINAL.md und die Skripte vollständig. Der Arbeitsquellcode liegt unter skills/fahrplan/scripts/. original-openai/ enthält eine unveränderte Referenz aller 39 Originaldateien. Ändere ausschließlich die Arbeitskopie; die Originalreferenz bleibt unverändert. Die Claude-Plugin-Struktur ist vorbereitet, jedoch noch nicht auf einem echten Claude-Host installiert oder getestet.

## Fachliche Anforderungen
- Untis-PDFs und ZIP-Sammlungen einlesen, A/B-Wochen sowie Pflichttermine und Aufsichten sorgfältig prüfen; keine automatische Freigabe ungeprüfter Daten.
- Standardziel zwei Fahrtage pro Person und Woche; getrennte Hin-/Rückfahrt; Fahrer fährt sein Fahrzeug selbst hin und zurück. Keine zusätzliche Wartezeit, vollständige Zuordnung, keine stillen Regelverletzungen.
- C-Gebäude bei Hinfahrt bevorzugt getrennt (V1.5.5: weiches Kriterium); bei Rückfahrt gemischt möglich. Falls strikt getrennte Hinfahrten gewünscht werden, als eigene genehmigungspflichtige Regeländerung behandeln, nicht unbemerkt implementieren.
- Fahrzeugkapazität 4 einschließlich Fahrer, individuelle 3/5; Fahrerwünsche, feste/ausgeschlossene Tage, Aufsichten und Gebäudewechsel erhalten.
- Export getrennt nach Hin-/Rückfahrt, A/B, Fahrer fett, C unterstrichen, Aufsichten blau; unabhängiges Audit ist Pflicht.
- Änderungsjournal: feste/flexible, dauerhafte/beide Wochen/einmalige Wünsche, portable JSON-Speicherung, Original unverändert; Reparatur-Solver und begrenzte gemeinsame Wunschsuche erhalten.
- Keine realen Namen oder Originalstundenpläne in Plugin-Dateien. Keine öffentliche Veröffentlichung ohne Freigabe.

## Nächste Schritte
1. Prüfe Integrität mit `python verify_original.py` und führe `python skills/fahrplan/run_tests.py --jobs 1 --report reports/regression.json` aus. Fehlende Original-PDF für test_review.py separat und nur mit Berechtigung bereitstellen. Testskripte sind Programme, keine pytest-Funktionen; portable Testausführung berücksichtigt historische Ausgabeorte.
2. Teste Manifest und Skill auf dem echten Zielhost (Claude.ai/Cowork oder Claude Code). Prüfe Python- und Bibliotheksverfügbarkeit. Falls nicht verfügbar, unterstützte Laufzeit wählen; keine Solverergebnisse vortäuschen.
3. Entwickle eine interaktive Oberfläche mit Auswahl pro Tag für Hin-/Rückfahrt, 3/4/5-Platz-Kapazitäten, A/B, Aufsicht und Änderungspriorität. Benutze die vorhandene Python-Engine als einzige Berechnungsquelle. Formulare oder Tabellen als Host-Alternative. Keine Fachlogik in einer GUI duplizieren.
4. Führe vollständige Regressionen, reale kontrollierte Importprüfung, 30-Personen-Stresstests und UI-Tests durch. Dokumentiere nachweisliche Ergebnisse, Abweichungen und Entscheidungen. Bei vorliegender V1.5.7 zuerst Diff und Regression, dann neuere Änderungen übernehmen.
5. Erzeuge anschließend ein vollständiges versioniertes ZIP. Keine ungeprüfte Produktionsfreigabe.

## Erster Auftrag für Claude
Lies CLAUDE.md und das vollständige ZIP. Verwende die enthaltene Original-Engine V1.5.5 als Basis, prüfe die vorbereitete Claude-Plugin-Struktur, führe die Regressionen aus und entwickle insbesondere die interaktive Bedienoberfläche weiter. Erhalte sämtliche bestehende Fachlogik und das Audit. Dokumentiere Entscheidungen sowie offene Punkte. Erfinde keine Testergebnisse und veröffentliche nichts ohne Freigabe.

## Stand V1.6.0 (14.12.2026)
Erledigt: vollständige Regression 19/19 (test_review.py ohne Original-PDF übersprungen), 30-Personen-Stresstest 3/3 optimal, Strukturprüfung des Plugins, Web-Oberfläche `webapp/` (Pyodide, unveränderte Engine mit Prüfsummenkontrolle, Bridge ohne Fachlogik) mit nativen Bridge-Tests und Browser-End-to-End-Test. Details und Grenzen: `reports/TESTSTATUS.md`.

Entscheidungen: Web-App statt lokalem Server, weil sie als Claude-Artefakt und als statische Seite (GitHub) laufen soll. PDF/ZIP-Upload im Browser über die unveränderten intake.batch/engine.parse (PyMuPDF 1.26.3 aus Pyodide 0.29.5); Ergebnis identisch mit nativer Ausführung auf synthetischen Untis-PDFs. Prüfpunkte werden als Auswahlkarten entschieden; die Entscheidungstexte gehen als begründete decisions an review.finalize, die Bestätigung bleibt Pflicht. Keine automatische Speicherung im Browser; Projekt- und Journaldateien werden heruntergeladen. ReportLab wird als reine Python-Quelle gebündelt, weil das Artefakt kein PyPI erreicht.

V1.6.2 (22.12.2026): Upload-Fortschritt (Ladebalken mit MB, Schritte, Datei x von n, Laufzeit, Hinweis nach 45 s ohne Rückmeldung, Abbrechen mit Worker-Neustart); PDF-Leser wird nach dem Start im Hintergrund vorgeladen; Fortschritt pro Datei über einen Wrapper um engine.parse, der intake.batch übergeben wird (Engine unverändert). Ursache der Wartezeit war der Download (~46 MB beim ersten Besuch), nicht das Einlesen (~20 ms/Plan im Browser).

V1.6.3 (22.12.2026): Start hing im echten Viewer beim Laden von Pyodide vom CDN (Rückmeldung der Nutzerin/des Nutzers: >5 min ohne Fortschritt). Lösung: Pyodide-Laufzeit und Pakete als eigene Artefakt-Dateien (`build.py --pyodide-dir`), CDN nur Ersatz; Archive als *.wasm benannt (Viewer liefert .zip/.whl/.bin/.dat nicht aus, HTTP 415), fetch-Umleitung im Worker. Zusätzlich Hängen-Erkennung nach 60 s mit Neustart-Knopf und Anzeige der Quelle.

V1.6.4 (22.12.2026): Prüfhilfe `webapp/assist.py` nach Vorgaben der Nutzerin/des Nutzers (Frühaufsicht vor 1. Stunde, Bus nach letzter Stunde, Rest nicht relevant, ohne WA/WB = jede Woche, Fahrzeit bleibt). Befund Engine-Parser: Suche nach Vermerken ist groß/klein-sensitiv („BUS C“, „Jg 10“ ohne Punkt werden nicht gemeldet) und schmale Kästen ohne WA/WB werden als „Mehrdeutige Woche“ verworfen – in der Prüfhilfe ausgeglichen, Engine unverändert; Kandidat für eine spätere Engine-Version mit Regression. Ursache „Terminüberschneidung“ beim echten Import: überlappende Termine derselben Person → werden in der Oberfläche zusammengefasst. Offene Frage an Nutzerin/Nutzer: Frühaufsicht bei späterem Unterrichtsbeginn; verlängert Busaufsicht die Rückfahrtzeit?

V1.7.0 / Engine V1.5.6 (22.12.2026, Freigabe Nutzerin/Nutzer): Gebäudewechsel-Vorrang direkt nach Fahrtag-Ziel (Option changes_priority, Standard in der App an); Schulprofil IGS Friesland Nord (A und B liegen zusammen = Standort B; C getrennt; Raum vor Fach vor Jahrgang; KU/MU = B, SP = A, PH/CH/BI = B nur Jg. 5–9; Jg. 5–7 = A, 8–9 = B, 10–13 = C). Befunde: Parser wertet gelbe Kästen pauschal als C (bei IGS Fachfarbe Mathe) – Profil korrigiert das; duty_first wirkt nur im Reparaturmodus. Mehr als zwei getrennte Standorte erfordern eine weitere Engine-Erweiterung. Gebäudewechsel-Vorrang kostet messbar gemischte Hin-Mitfahrer (Test: 2 → 13 bei 10 Personen).

V1.7.1 (22.12.2026): Antworten der Nutzerin/des Nutzers umgesetzt – Frühaufsicht bei späterem Unterrichtsbeginn = Ankunft zur 1. Stunde; Busaufsicht verlängert die Rückfahrt um 40 min (Profilfeld bus_duty_minutes); PH/CH/BI ab Jg. 10 ausdrücklich C (vorher schon über Jahrgangsregel). UI-Test 54/54, keine offenen Prüfpunkte mehr bei den Testplänen.

V1.7.2 (22.12.2026): Repository https://github.com/Kuiki86/Fahrplan-Optimierer (öffentlich, AGPL-3.0 wegen PyMuPDF; Entscheidung der Nutzerin/des Nutzers). Web-App in `docs/` für GitHub Pages (Branch main, Ordner /docs); Pages muss in den Repo-Einstellungen eingeschaltet werden (über die Sitzung nicht erlaubt). Datenschutz: keine fremden Server mehr (Schriften selbst gehostet statt Google Fonts, CDN-Ersatzquelle entfernt), UI-Test prüft das (55/55). Fußzeile mit Quellcode-Link (AGPL § 13), THIRD_PARTY_NOTICES.md und licenses/.

Offen: `claude plugin validate` und Host-Installation; Start im echten Artefakt-Viewer mit Pyodide vom CDN bestätigen; reale kontrollierte Importprüfung; Git-Repository/GitHub Pages nach Freigabe (öffentlich nur nach Zustimmung); bei Vorliegen V1.5.7 zuerst Diff und Regression.
