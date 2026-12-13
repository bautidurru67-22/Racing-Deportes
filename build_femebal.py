from pathlib import Path
import sys
src=Path(sys.argv[1]).read_text()
anchor="if(tab==='Hoy')return h+"
assert src.count(anchor)==1 and 'femebal-history' not in src
panel="""if(sport.startsWith('Handball') && comp==='Todas' && !day) h+='<femebal-history racing="'+(sport==='Handball femenino'?'femenino':'masculino')+'"></femebal-history>';"""
script=Path(__file__).with_name("femebal.js").read_text()
with open(sys.argv[2],"x",encoding="utf8") as out:
    out.write(src.replace(anchor,panel+anchor).replace('</body></html>','<script>'+script+'</script></body></html>'))
