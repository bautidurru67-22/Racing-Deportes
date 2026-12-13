"""Auditoría de cobertura. Regla del proyecto: sin denominador oficial verificado NO se declara porcentaje.
Los totales oficiales se cargan en engine/config/official_totals.json (clave = competition_id) con su fuente."""
import csv, json, os

def build_audit(store, official_path=None):
    official = json.load(open(official_path)) if official_path and os.path.exists(official_path) else {}
    q = """select c.competition_id, c.sport, c.gender, c.category, c.name, c.season_label, c.season_year, c.priority,
      count(e.event_id) total, sum(e.status='finished') finished, sum(e.status='scheduled') scheduled,
      sum(e.status in ('postponed','suspended','rescheduled','result_pending','unknown')) irregular,
      sum(e.event_date is null) sin_fecha, sum(e.racing_side is not null) con_racing, sum(e.home_score is not null) con_marcador
      from rd_competitions c left join rd_events e on e.competition_id=c.competition_id group by c.competition_id order by c.sport,c.gender,c.category,c.name"""
    stand = {r["competition_id"]: r["n"] for r in store.execute("select competition_id, count(*) n from rd_standings group by 1")}
    rows = []
    for r in store.execute(q):
        o = official.get(r["competition_id"])
        total_oficial = o["total_oficial"] if o else None
        rec = r["con_racing"] or 0
        rows.append({**r, "tabla_filas": stand.get(r["competition_id"], 0), "total_oficial": total_oficial,
                     "faltantes": (total_oficial - rec) if total_oficial is not None else None,
                     "cobertura_pct": round(100 * rec / total_oficial, 1) if total_oficial else None,
                     "denominador": o["fuente"] if o else "sin verificar"})
    return rows

def write_audit(rows, outdir):
    os.makedirs(outdir, exist_ok=True)
    cols = list(rows[0].keys())
    with open(os.path.join(outdir, "auditoria_cobertura.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    json.dump(rows, open(os.path.join(outdir, "auditoria_cobertura.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
