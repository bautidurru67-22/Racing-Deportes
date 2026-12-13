create or replace view public.rd_last_update with (security_barrier=true) as
select max(finished_at) filter(where status='ok') last_ok_run,
max(finished_at) filter(where status='ok') last_run,
max(finished_at) last_attempt,
max(finished_at) filter(where status='partial') last_partial
from public.rd_runs where kind='daily';
