import json,sys,re
from racing_engine.util import normalize,sha,now_iso
def rows(teams):
    players,entries={},{}
    for t in teams:
        for full in t['roster']:
            full=' '.join(full.split())
            if re.search(r'[0-9@]',full) or len(full)<4:continue
            norm=normalize(full)
            aid='aat:'+sha(norm)
            players.setdefault(aid,dict(athlete_id=aid,full_name=full,normalized=norm,identity_confidence='solo_nombre',provenance={'origen':'AAT 2026'}))
            eid='r:'+sha(aid,t['ids']['idEquipo'],t['ids']['idTorneo'])
            entries[eid]=dict(entry_id=eid,athlete_id=aid,branch='Tenis · '+t['title']+' · '+t['team'],shirt=None,source_url=t['url'],source_note='AAT 2026',last_seen_at=now_iso())
    return list(players.values()),list(entries.values())
if __name__=='__main__':
    print(json.dumps(rows(json.load(open(sys.argv[1]))['teams']),ensure_ascii=False))
