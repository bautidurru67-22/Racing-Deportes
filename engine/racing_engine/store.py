"""Capa de almacenamiento. SQLiteStore (local/tests) y SupabaseStore (PostgREST, producción).
Ambas ofrecen upsert idempotente con detección de cambios y registro en rd_changelog."""
import json, os, sqlite3, urllib.request, urllib.parse
from .util import now_iso, sha

JSON_COLS = {"provenance", "detail", "stats", "stage_info"}
# tabla: (columnas, clave primaria). Debe coincidir con supabase/migrations (hay un test que lo verifica).
TABLES = {
    "rd_sources": (["source_id","provider","name","base_url","sport","access_status","notes","last_ok_at","last_error_at","last_error"], "source_id"),
    "rd_runs": (["run_id","kind","provider","started_at","finished_at","status","stats","error"], "run_id"),
    "rd_raw_documents": (["doc_id","provider","url","captured_at","sha256","bytes","run_id","note"], "doc_id"),
    "rd_clubs": (["club_id","name","normalized","is_racing","racing_team","provenance"], "club_id"),
    "rd_competitions": (["competition_id","sport","gender","category","name","season_label","season_year","provider","source_url","priority","provenance"], "competition_id"),
    "rd_events": (["event_id","competition_id","sport","gender","category","season_year","round","group_name","stage","event_date","event_time","status","status_raw","home_label","away_label","home_club_id","away_club_id","home_score","away_score","detail","venue","source_provider","source_url","external_id","racing_side","racing_team","content_hash","first_seen_at","last_seen_at","last_changed_at"], "event_id"),
    "rd_standings": (["standing_id","competition_id","group_label","position","club_id","club_label","stats","source_url","content_hash","last_seen_at"], "standing_id"),
    "rd_athletes": (["athlete_id","full_name","normalized","identity_confidence","provenance"], "athlete_id"),
    "rd_roster_entries": (["entry_id","athlete_id","branch","shirt","source_url","source_note","last_seen_at"], "entry_id"),
    "rd_athlete_stats": (["stat_id","athlete_id","athlete_label","branch","season_year","stats","link_status","source"], "stat_id"),
    "rd_assets": (["asset_id","kind","club_id","path","source","rights_status"], "asset_id"),
    "rd_changelog": (["change_id","table_name","row_id","field","old_value","new_value","run_id","changed_at"], "change_id"),
}
# columnas que cambian en cada corrida y NO cuentan como "cambio de contenido"
VOLATILE = {"first_seen_at", "last_seen_at", "last_changed_at"}
NO_LOG = {"rd_changelog", "rd_runs", "rd_sources", "rd_raw_documents"}


class BaseStore:
    def upsert(self, table, rows, run_id=None):
        """Devuelve dict(inserted, updated, unchanged). Registra diffs de campos en rd_changelog."""
        cols, pk = TABLES[table]
        stats = {"inserted": 0, "updated": 0, "unchanged": 0}
        seen = {}
        for r in rows:                       # dedupe dentro del lote: gana la última aparición
            seen[r[pk]] = r
        rows = list(seen.values())
        existing = self.get_many(table, [r[pk] for r in rows])
        to_write, changes = [], []
        ts = now_iso()
        for r in rows:
            row = {c: r.get(c) for c in cols}
            old = existing.get(row[pk])
            if old is None:
                if "first_seen_at" in cols: row["first_seen_at"] = row.get("first_seen_at") or ts
                if "last_changed_at" in cols: row["last_changed_at"] = ts
                to_write.append(row); stats["inserted"] += 1
                continue
            diff = {c: (old.get(c), row[c]) for c in cols if c not in VOLATILE and c != pk and _norm(old.get(c)) != _norm(row[c]) and not (row[c] is None and c in ("first_seen_at",))}
            if "first_seen_at" in cols: row["first_seen_at"] = old.get("first_seen_at")
            if diff:
                if "last_changed_at" in cols: row["last_changed_at"] = ts
                to_write.append(row); stats["updated"] += 1
                if table not in NO_LOG:
                    for f, (o, n) in diff.items():
                        if f in ("content_hash",): continue
                        changes.append({"change_id": sha(table, row[pk], f, ts, o, n), "table_name": table, "row_id": row[pk], "field": f,
                                        "old_value": None if o is None else str(o), "new_value": None if n is None else str(n), "run_id": run_id, "changed_at": ts})
            else:
                stats["unchanged"] += 1
                if "last_seen_at" in cols:   # solo refrescamos "visto por última vez"
                    row["last_changed_at"] = old.get("last_changed_at") if "last_changed_at" in cols else None
                    to_write.append(row)
        if to_write: self._write(table, to_write)
        if changes: self._write("rd_changelog", changes)
        return stats

    def get_many(self, table, ids): raise NotImplementedError
    def delete(self, table, ids): raise NotImplementedError
    def _write(self, table, rows): raise NotImplementedError
    def select(self, table, where=None): raise NotImplementedError


def _norm(v):
    if isinstance(v, (dict, list)): return json.dumps(v, sort_keys=True, ensure_ascii=False)
    if isinstance(v, bool): return int(v)
    if isinstance(v, float) and v == int(v): return int(v)
    return v


class SQLiteStore(BaseStore):
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path); self.db.row_factory = sqlite3.Row
        for t, (cols, pk) in TABLES.items():
            defs = ", ".join(f"{c} {'PRIMARY KEY' if c == pk else ''}".strip() for c in cols)
            self.db.execute(f"create table if not exists {t} ({defs})")
        self.db.execute("create unique index if not exists rd_events_ext on rd_events(source_provider, external_id) where external_id is not null")
        self.db.commit()

    def _dec(self, table, row):
        d = dict(row)
        for c in JSON_COLS & set(d):
            if isinstance(d[c], str):
                try: d[c] = json.loads(d[c])
                except Exception: pass
        return d

    def get_many(self, table, ids):
        cols, pk = TABLES[table]; out = {}
        ids = list(ids)
        for i in range(0, len(ids), 500):
            chunk = ids[i:i+500]
            q = f"select * from {table} where {pk} in ({','.join('?'*len(chunk))})"
            for r in self.db.execute(q, chunk): out[r[pk]] = self._dec(table, r)
        return out

    def _write(self, table, rows):
        cols, pk = TABLES[table]
        sql = f"insert or replace into {table} ({','.join(cols)}) values ({','.join('?'*len(cols))})"
        data = [[json.dumps(r[c], ensure_ascii=False, sort_keys=True) if c in JSON_COLS and r[c] is not None else (int(r[c]) if isinstance(r[c], bool) else r[c]) for c in cols] for r in rows]
        self.db.executemany(sql, data); self.db.commit()

    def delete(self, table, ids):
        cols, pk = TABLES[table]; ids = list(ids)
        for i in range(0, len(ids), 500):
            ch = ids[i:i+500]; self.db.execute(f"delete from {table} where {pk} in ({','.join('?'*len(ch))})", ch)
        self.db.commit()

    def select(self, table, where=None, params=()):
        q = f"select * from {table}" + (f" where {where}" if where else "")
        return [self._dec(table, r) for r in self.db.execute(q, params)]

    def execute(self, sql, params=()):
        return [dict(r) for r in self.db.execute(sql, params)]


class SupabaseStore(BaseStore):
    """Cliente PostgREST mínimo (sin dependencias). Usa SERVICE_ROLE solo desde el motor (GitHub Actions), nunca en el frontend.
    ADVERTENCIA: no se pudo probar contra el proyecto real desde el entorno de desarrollo (sin acceso de red); ver docs/DESPLIEGUE.md."""
    def __init__(self, url=None, key=None):
        self.url = (url or os.environ["SUPABASE_URL"]).rstrip("/") + "/rest/v1"
        self.key = key or os.environ["SUPABASE_SERVICE_ROLE_KEY"]

    def _req(self, method, path, body=None, headers=None):
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        h.update(headers or {})
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else None

    def get_many(self, table, ids):
        cols, pk = TABLES[table]; out = {}; ids = list(ids)
        for i in range(0, len(ids), 100):
            chunk = ids[i:i+100]
            inlist = ",".join('"%s"' % x.replace('"', '""') for x in chunk)
            q = f"/{table}?{pk}=in.({urllib.parse.quote(inlist, safe='(),\"')})&select=*"
            for r in self._req("GET", q) or []: out[r[pk]] = r
        return out

    def _write(self, table, rows):
        cols, pk = TABLES[table]
        for i in range(0, len(rows), 500):
            self._req("POST", f"/{table}?on_conflict={pk}", rows[i:i+500], {"Prefer": "resolution=merge-duplicates,return=minimal"})

    def delete(self, table, ids):
        cols, pk = TABLES[table]
        for i in range(0, len(list(ids)), 100):
            ch = list(ids)[i:i+100]; inl = ",".join('"%s"' % x for x in ch)
            self._req("DELETE", f"/{table}?{pk}=in.({urllib.parse.quote(inl, safe='(),\"')})")

    def select(self, table, where=None):
        return self._req("GET", f"/{table}?select=*" + (f"&{where}" if where else "")) or []
