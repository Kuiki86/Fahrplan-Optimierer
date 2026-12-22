import tempfile,zipfile
from pathlib import Path
from intake import batch
from engine import parse,solve

def run():
 with tempfile.TemporaryDirectory() as td:
  p=Path(td); a=p/'a.pdf'; b=p/'b.pdf'; a.write_bytes(b'A'); b.write_bytes(b'B')
  def fake(f): return {'rows':[dict(code=f.read_bytes().decode(),week='A',day=0)],'issues':[]}
  assert len(batch([a,b],fake)['rows'])==2
  assert batch([a,a],fake)['issues'][0]['type']=='duplicate_pdf'
  z=p/'test.zip'
  with zipfile.ZipFile(z,'w') as f: f.write(a,'../a.pdf'); f.write(b,'b.pdf')
  assert len(batch([z],fake)['rows'])==2
  assert batch([a],parse)['issues'][0]['type']=='unsupported_or_invalid_pdf'
  assert batch([z],fake)['reviewed'] is False
  try: solve(batch([z],fake))
  except ValueError: pass
  else: raise AssertionError('review gate')
 print('PASS: batch, duplicate, ZIP, invalid PDF, review gate')
if __name__=='__main__': run()
