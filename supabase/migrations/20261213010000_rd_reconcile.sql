create function public.rd_reconcile(job text,batches jsonb) returns jsonb
language plpgsql security invoker set search_path=public,pg_temp as $$
declare
  report jsonb;
  yr text:=to_char(now() at time zone 'America/Argentina/Buenos_Aires','YYYY');
begin
  if job !~ '^gh-[0-9]+-[0-9]+$' or pg_column_size(batches)>1500000 then raise exception 'invalid request'; end if;
  insert into rd_runs(run_id,kind,provider,started_at,status) values(job,'daily','github',now(),'running')
  on conflict do nothing;
  if not found then return (select stats from rd_runs where run_id=job); end if;
  with scores as (
    select k cid,(r->>0)::date d, lower(trim(r->>1)) h,lower(trim(r->>2)) a,
      (r->>3)::int x,(r->>4)::int y
    from jsonb_each(batches) b(k,v),lateral jsonb_array_elements(v->'scores') t(r)
    where k like 'futbol-m-juvenil-%-anual-'||yr or k like 'futbol-m-reserva-%-'||yr
  ), unique_scores as (
    select cid,d,h,a,min(x) x,min(y) y from scores
    where x between 0 and 99 and y between 0 and 99 and to_char(d,'YYYY')=yr
      and d<=(now() at time zone 'America/Argentina/Buenos_Aires')::date
    group by 1,2,3,4 having min(x)=max(x) and min(y)=max(y)
  ), candidates as (
    select e.event_id,e.competition_id,s.x,s.y,e.home_score,e.away_score,
      count(*) over(partition by e.event_id) a_count,
      count(*) over(partition by s.cid,s.d,s.h,s.a) b_count
    from unique_scores s join rd_events e on e.competition_id=s.cid and e.event_date=s.d
      and lower(trim(e.home_label))=case when s.h='racing' then 'racing club' else s.h end
      and lower(trim(e.away_label))=case when s.a='racing' then 'racing club' else s.a end
  ), matched as (select * from candidates where a_count=1 and b_count=1),
  changes as (
    update rd_events e set home_score=m.x,away_score=m.y,status='finished',status_raw='Finalizado',
      last_changed_at=now(),last_seen_at=now(),content_hash=md5(e.event_id||':'||m.x||':'||m.y)
    from matched m where e.event_id=m.event_id and e.status in ('scheduled','result_pending')
      and e.home_score is null and e.away_score is null
    returning e.event_id,e.home_score,e.away_score
  ), logged as (
    insert into rd_changelog(change_id,table_name,row_id,field,new_value,run_id,changed_at)
    select job||':'||event_id,'rd_events',event_id,'score',home_score||'-'||away_score,job,now() from changes returning 1
  )
  select jsonb_build_object('parsed',(select count(*) from scores),'matched',(select count(*) from matched),
    'updated',(select count(*) from logged),'conflicts',(select count(*) from matched where home_score<>x or away_score<>y),
    'sources',(select jsonb_object_agg(key,(value-'scores')||jsonb_build_object('parsed',jsonb_array_length(value->'scores'))) from jsonb_each(batches)))
  into report;
  update rd_runs set stats=report,finished_at=clock_timestamp(),status='partial' where run_id=job;
  return report;
end $$;
revoke all on function public.rd_reconcile(text,jsonb) from public,anon,authenticated;
grant execute on function public.rd_reconcile(text,jsonb) to service_role;
