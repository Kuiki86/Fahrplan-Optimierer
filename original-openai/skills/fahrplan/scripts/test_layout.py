import fitz,tempfile
from pathlib import Path
from engine import parse,solve
from intake import batch
from review import finalize

def fixture(path,scale=1):
 d=fitz.open(); p=d.new_page(width=700*scale,height=500*scale)
 def text(x,y,s): p.insert_text((x*scale,y*scale),s,fontsize=8*scale)
 def box(x,y,w,h,s,color):
  p.draw_rect(fitz.Rect(x*scale,y*scale,(x+w)*scale,(y+h)*scale),fill=color)
  text(x+3,y+12,s)
 text(20,40,'ABC')
 for i,name in enumerate(['Montag','Dienstag','Mittwoch','Donnerstag','Freitag']):
  text(100+i*100-len(name)*2,65,name)
 for i in range(6):
  y=90+i*40; text(20,y,str(i+1)); text(35,y,f'{8+i}:00'); text(35,y+9,f'{8+i}:45')
 box(51,78,48,35,'WA C101',(1,1,0)); box(101,78,48,35,'WB B101',(1,1,1))
 box(151,118,98,75,'B101',(1,1,1)); box(251,78,98,35,'WA WB C101',(1,1,0))
 text(105,350,'Bus'); d.save(path);d.close()
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'test.pdf'; fixture(p); r=parse(p); 
 rows={(x['week'],x['day']):x for x in r['rows']}
 assert rows['A',0]['building']=='C' and rows['B',0]['building']=='B'
 assert rows['A',1]['start']=='9:00' and rows['A',1]['end']=='10:45'
 assert any(i['label']=='Mehrdeutige Woche' for i in r['issues'])
 assert any(i['label']=='Bus' for i in r['issues'])
 assert ('A',2) not in rows and ('B',2) not in rows
 try: solve(r)
 except ValueError: pass
 else: raise AssertionError('unsafe release')
print('PASS: split WA/WB, white field, double lesson, ambiguous marker, review gate')
