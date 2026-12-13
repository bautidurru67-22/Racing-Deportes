create view public.rd_coverage with(security_invoker=true) as
with matches as (
 select competition_id,count(*) events,count(racing_side) racing_events,
 count(*) filter(where event_date is null) undated,
 count(*) filter(where status='finished' and home_score is not null and away_score is not null) scored
 from public.rd_events group by competition_id
), positions as (
 select competition_id,count(*) standing_rows from public.rd_standings group by competition_id
)
select c.competition_id,c.name,c.season_label,c.sport,c.gender,c.category,
 coalesce(m.events,0) events,coalesce(m.racing_events,0) racing_events,
 coalesce(m.undated,0) undated,coalesce(m.scored,0) scored,coalesce(p.standing_rows,0) standing_rows,
 null::integer official_total,null::numeric coverage_pct
from public.rd_competitions c left join matches m using(competition_id) left join positions p using(competition_id);
grant select on public.rd_coverage to anon,authenticated,service_role;
