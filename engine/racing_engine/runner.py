"""Corrida diaria: por cada adaptador -> recolecta -> valida -> concilia -> upsert idempotente -> registra corrida.
Garantías: (1) si una fuente falla se conservan los últimos datos válidos (nunca se borra por una falla),
(2) resultado vacío NO borra ni pisa, (3) reintentos limitados, (4) todo cambio queda en rd_changelog."""
import time, traceback
from .util import now_iso, sha, normalize
from .adapters.base import NotConfigured
from .events import clubs_from_events

def _reconcile_legacy(store, events, run_id):
    """Adopta eventos 'legacy' (sin id externo, p.ej. del snapshot) cuando llega el mismo partido con id oficial: conserva una sola fila."""
    ext = [e for e in events if e.get("external_id")]
    if not ext: return 0
    have = store.get_many("rd_events", [e["event_id"] for e in ext])
    adopted = 0
    for e in ext:
        if e["event_id"] in have: continue
        cands = [c for c in store.select("rd_events", "competition_id=? and external_id is null", (e["competition_id"],)) if
                 normalize(c["home_label"]) == normalize(e["home_label"]) and normalize(c["away_label"]) == normalize(e["away_label"]) and
                 ((c["round"] or "") == (e["round"] or "") or (c["event_date"] and c["event_date"] == e["event_date"]))]
        if len(cands) == 1:
            e["first_seen_at"] = cands[0].get("first_seen_at"); store.delete("rd_events", [cands[0]["event_id"]]); adopted += 1
    return adopted

def _merge_existing(store, table, rows, keep=()):
    """Para tablas de referencia (clubes, competencias): no pisar lo ya curado. Conserva campos 'keep' existentes y une alias."""
    from .store import TABLES
    pk = TABLES[table][1]; have = store.get_many(table, [r[pk] for r in rows])
    for r in rows:
        old = have.get(r[pk])
        if not old: continue
        for f in keep:
            if old.get(f) not in (None, "", {}): r[f] = old[f]
        if table == "rd_clubs":
            al = list(dict.fromkeys(((old.get("provenance") or {}).get("aliases") or []) + ((r.get("provenance") or {}).get("aliases") or [])))
            r["provenance"] = {**(old.get("provenance") or {}), "aliases": al}
    return rows

def run_adapter(store, adapter, today, retries=2, backoff=2.0, sleep=time.sleep):
    run_id = f"run-{adapter.provider}-{today.isoformat()}-{sha(now_iso(), adapter.provider, n=6)}"
    started = now_iso(); src_id = adapter.provider
    store.upsert("rd_sources", [{"source_id": src_id, "provider": adapter.provider, "name": adapter.name, "base_url": getattr(adapter, "base_url", None),
                                 "sport": adapter.sport, "access_status": "pendiente_verificacion", "notes": None, "last_ok_at": None, "last_error_at": None, "last_error": None}], run_id) if not store.get_many("rd_sources", [src_id]) else None
    last_err = None
    for attempt in range(retries + 1):
        try:
            res = adapter.collect(today); last_err = None; break
        except NotConfigured as e:
            return _finish(store, run_id, adapter, started, "skipped", {}, str(e), src_id)
        except Exception as e:      # red, HTTP, parseo
            last_err = f"{type(e).__name__}: {e}"
            if attempt < retries: sleep(backoff * (2 ** attempt))
    if last_err:
        return _finish(store, run_id, adapter, started, "error", {"kept_last_valid_data": True}, last_err, src_id)
    if not res.events and not res.standings:
        return _finish(store, run_id, adapter, started, "empty", {"note": "fuente sin datos: no se modifica nada"}, "respuesta vacía", src_id)
    ts = now_iso()
    for e in res.events: e["last_seen_at"] = ts
    stats = {"adopted_legacy": _reconcile_legacy(store, res.events, run_id)}
    stats["competitions"] = store.upsert("rd_competitions", _merge_existing(store, "rd_competitions", res.competitions, keep=("source_url", "provenance", "name", "category")), run_id)
    stats["clubs"] = store.upsert("rd_clubs", _merge_existing(store, "rd_clubs", clubs_from_events(res.events), keep=("name", "normalized")), run_id)
    stats["events"] = store.upsert("rd_events", res.events, run_id)
    if res.standings: stats["standings"] = store.upsert("rd_standings", res.standings, run_id)
    if res.raw_docs:
        store.upsert("rd_raw_documents", [{"doc_id": "d:" + sha(d["url"], d["sha256"]), "provider": adapter.provider, "url": d["url"], "captured_at": ts, "sha256": d["sha256"], "bytes": d.get("bytes"), "run_id": run_id, "note": d.get("note")} for d in res.raw_docs], run_id)
    return _finish(store, run_id, adapter, started, "ok", stats, None, src_id)

def _finish(store, run_id, adapter, started, status, stats, error, src_id):
    fin = now_iso()
    store.upsert("rd_runs", [{"run_id": run_id, "kind": "adapter_run", "provider": adapter.provider, "started_at": started, "finished_at": fin, "status": status, "stats": stats, "error": error}], run_id)
    cur = (store.get_many("rd_sources", [src_id]) or {}).get(src_id)
    if cur:
        upd = dict(cur)
        if status == "ok": upd.update(last_ok_at=fin, last_error=None)
        elif status in ("error", "empty"): upd.update(last_error_at=fin, last_error=error)
        elif status == "skipped": upd.update(notes=error)
        store.upsert("rd_sources", [upd], run_id)
    return {"provider": adapter.provider, "status": status, "stats": stats, "error": error}

def run_daily(store, adapters, today, **kw):
    started = now_iso(); results = [run_adapter(store, a, today, **kw) for a in adapters]
    ok = sum(r["status"] == "ok" for r in results); bad = sum(r["status"] in ("error", "empty") for r in results)
    overall = "ok" if ok and not bad else "partial" if ok else "error" if bad else "skipped"
    rid = f"daily-{today.isoformat()}-{sha(started, n=6)}"
    store.upsert("rd_runs", [{"run_id": rid, "kind": "daily_update", "provider": None, "started_at": started, "finished_at": now_iso(), "status": "ok" if overall in ("ok", "partial") else overall,
                              "stats": {"overall": overall, "adapters": results}, "error": None}], rid)
    return {"overall": overall, "results": results}
