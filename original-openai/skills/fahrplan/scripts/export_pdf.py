"""Audited PDF export, exact times rather than inferred lesson numbers."""
from collections import defaultdict
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from audit_engine import release
from duties import duty

def export(data,result,path):
    periods=data.get("period_times", {})
    report=release(data,result)
    rows={(r['code'],r['week'],r['day']):r for r in data['rows']}
    groups=defaultdict(list)
    for t in result['trips']:
        groups[t['direction'],tuple(t['driver'])].append(tuple(t['person']))
    nums={}
    for day in range(5):
        drivers=sorted({j[0] for d,j in groups if j[2]==day})
        nums.update({(day,c):i+1 for i,c in enumerate(drivers)})
    styles=getSampleStyleSheet(); cell=ParagraphStyle('cell',fontName='Helvetica',fontSize=9,leading=12,spaceAfter=3)
    story=[]
    for direction in ('hin','ab'):
        if story: story.append(PageBreak())
        story.append(Paragraph('Fahrplan – '+('Hinfahrten' if direction=='hin' else 'Rückfahrten'),styles['Heading2']))
        entries=defaultdict(dict)
        for (d,j),ps in groups.items():
            if d!=direction: continue
            parts=[]
            for p in sorted(ps,key=lambda p:(p!=j,p[0])):
                r=rows[p]; label=escape(p[0]); building=r['building'] if d=='hin' else r.get('end_building')
                if building=='C': label='<u>'+label+'</u>'
                if p==j: label='<b>'+label+'</b>'
                if duty(r,d): label+=' (Frühaufsicht)' if d=='hin' else ' (Bus)'
                elif d=='ab' and r.get('events'):
                    e=max(r['events'],key=lambda e:minutes(e['end'])); desc=' '.join(str(e.get(k,'')) for k in ('kind','type','label','text')).lower()
                    if 'bus' in desc: label+=' (Bus)'
                    elif 'aufsicht' in desc: label+=' (Aufsicht)'
                parts.append(label)
            time=rows[j]['start' if d=='hin' else 'end']; entries[j[2],minutes(time),nums[j[2],j[0]]][j[1]]= (parts,any(duty(rows[p],d) for p in ps))
        times=sorted({k[1] for k in entries}); table=[[Paragraph(x,cell) for x in ('Montag','Dienstag','Mittwoch','Donnerstag','Freitag')]]
        for time in times:
            cols=[]
            clock=f'{time//60:02d}:{time%60:02d}'
            period=periods.get(direction,{}).get(clock)
            heading=f'{period}. {direction.capitalize()}: ({clock})' if period is not None else f'{clock} Uhr'
            for day in range(5):
                lines=[]
                for (dd,tt,n),weeks in sorted(entries.items()):
                    if (dd,tt)!=(day,time): continue
                    if len(weeks)==2 and weeks['A']==weeks['B']:
                        parts,blue=weeks['A']; lines.append(Paragraph(paint(f'Auto {n}: '+', '.join(parts),blue),cell))
                    else:
                        for week,(parts,blue) in sorted(weeks.items()):
                            lines.append(Paragraph(paint(f'Auto {n} ({week}): '+', '.join(parts),blue),cell))
                cols.append([Paragraph('<b>'+heading+'</b>',cell)]+lines if lines else '')
            table.append(cols)
        t=Table(table,colWidths=[(landscape(A4)[0]-64)/5]*5,repeatRows=1,splitByRow=1,splitInRow=0)
        t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.45,colors.black),('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.whitesmoke)])); story.extend([t,Spacer(1,8),Paragraph('Fett: Fahrer · Unterstrichen: C-Gebäude · (A)/(B): nur diese Woche · ohne Marker: beide Wochen · Blau: Frühaufsicht (Hin) / Busaufsicht (Ab)',cell)])
    SimpleDocTemplate(str(path),pagesize=landscape(A4),leftMargin=32,rightMargin=32,topMargin=26,bottomMargin=26).build(story)
    return report

def paint(text,blue):
    return '<font color="#164EAD">'+text+'</font>' if blue else text

def minutes(t):
    h,m=map(int,t.split(':')); return h*60+m

if __name__=='__main__':
    import json,sys
    with open(sys.argv[1]) as f: data=json.load(f)
    with open(sys.argv[2]) as f: result=json.load(f)
    export(data,result,sys.argv[3])
