import json,pathlib,sys
def read(t):return json.load(open('/tmp/rd_'+t))
cs={x['competition_id'] for x in read('competitions') if x['season_year']==2026}
for i,t in enumerate(('sources','competitions','clubs','athletes','roster_entries','athlete_stats','standings','events')):
    rows=[x for x in read(t) if x.get('competition_id') in cs or 'competition_id' not in x]
    for x in rows:
        if t=='events':x['detail'].pop('venue_info',None)
        if t=='roster_entries':x['source_note']=None
    print(t,len(rows))
    for j in range(0,len(rows),400):
        data=json.dumps(rows[j:j+400],ensure_ascii=False,separators=(',',':'))
        assert '$rd$' not in data and 'access_token=' not in data.lower() and 'apikey=' not in data.lower()
        pathlib.Path(f'/tmp/batches/{i}_{t}_{j:05}').write_text(f"insert into public.rd_{t} select * from jsonb_populate_recordset(null::public.rd_{t},$rd$"+data+'$rd$::jsonb) on conflict do nothing;')
