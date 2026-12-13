from pathlib import Path
import json,hashlib,base64,zipfile,sys
from racing_engine.mapping import club_id_for
def catalog(root):
    seen=set()
    def record(raw,kind,path,club=None):
        digest=hashlib.sha256(raw).hexdigest()
        if digest in seen:return
        seen.add(digest)
        yield dict(asset_id='sha256:'+digest,kind=kind,club_id=club,path=path,source='Paquete Racing Deportes 2026',rights_status='sin_autorizacion_verificada')
    for label,url in json.loads((root/'datos/snapshot_v4_9.json').read_text())['assets'].items():
        if url.startswith('data:image/') and ';base64,' in url:
            yield from record(base64.b64decode(url.split(',',1)[1]),'badge','snapshot_v4_9.json#assets/'+label,club_id_for(label))
    with zipfile.ZipFile(root/'recursos/Racing_Biblioteca_Institucional.zip') as z:
        for i,f in enumerate(z.namelist()):
            if f.endswith(('.png','.webp')):
                yield from record(z.read(f),'institutional','Racing_Biblioteca_Institucional.zip#'+str(i))
if __name__=='__main__': print(json.dumps(list(catalog(Path(sys.argv[1]))),ensure_ascii=False))
