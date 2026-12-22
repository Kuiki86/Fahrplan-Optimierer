"""Synthetic Untis-style vector PDFs (no real people or timetables) for import tests.

Layout follows the supported single-page Untis vector layout used by test_layout.py:
code above the grid, day headers, lesson number + start/end time per row, filled boxes
with room tokens, WA/WB markers, yellow boxes for C rooms, duty notes below the grid.

    python make_untis_fixtures.py OUTDIR  ->  writes single PDFs, a ZIP collection and a duplicate
"""
import random, sys, zipfile
from pathlib import Path
import fitz

ROWS = [(1, '07:45', '08:30'), (2, '08:30', '09:15'), (3, '09:35', '10:20'), (4, '10:20', '11:05'),
        (5, '11:25', '12:10'), (6, '12:10', '12:55'), (7, '13:10', '13:55'), (8, '13:55', '14:40')]
DAYS = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag']
X0, DX, Y0, DY = 100, 110, 90, 40


def page_for(code, seed, path, truth=None):
    """truth (list) receives the expected review decisions: (code, day, label text, choice)."""
    rng = random.Random(seed)
    d = fitz.open(); p = d.new_page(width=700, height=520)
    t = lambda x, y, s: p.insert_text((x, y), s, fontsize=8)
    t(20, 40, code)
    for i, name in enumerate(DAYS):
        t(X0 + i * DX - len(name) * 2, 65, name)
    for i, (n, a, b) in enumerate(ROWS):
        y = Y0 + i * DY; t(20, y, str(n)); t(35, y, a); t(35, y + 9, b)
    def box(day, first, last, label, yellow, part=None):
        cx = X0 + day * DX; w = DX - 4 if part is None else DX / 2 - 3
        x = cx - (DX - 4) / 2 if part != 'B' else cx + 1
        y0 = Y0 + (first - 1) * DY - 12; y1 = Y0 + (last - 1) * DY + 26
        p.draw_rect(fitz.Rect(x, y0, x + w, y1), fill=(1, 1, 0) if yellow else (1, 1, 1), color=(0, 0, 0), width=.3)
        p.insert_text((x + 3, y0 + 12), label, fontsize=7)
    truth = truth if truth is not None else []
    notes = []
    for day in range(5):
        if rng.random() < .12:
            continue  # free day
        start = rng.choice([1, 1, 2, 3]); end = rng.choice([5, 6, 7, 8])
        slot = start; split_done = False
        while slot <= end:
            length = min(rng.choice([1, 2, 2]), end - slot + 1)
            c = rng.random() < .3
            room = (f'C{rng.randint(101, 140)}' if c else f'B{rng.randint(101, 140)}')
            r = rng.random()
            if r < .12 and length == 1:  # A/B split lesson
                box(day, slot, slot, f'WA {room}', c, part='A')
                box(day, slot, slot, f'WB B{rng.randint(101,140)}', False, part='B')
            elif r < .2 and length == 1 and not split_done and slot not in (start, end):  # two half boxes, no WA/WB = every week
                box(day, slot, slot, room, c, part='A'); box(day, slot, slot, room, c, part='B'); split_done = True
            else:
                box(day, slot, slot + length - 1, room, c)
            slot += length
            if rng.random() < .15 and slot <= end:
                slot += 1  # free period
        x = X0 + day * DX - 12
        if rng.random() < .35:  # note above lesson 1
            lab = rng.choice(['GebA', 'GebB', 'GebC', 'C-HuT'])
            t(x, Y0 - 12, lab); truth.append((code, day, lab, 'early' if start == 1 else 'early_arrive'))
        if rng.random() < .3:  # bus after the last lesson (upper case, missed by the parser's search)
            t(x, Y0 + (end - 1) * DY + 34, 'BUS'); t(x + 20, Y0 + (end - 1) * DY + 34, 'C'); truth.append((code, day, 'BUS C', 'bus'))
        if rng.random() < .25 and start < 4 < end:  # year group duty in the 4/5 break
            t(x, Y0 + 3 * DY + 22, 'Jg'); t(x + 12, Y0 + 3 * DY + 22, '10'); truth.append((code, day, 'Jg 10', 'none'))
        if rng.random() < .2:
            notes.append((day, rng.choice(['HofAB', 'Bus', 'GebB'])))
    for day, label in notes:
        t(X0 + day * DX + 20, Y0 + 2 * DY + 4, label)  # inside the 2/3 break
        truth.append((code, day, label, 'none'))
    d.save(path); d.close()
    return truth


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    codes = ['KAM', 'LOR', 'MEI', 'NUS', 'OTT', 'PRA', 'QUE', 'RIB']
    truth = []
    for i, c in enumerate(codes):
        page_for(c, 1000 + i, out / f'Stundenplan_{c}.pdf', truth)
    (out / 'truth.json').write_text(__import__('json').dumps(truth))
    with zipfile.ZipFile(out / 'Sammlung.zip', 'w') as z:
        for c in codes[:5]:
            z.write(out / f'Stundenplan_{c}.pdf', f'Plaene/{c}.pdf')
    return out


if __name__ == '__main__':
    print(main(sys.argv[1]))
