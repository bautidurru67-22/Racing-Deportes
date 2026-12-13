import datetime as dt, json, os, re, sys, urllib.request, pathlib, uuid
from html.parser import HTMLParser
from racing_engine.store import SupabaseStore
from racing_engine.util import normalize,now_iso,content_hash
from zoneinfo import ZoneInfo
YEAR=dt.datetime.now(ZoneInfo('America/Argentina/Buenos_Aires')).year
PATH=pathlib.Path('results.json')
class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.row=[]
        self.cell=None
    def handle_starttag(self,t,a):
        if t=='tr': self.row=[]
        if t in ('td','th'):self.cell=[]
    def handle_data(self,d):
        if self.cell is not None:self.cell.append(d)
    def handle_endtag(self,t):
        if t in ('td','th') and self.cell is not None:
            s=' '.join(' '.join(self.cell).split())
            if s:self.row.append(s)
            self.cell=None
        if t=='tr' and self.row:self.rows.append(self.row);self.row=[]
def lpf(rows,year):
    months='ene feb mar abr may jun jul ago sep oct nov dic'.split()
    for r in rows:
        if len(r)!=6 or r[3].lower() not in ('v','vs','vs.') or not all(re.fullmatch(r'\d{1,2}',r[j]) for j in (2,4)):continue
        d=r[0].lower().split()
        if len(d)!=3 or d[1][:3] not in months or d[2]!=str(year):continue
        date=dt.date(year,months.index(d[1][:3])+1,int(d[0]))
        yield [str(date),r[1],r[5],int(r[2]),int(r[4])]
def sources(year):
    for cat,slug in zip(('4ta','5ta','6ta','7ma','8va','9na'),('cuarta','quinta','sexta','septima','octava','novena')):
        yield f'futbol-m-juvenil-{cat}-anual-{year}',f'https://www.ligaprofesional.ar/{slug}-{year}/'
    for stage in ('apertura','clausura'):
        yield f'futbol-m-reserva-reserva-{stage}-{stage}-{year}',f'https://www.ligaprofesional.ar/proyeccion-{stage}-{year}/'
    yield from json.loads(pathlib.Path('config/endpoints.json').read_text()).items()
def fetch():
    data={}
    for k,url in sources(YEAR):
        try:
            with urllib.request.urlopen(url,timeout=12) as f:
                body=f.read(4000001)
                if len(body)>4000000 or not body:raise ValueError()
                p=Rows();p.feed(body.decode(f.headers.get_content_charset() or 'utf8','replace'))
                scores=list(lpf(p.rows,YEAR)) if k.startswith('futbol-m-') else []
                print(k,f.status,'filas',len(p.rows),'marcadores LPF',len(scores),flush=True)
                data[k]=dict(rows=len(p.rows),scores=scores)
        except Exception as exc:
            print(k,type(exc).__name__,getattr(exc,'code',''))
            data[k]=dict(error=type(exc).__name__,scores=[])
    PATH.write_text(json.dumps(data))
def team(s):
    n=normalize(s)
    return 'racing club' if n=='racing' else n
def sync():
    data=json.loads(PATH.read_text())
    if not os.getenv('SUPABASE_SERVICE_ROLE_KEY'):sys.exit('::error::Falta el secreto de escritura de Supabase. Sin cambios.')
    db=SupabaseStore()
    run=dict(run_id=str(uuid.uuid4()),kind='daily',provider='lpf',started_at=now_iso(),status='running',stats={})
    db._write('rd_runs',[run])
    run['status']='error'
    try:
        stats=run['stats']
        for cid,batch in data.items():
            info=stats[cid]={'parsed':len(batch['scores']),'matched':0,'updated':0,'conflicts':0,'error':batch.get('error')}
            if not batch['scores']:continue
            known={}
            for e in db.select('rd_events','competition_id=eq.'+cid+'&limit=1000'):
                known.setdefault((e['event_date'],team(e['home_label']),team(e['away_label'])),[]).append(e)
            for date,h,a,x,y in batch['scores']:
                found=known.get((date,team(h),team(a)),[])
                if len(found)!=1:continue
                e=found[0]
                info['matched']+=1
                if [e['home_score'],e['away_score']]==[x,y]:continue
                if e['status'] not in ('scheduled','result_pending') or e['home_score'] is not None or e['away_score'] is not None:
                    info['conflicts']+=1
                    continue
                e.update(home_score=x,away_score=y,status='finished',status_raw='Finalizado',last_changed_at=now_iso(),last_seen_at=now_iso())
                e['content_hash']=content_hash(e,skip={'content_hash','last_seen_at','first_seen_at','last_changed_at'})
                fields=('home_score','away_score','status','status_raw','last_changed_at','last_seen_at','content_hash')
                res=db._req('PATCH','/rd_events?event_id=eq.'+e['event_id']+'&status=in.(scheduled,result_pending)&home_score=is.null&away_score=is.null',{k:e[k] for k in fields},{'Prefer':'return=representation'})
                info['updated']+=len(res)
        run['status']='partial' if any(not x['matched'] or x['conflicts'] for x in stats.values()) else 'ok'
    except Exception as exc:
        run['error']=type(exc).__name__
        raise
    finally:
        run['finished_at']=now_iso()
        db._write('rd_runs',[run])
    if run['status']!='ok':sys.exit('::error::Cobertura parcial. Revisar rd_runs.')
if __name__=='__main__':{'fetch':fetch,'sync':sync}[sys.argv[1]]()
