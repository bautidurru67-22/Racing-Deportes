-- Racing Deportes — esquema núcleo. NO DESTRUCTIVO: solo crea objetos nuevos con prefijo rd_.
-- No toca tablas existentes (IDA/SIUDA). Revisar el esquema real antes de aplicar (ver docs/DESPLIEGUE.md).
create table if not exists rd_sources (
  source_id text primary key, provider text not null, name text, base_url text, sport text,
  access_status text default 'pendiente_verificacion', notes text,
  last_ok_at timestamptz, last_error_at timestamptz, last_error text
);
create table if not exists rd_runs (
  run_id text primary key, kind text not null, provider text, started_at timestamptz not null,
  finished_at timestamptz, status text not null, stats jsonb default '{}'::jsonb, error text
);
create table if not exists rd_raw_documents (
  doc_id text primary key, provider text, url text, captured_at timestamptz, sha256 text, bytes integer, run_id text, note text
);
create table if not exists rd_clubs (
  club_id text primary key, name text not null, normalized text not null, is_racing boolean default false,
  racing_team text, provenance jsonb default '{}'::jsonb
);
create table if not exists rd_competitions (
  competition_id text primary key, sport text not null, gender text, category text, name text not null,
  season_label text, season_year integer, provider text, source_url text, priority boolean default false,
  provenance jsonb default '{}'::jsonb
);
create table if not exists rd_events (
  event_id text primary key, competition_id text not null references rd_competitions(competition_id),
  sport text, gender text, category text, season_year integer, round text, group_name text, stage text,
  event_date date, event_time text, status text not null, status_raw text,
  home_label text, away_label text, home_club_id text, away_club_id text, home_score integer, away_score integer,
  detail jsonb default '{}'::jsonb, venue text, source_provider text, source_url text, external_id text,
  racing_side text, racing_team text, content_hash text, first_seen_at timestamptz, last_seen_at timestamptz,
  last_changed_at timestamptz
);
create index if not exists rd_events_date on rd_events(event_date);
create index if not exists rd_events_comp on rd_events(competition_id);
create unique index if not exists rd_events_ext on rd_events(source_provider, external_id) where external_id is not null;
create table if not exists rd_standings (
  standing_id text primary key, competition_id text not null references rd_competitions(competition_id),
  group_label text, position integer, club_id text, club_label text, stats jsonb default '{}'::jsonb,
  source_url text, content_hash text, last_seen_at timestamptz
);
create table if not exists rd_athletes (
  athlete_id text primary key, full_name text not null, normalized text not null, identity_confidence text default 'solo_nombre',
  provenance jsonb default '{}'::jsonb
);
create table if not exists rd_roster_entries (
  entry_id text primary key, athlete_id text references rd_athletes(athlete_id), branch text, shirt text, source_url text,
  source_note text, last_seen_at timestamptz
);
create table if not exists rd_athlete_stats (
  stat_id text primary key, athlete_id text references rd_athletes(athlete_id), athlete_label text not null,
  branch text, season_year integer, stats jsonb default '{}'::jsonb, link_status text default 'sin_vincular', source text
);
create table if not exists rd_assets (
  asset_id text primary key, kind text, club_id text, path text, source text, rights_status text default 'sin_autorizacion_verificada'
);
create table if not exists rd_changelog (
  change_id text primary key, table_name text, row_id text, field text, old_value text, new_value text, run_id text, changed_at timestamptz
);
-- Seguridad: lectura pública solo de lo que consume el frontend; escritura únicamente con service_role (GitHub Actions).
alter table rd_sources enable row level security;
alter table rd_runs enable row level security;
alter table rd_raw_documents enable row level security;
alter table rd_clubs enable row level security;
alter table rd_competitions enable row level security;
alter table rd_events enable row level security;
alter table rd_standings enable row level security;
alter table rd_athletes enable row level security;
alter table rd_roster_entries enable row level security;
alter table rd_athlete_stats enable row level security;
alter table rd_assets enable row level security;
alter table rd_changelog enable row level security;

do $$ declare t text; begin
 foreach t in array array['rd_sources','rd_raw_documents','rd_runs','rd_clubs','rd_competitions','rd_events','rd_standings','rd_athletes','rd_roster_entries','rd_athlete_stats','rd_assets','rd_changelog'] loop
 execute format('revoke all on public.%I from public,anon,authenticated',t);
 execute format('grant select,insert,update on public.%I to service_role',t);
 if t in ('rd_competitions','rd_events','rd_standings','rd_clubs') then
 execute format('grant select on public.%I to anon,authenticated',t);
 execute format('create policy rd_read on public.%I for select to anon,authenticated using (true)',t);
 end if;
 end loop;
end $$;
create view public.rd_last_update with (security_barrier=true) as
select max(finished_at) filter(where status='ok' and kind='daily') last_ok_run,max(finished_at) last_run from public.rd_runs;
grant select on public.rd_last_update to anon,authenticated;
