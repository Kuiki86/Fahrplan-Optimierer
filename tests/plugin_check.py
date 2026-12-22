#!/usr/bin/env python3
"""Structural check of the Claude plugin layout against the documented rules
(code.claude.com/docs/en/plugins-reference, read 14.12.2026).
Not a substitute for `claude plugin validate`, which is authoritative.
"""
import json, re, sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
errors, warnings = [], []
m = json.loads((root / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))
name = m.get('name', '')
if not name or not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', name): errors.append('name fehlt oder nicht kebab-case')
if re.match(r'(claude|anthropic|anthropics|cc-plugin)-', name): errors.append('reservierter Namenspräfix')
for k in ('version', 'description'):
    if not m.get(k): warnings.append(f'{k} fehlt')
if not isinstance(m.get('author'), dict) or not m['author'].get('name'): warnings.append('author.name fehlt')
known = {'$schema','name','displayName','version','description','author','homepage','repository','license','keywords','metadata','icon',
         'documentationUrl','supportUrl','privacyPolicyUrl','termsOfServiceUrl','defaultEnabled','engines','dependencies','network','userConfig',
         'types','channels','skills','commands','agents','hooks','mcpServers','lspServers','outputStyles','workflows','experimental'}
for k in set(m) - known: warnings.append(f'unbekanntes Feld {k} (wird entfernt)')
if list(root.glob('.claude-plugin/*')) != [root / '.claude-plugin/plugin.json']: warnings.append('weitere Dateien in .claude-plugin/')
if (root / 'bin').exists(): errors.append('bin/ verhindert Installation in claude.ai/Cowork')
if (root / 'CLAUDE.md').exists(): warnings.append('CLAUDE.md im Plugin-Root wird nicht als Kontext geladen (Entwicklungsdatei)')
skills = sorted((root / 'skills').glob('*/SKILL.md'))
if not skills: errors.append('kein Skill unter skills/<name>/SKILL.md')
for s in skills:
    t = s.read_text(encoding='utf-8')
    fm = re.match(r'---\n(.*?)\n---\n', t, re.S)
    if not fm: errors.append(f'{s}: Frontmatter fehlt'); continue
    meta = dict(line.split(':', 1) for line in fm.group(1).splitlines() if ':' in line)
    if meta.get('name', '').strip() != s.parent.name: warnings.append(f'{s}: name weicht vom Ordnernamen ab')
    d = meta.get('description', '').strip()
    if not d: errors.append(f'{s}: description fehlt')
    if len(d) > 1024: errors.append(f'{s}: description über 1024 Zeichen')
print(json.dumps(dict(plugin=name, version=m.get('version'), skills=[str(s.relative_to(root)) for s in skills],
                      errors=errors, warnings=warnings), ensure_ascii=False, indent=1))
sys.exit(1 if errors else 0)
