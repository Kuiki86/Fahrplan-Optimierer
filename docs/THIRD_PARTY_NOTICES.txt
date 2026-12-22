# Drittanbieter-Komponenten

Der Fahrplan-Optimierer steht unter der **GNU Affero General Public License v3.0** (siehe `LICENSE`).
Die Web-App liefert die folgenden Komponenten unverändert mit (Ordner `webapp/dist/` bzw. `docs/`).
Die vollständigen Lizenztexte liegen in `licenses/`.

| Komponente | Version | Lizenz | Wo | Lizenztext |
|---|---|---|---|---|
| Pyodide (Python-Laufzeit für den Browser) | 0.29.5 | MPL-2.0 | `pyodide/pyodide.js`, `pyodide.asm.*` | `licenses/Pyodide-MPL-2.0.txt` |
| CPython-Standardbibliothek (in Pyodide) | 3.13.2 | PSF License | `pyodide/python_stdlib.zip.wasm` | https://docs.python.org/3/license.html |
| NumPy | 2.2.5 | BSD-3-Clause | `pyodide/numpy-*.whl.wasm` | `licenses/NumPy-BSD-3-Clause.txt` |
| SciPy (inkl. HiGHS-MILP-Löser) | 1.14.1 | BSD-3-Clause (Bestandteile mit eigenen freien Lizenzen, siehe Wheel) | `pyodide/scipy-*.whl.wasm` | `licenses/SciPy-BSD-3-Clause.txt` |
| Pillow | 11.3.0 | MIT-CMU (HPND) | `pyodide/pillow-*.whl.wasm` | `licenses/Pillow-MIT-CMU.txt` |
| PyMuPDF (PDF-Leser) | 1.26.3 | GNU AGPL-3.0 (oder kommerzielle Artifex-Lizenz) | `pyodide/pymupdf-*.whl.wasm` | `licenses/PyMuPDF-AGPL-3.0-COPYING.txt`, `LICENSE` |
| ReportLab (PDF-Export) | 4.4.9 | BSD | `reportlab_bundle.json` | `licenses/ReportLab-BSD.txt` |
| Instrument Sans (Schrift) | Fontsource 5.3.1 | SIL OFL 1.1 | `fonts/instrument-sans-*.woff2` | `licenses/OFL-InstrumentSans.txt` |
| Sofia Sans Condensed (Schrift) | Fontsource 5.3.1 | SIL OFL 1.1 | `fonts/sofia-sans-condensed-*.woff2` | `licenses/OFL-SofiaSansCondensed.txt` |

Hinweise:
- Die Dateien `*.zip.wasm` und `*.whl.wasm` sind die unveränderten Originaldateien von Pyodide 0.29.5 (`*.zip`, `*.whl`), nur umbenannt, weil der Claude-Artefakt-Viewer keine Archivdateien ausliefert. Die SHA-256-Prüfsummen stehen in `pyodide/pyodide-lock.json`.
- Die Paketliste `pyodide/pyodide-lock.json` ist auf die vier genutzten Pakete gekürzt.
- Die Engine (`skills/fahrplan/scripts/`) ist eigener Code des Projekts; V1.5.6 weicht von V1.5.5 nur durch die Option `changes_priority` ab.
- Netzwerk-Klausel der AGPL (§ 13): Jede Bereitstellung der Web-App zeigt in der Fußzeile einen Link zum vollständigen Quellcode.
