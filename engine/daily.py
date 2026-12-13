import datetime as dt, json, os, re, sys, urllib.request, pathlib
from html.parser import HTMLParser
from racing_engine.util import normalize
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
    url=os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']+'&audience=rd-sync-xxezhcermghldofqpnsx'
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    with urllib.request.urlopen(req,timeout=20) as resp:token=json.load(resp)['value']
    req=urllib.request.Request('https://xxezhcermghldofqpnsx.supabase.co/functions/v1/rd-sync',data=PATH.read_bytes(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=45) as resp: result=json.load(resp)
    print(json.dumps(result))
    if not result['matched'] or result['conflicts']:sys.exit('::error::Revisar conciliación en rd_runs')
    for name,s in result['sources'].items():
        if not s['parsed']:print('::warning::Sin marcadores procesados en '+name)
if __name__=='__main__':{'fetch':fetch,'sync':sync}[sys.argv[1]]()
