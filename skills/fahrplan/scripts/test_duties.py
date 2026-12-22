from engine import solve
from oracle import exhaustive
from export_pdf import export
import fitz
rows=[dict(code=f'T{i}',week='A',day=0,start='07:45',end='13:10',building='B',changes=0,early_duty=i<2,bus_duty=i==0) for i in range(5)]
data=dict(rows=rows,reviewed=True,issues=[],driver_preferences={f'T{i}':dict(can_drive=i in (0,2),target=1) for i in range(5)})
r=solve(data); assert r['scores']==exhaustive(data); assert r['scores'][6]==0; assert sum(t['direction']=='ab' and t['driver'][0]=='T0' for t in r['trips'])==1
export(data,r,'/mnt/data/Fahrplan_Aufsicht_Beispiel.pdf')
with fitz.open('/mnt/data/Fahrplan_Aufsicht_Beispiel.pdf') as doc:
 for p in doc:
  spans=[s for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']]
  assert any(s['color']==0x164EAD and 'Auto' in s['text'] for s in spans)
print('PASS duty grouping, solo bus, oracle, PDF blue')
