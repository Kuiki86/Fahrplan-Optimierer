"""Prüfhilfe für den Import (Web-Oberfläche).

Liest aus derselben PDF-Seite, die engine.parse gelesen hat, die Lage von Vermerken und
schmalen Kästen und schlägt für Prüfpunkte eine Entscheidung vor. Die Engine bleibt
unverändert: Vorschläge werden als begründete Entscheidungen an review.finalize übergeben,
die Sichtprüfung bleibt Pflicht, und jede Entscheidung ist in der Oberfläche änderbar.

Regeln (Vorgaben der Schule, 22.12.2026):
- Vermerk vor der 1. Stunde (z. B. GebA, GebB, GebC) = Frühaufsicht. Beginnt der Unterricht
  mit der 1. Stunde, bleibt die Fahrzeit gleich (der erste Termin wird als Frühaufsicht markiert);
  beginnt er später, kommt die Person zur 1. Stunde (Ankunft früher).
- Busvermerk nach der letzten Stunde = Busaufsicht; die Rückfahrt verschiebt sich um die im
  Schulprofil festgelegte Dauer (IGS Friesland Nord: 40 Minuten, ohne Profil 0).
- Vermerke während des Unterrichtstags (z. B. Jg 10, GebA in einer Pause) sind nicht fahrtrelevant.
- Kasten ohne WA/WB gilt jede Woche, auch wenn er schmal ist.

Schulprofil (optional, Freigabe 22.12.2026): ordnet jedem Kasten ein Gebäude zu – Raum vor
Fach vor Jahrgang – und über das Profil einen Standort (B oder C, die zwei Standorte der Engine).
Gelbe Kästen gelten nur als C, wenn das Profil es so festlegt (bei der IGS Friesland Nord ist Gelb
eine Fachfarbe). Ohne Profil bleibt die Gebäudeangabe der Engine unverändert.

Geometrie und Gebäuderegel sind bewusst identisch zu engine.parse geschrieben.
"""
import re

DAYS = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag']
ENGINE_LABEL = re.compile(r'Hof|Geb|HuT|Jg\.|Bus|Aufsicht')          # wie engine.parse
ANY_LABEL = re.compile(r'hof|geb|hut|jg|bus|aufsicht', re.I)          # auch BUS C, Jg 10
BUS = re.compile(r'bus', re.I)
YEAR = re.compile(r'\*?(\d{1,2})\.\d*\.?')
QYEAR = re.compile(r'\*?Q([12])\.?')
SUBJECT = re.compile(r'[A-ZÄÖÜ]{2,3}')


def check_profile(profile):
    """Raise ValueError (German) if a school profile is not usable."""
    if not isinstance(profile, dict) or profile.get('schema') != 'fahrplan-schulprofil/1':
        raise ValueError('Kein Schulprofil (schema fahrplan-schulprofil/1)')
    b = profile.get('buildings')
    if not isinstance(b, dict) or not b or any(not re.fullmatch(r'[A-Za-z0-9]{1,6}', k) or v not in ('B', 'C') for k, v in b.items()):
        raise ValueError('Gebäude: Name 1–6 Zeichen, Standort 1 oder 2')
    for r in profile.get('rooms', []):
        try:
            re.compile(r['pattern'])
        except Exception:
            raise ValueError('Ungültiges Raummuster: ' + str(r.get('pattern')))
        if r.get('building') not in b:
            raise ValueError('Raumregel nennt unbekanntes Gebäude: ' + str(r.get('building')))
    for r in profile.get('subjects', []):
        if not SUBJECT.fullmatch(str(r.get('subject', ''))) or r.get('building') not in b:
            raise ValueError('Fachregel ungültig: ' + str(r.get('subject')))
        if ('from' in r) != ('to' in r) or ('from' in r and not (type(r['from']) is int and type(r['to']) is int and 5 <= r['from'] <= r['to'] <= 13)):
            raise ValueError('Fachregel ' + r['subject'] + ': Jahrgang von–bis 5–13')
    m = profile.get('bus_duty_minutes', 0)
    if type(m) is not int or not 0 <= m <= 120:
        raise ValueError('Busaufsicht: Dauer 0–120 Minuten')
    for r in profile.get('years', []):
        if not (type(r.get('from')) is int and type(r.get('to')) is int and 5 <= r['from'] <= r['to'] <= 13) or r.get('building') not in b:
            raise ValueError('Jahrgangsregel ungültig')
    return True


def year_of(tokens):
    for t in tokens:
        m = YEAR.fullmatch(t)
        if m and 5 <= int(m.group(1)) <= 13:
            return int(m.group(1))
        m = QYEAR.fullmatch(t)
        if m:
            return 11 + int(m.group(1))   # Q1 = 12, Q2 = 13
    return None


def classify(tokens, fill, profile):
    """Gebäude (Profilname) und Begründung: Raum vor Fach vor Jahrgang; sonst (None, None)."""
    for t in tokens:
        for r in profile.get('rooms', []):
            if re.fullmatch(r['pattern'], t):
                return r['building'], f'Raum {t}'
    y = year_of(tokens)
    subjects = {t for t in tokens if SUBJECT.fullmatch(t)}
    for r in profile.get('subjects', []):
        if r['subject'] in subjects and ('from' not in r or (y is not None and r['from'] <= y <= r['to'])):
            return r['building'], f'Fach {r["subject"]}' + (f', Jahrgang {y}' if y else '')
    if y is not None:
        for r in profile.get('years', []):
            if r['from'] <= y <= r['to']:
                return r['building'], f'Jahrgang {y}'
    if profile.get('yellow_is_c') and fill and fill[0] > .9 and fill[1] > .9 and fill[2] < .85:
        return next((k for k, v in profile['buildings'].items() if v == 'C'), None), 'gelber Kasten'
    return None, None


def _building(fill, tokens):  # identisch zu engine.parse
    if (fill[0] > .9 and fill[1] > .9 and fill[2] < .85) or any(re.fullmatch(r'C\d+|Con\d+', t) for t in tokens):
        return 'C'
    if any(re.fullmatch(r'[AB]\d+', t) for t in tokens):
        return 'B'
    return '?'


def page_geometry(path):
    import fitz
    pages = []
    with fitz.open(path) as doc:
        for p in doc:
            words = p.get_text('words')
            try:
                headers = [next(w for w in words if w[4] == d) for d in DAYS]
            except StopIteration:
                continue
            xs = [(w[0] + w[2]) / 2 for w in headers]; step = (xs[-1] - xs[0]) / 4
            left = xs[0] - step / 2; top = headers[0][1]
            code = next((w[4] for w in sorted(words, key=lambda w: w[0])
                         if top - 30 < w[1] < top - 10 and w[0] < left and re.fullmatch('[A-Z]{2,6}', w[4])), None)
            rows = {}
            for w in words:
                if w[0] < left and w[1] > top and re.fullmatch(r'\d{1,2}', w[4]):
                    times = sorted([t for t in words if t[0] < left and abs(t[1] - w[1]) < 12
                                    and re.fullmatch(r'\d{1,2}:\d{2}', t[4])], key=lambda t: t[1])
                    if len(times) == 2:
                        rows[int(w[4])] = dict(top=w[1], y=w[1] + 6, start=times[0][4], end=times[1][4])
            boxes = []
            for d in p.get_drawings():
                r = d['rect']; f = d['fill']
                if not f:
                    continue
                day = min(range(5), key=lambda i: abs(xs[i] - (r.x0 + r.x1) / 2))
                if not .35 * step < r.width < 1.1 * step or abs((r.x0 + r.x1) / 2 - xs[day]) + r.width / 2 > step * .53 or r.y0 < top + 10:
                    continue
                slots = tuple(n for n, s in sorted(rows.items()) if r.y0 < s['y'] < r.y1)
                tokens = [w[4] for w in words if r.x0 < (w[0] + w[2]) / 2 < r.x1 and r.y0 < (w[1] + w[3]) / 2 < r.y1]
                if slots and tokens:
                    boxes.append(dict(day=day, rect=tuple(r), slots=slots, tokens=tokens,
                                      narrow=r.width < .8 * step, markers=set(tokens) & {'WA', 'WB'},
                                      building=_building(f, tokens), fill=tuple(f)))
            labels = []
            for w in words:
                if left < w[0] < xs[-1] + step / 2 and top < w[1] < p.rect.height and ANY_LABEL.search(w[4]):
                    cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
                    inside = any(b['rect'][0] < w[0] and w[2] < b['rect'][2] and b['rect'][1] + 2 < w[1] and w[3] < b['rect'][3] - 2 for b in boxes)
                    nxt = sorted([v for v in words if abs(v[1] - w[1]) < 2 and 0 <= v[0] - w[2] < 25 and len(v[4]) <= 3], key=lambda v: v[0])
                    labels.append(dict(day=min(range(5), key=lambda i: abs(xs[i] - cx)), label=w[4],
                                       text=w[4] + (' ' + nxt[0][4] if nxt else ''), y=round(w[1], 1),
                                       engine=bool(ENGINE_LABEL.search(w[4])), inside=inside))
            pages.append(dict(code=code, rows=rows, boxes=boxes, labels=labels))
    return pages


def _duty_suggestion(label_y, text, day_slots, rows):
    if not rows:
        return None
    first_row = min(rows)
    if not day_slots:
        return dict(choice='none', reason='an diesem Tag kein Unterricht')
    f, l = min(day_slots), max(day_slots)
    if label_y < rows[first_row]['top'] - 1:
        if f == first_row:
            return dict(choice='early', reason=f'vor der {first_row}. Stunde, Unterricht ab der {first_row}. Stunde – Frühaufsicht, Fahrzeit bleibt')
        return dict(choice='early_arrive', first_slot=f,
                    reason=f'vor der {first_row}. Stunde, Unterricht erst ab der {f}. Stunde – Frühaufsicht, Ankunft zur {first_row}. Stunde')
    if BUS.search(text) and l in rows and label_y > rows[l]['top']:
        return dict(choice='bus', reason=f'Bus nach der letzten Stunde ({l}.) – Busaufsicht')
    if BUS.search(text) and label_y < rows.get(f, rows[first_row])['top']:
        return dict(choice=None, reason='Busvermerk vor dem ersten Unterricht – bitte entscheiden')
    return dict(choice='none', reason='während des Unterrichtstags – nicht fahrtrelevant')


def _apply_profile(page, parsed, profile, stats):
    code = page['code']
    for box in page['boxes']:
        if box['narrow'] and not box['markers']:
            continue   # handled as "jede Woche" suggestion
        week = 'A' if box['markers'] == {'WA'} else 'B' if box['markers'] == {'WB'} else 'AB'
        name, why = classify(box['tokens'], box['fill'], profile)
        loc = profile['buildings'].get(name) if name else None
        for r in parsed['rows']:
            if r['code'] != code or r['day'] != box['day']:
                continue
            for e in r['events']:
                if e['week'] == week and tuple(e['slots']) == box['slots'] and not e.get('_profiled'):
                    e['_profiled'] = True
                    if loc:
                        if e['building'] != loc:
                            stats['reassigned'] += 1
                        e['building'] = loc; e['building_reason'] = why
                    elif e['building'] != '?' and not any(re.fullmatch(r'[ABC]\d+|Con\d+', t) for t in box['tokens']):
                        e['building'] = '?'   # nur Farbe sprach für ein Gebäude
                        stats['unknown'] += 1
                        issue = dict(code=code, day=box['day'], label='Unbekanntes Gebäude', slots=box['slots'], detected_by='Schulprofil')
                        if issue not in parsed['issues']:
                            parsed['issues'].append(issue)
    for r in parsed['rows']:
        if r['code'] == code:
            for e in r['events']:
                e.pop('_profiled', None)
            es = r['events']
            r['building'], r['end_building'] = es[0]['building'], es[-1]['building']
            r['changes'] = sum(a['building'] != b['building'] for a, b in zip(es, es[1:]) if '?' not in (a['building'], b['building']))


def supplement(path, parsed, profile=None, stats=None):
    """Annotate parser issues with suggestions (key 'auto') and add duty labels the parser's
    case-sensitive search misses (key 'detected_by'). With a school profile, buildings are
    assigned by room, subject and year (see module doc)."""
    stats = stats if stats is not None else dict(reassigned=0, unknown=0)
    pages = page_geometry(path)
    if profile:
        for page in pages:
            if page['code'] in {r['code'] for r in parsed['rows']}:
                _apply_profile(page, parsed, profile, stats)
    codes = {r['code'] for r in parsed['rows']}
    slots = {}
    for r in parsed['rows']:
        for e in r['events']:
            slots.setdefault((r['code'], r['day']), set()).update(e['slots'])
    for page in pages:
        code = page['code']
        if code not in codes:
            continue
        rows = page['rows']
        for lab in page['labels']:
            if lab['engine'] or lab['inside']:
                continue
            issue = dict(code=code, day=lab['day'], label=lab['text'], y=lab['y'], detected_by='Prüfhilfe')
            if issue not in parsed['issues']:
                parsed['issues'].append(issue)
        texts = {(l['day'], l['label'], l['y']): l['text'] for l in page['labels']}
        for issue in parsed['issues']:
            if issue.get('code') != code or 'auto' in issue:
                continue
            if 'y' in issue:
                text = texts.get((issue['day'], issue['label'], issue['y']), issue['label'])
                s = _duty_suggestion(issue['y'], text, slots.get((code, issue['day']), set()), rows)
                if s:
                    issue['auto'] = dict(s, text=text)
            elif issue.get('label') == 'Unbekanntes Gebäude':
                evs = [e for r in parsed['rows'] if r['code'] == code and r['day'] == issue['day'] for e in r['events'] if tuple(e['slots']) == tuple(issue['slots'])]
                if evs and all(e['building'] in ('B', 'C') for e in evs) and len({e['building'] for e in evs}) == 1:
                    issue['auto'] = dict(choice=evs[0]['building'], reason='Schulprofil: ' + str(evs[0].get('building_reason', '')))
            elif issue.get('label') == 'Mehrdeutige Woche':
                box = next((b for b in page['boxes'] if b['day'] == issue['day'] and b['slots'] == tuple(issue['slots'])
                            and b['narrow'] and not b['markers']), None)
                building = box['building'] if box else '?'
                if box and profile:
                    name, why = classify(box['tokens'], box['fill'], profile)
                    building = profile['buildings'].get(name, '?') if name else '?'
                if box and building != '?':
                    s, e = rows[box['slots'][0]]['start'], rows[box['slots'][-1]]['end']
                    issue['auto'] = dict(choice='AB', building=building, start=s, end=e,
                                         reason=f'kein WA/WB im Kasten – gilt jede Woche ({s}–{e}, Standort {"1" if building == "B" else "2"})')
    return parsed
