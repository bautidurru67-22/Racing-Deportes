from racing_engine.store import SQLiteStore,TABLES
from racing_engine.importer import import_snapshot
from racing_engine.events import make_event,clubs_from_events
from racing_engine.mapping import competition_row,club_id_for
from racing_engine.util import sha,now_iso
from racing_engine.adapters.registry import PENDING
import json,re,datetime,sys,pathlib,collections
def tennis(a):
    events,comps,rows={},{},[]
    for z in a['zones']+a['teams']:
        c=competition_row('Tenis '+('femenino' if 'Damas' in z['title'] else 'masculino'),z['title'],'2026',z['url'])
        c['provider']='aat'
        cid=c['competition_id']
        comps.setdefault(cid,c)
        for i,row in enumerate(z.get('standings',[]),1):
            rows.append(dict(standing_id='aat:'+sha(cid,z['group'])+':'+sha(row[0]),competition_id=cid,group_label=z['group'],position=i,club_id=club_id_for(row[0]),club_label=row[0],stats=dict(zip(('Pts','PF','S1.D1','DS','DG','PJ','PG','San','11a','11b'),row[1:])),source_url=z['url'],content_hash=sha(row),last_seen_at=now_iso()))
        for d,t,h,s,v,k in z['matches']:
            score=re.search(r'(\d+)-(\d+)',s)
            if not score or 'CONFIRMADO' not in s or not k.isdigit(): raise ValueError('AAT')
            e=make_event(c,home=h.split('(SR)')[0].strip(),away=v.split('(SR)')[0].strip(),date=datetime.datetime.strptime(d,'%d-%m-%Y').date().isoformat(),time=t,status_raw='Finalizado',score=list(map(int,score.groups())),group=z['group'],detail={'original':s.strip()},url=z['url'],external_id=k,provider='aat',ts=now_iso())
            prev=events.setdefault(k,e)
            for field in ('event_date','home_score','away_score','home_club_id','away_club_id'):
                if prev[field]!=e[field]:raise ValueError((field,k))
    return list(comps.values()),list(events.values()),rows
if __name__=='__main__':
    root=pathlib.Path(sys.argv[1])
    db=SQLiteStore()
    report=import_snapshot(db,root/'datos/snapshot_v4_9.json')
    print({k:v for k,v in report.items() if isinstance(v,int)})
    c,e,r=tennis(json.load(open(root/'Racing_AAT_2026.json')))
    for t,v in [('rd_competitions',c),('rd_events',e),('rd_standings',r),('rd_clubs',clubs_from_events(e))]:db.upsert(t,v)
    db.upsert('rd_sources',[dict(source_id=p,provider=p,name=n,sport=s,base_url=u,notes=m,access_status='pendiente_verificacion') for p,n,s,u,m in PENDING+[('aat','AAT','tenis','https://www.deportivoaat.com.ar/sis/app/','Exportación 2026'),('fmv','FMV','voley','https://metrovoley.com.ar/clubs/152','Exportación 2026')]])
    from aat_rosters import rows as roster_rows
    athletes,entries=roster_rows(json.loads((root/"Racing_AAT_2026.json").read_text())["teams"])
    db.upsert("rd_athletes",athletes)
    db.upsert("rd_roster_entries",entries)
    for t in TABLES:
        rows=db.select(t)
        if not rows:continue
        for row in rows:
            for k in ('priority','is_racing'):
                if k in row:row[k]=bool(row[k])
        print(t,len(rows))
        pathlib.Path('/tmp/'+t).write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
