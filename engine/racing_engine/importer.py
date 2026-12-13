"""Importa el snapshot v4.9 (datos/snapshot_v4_9.json) a la base. Idempotente: correrlo N veces deja el mismo resultado."""
import json, re
from .util import now_iso, normalize, slug, sha
from .mapping import competition_row, parse_cat, racing_team_of, provider_from_url
from .events import make_event, clubs_from_events

def _stat_cols(cols, row):
    return {c: v for c, v in zip(cols, row)}

def import_snapshot(store, path, run_id="import-snapshot", captured_at=None):
    ts = now_iso()
    with open(path, encoding="utf-8") as fh: snap = json.load(fh)
    report = {"competitions": 0, "events_seen": 0, "events_dupe_in_source": 0, "other_matches_skipped_racing_dupe": 0,
              "standings_rows": 0, "athletes": 0, "roster_entries": 0, "athlete_stats": 0, "unknown_status": {}, "no_date": 0}
    comps, events, standings, seen_ids = [], [], [], set()
    for c in snap["cs"]:
        comp = competition_row(c["cat"], c["name"], c.get("season"), c.get("url"), {"origen": "snapshot_v4_9", "fuente_texto": bool(c.get("sourceText"))})
        comps.append(comp)
        hint = "B" if re.search(r"racing club b\b", normalize(c["name"])) else None
        def add(m, racing_only):
            ev = make_event(comp, home=m.get("home"), away=m.get("away"), date=m.get("date"), time=m.get("time"), status_raw=m.get("status", ""),
                            score=m.get("score"), round_=m.get("round", ""), group=m.get("group", ""),
                            detail={k: m[k] for k in ("sets", "note") if m.get(k)}, venue=(m["venue"] if isinstance(m.get("venue"), str) else (m.get("venue") or {}).get("place")) if m.get("venue") else None,
                            url=m.get("url") or c.get("url"), external_id=m.get("fmv_id"), provider=("fmv" if m.get("fmv_id") else None), racing_team_hint=hint if racing_only else None, ts=ts)
            if m.get("venue") and isinstance(m["venue"], dict): ev["detail"]["venue_info"] = m["venue"]
            if ev["status"] == "unknown": report["unknown_status"][m.get("status", "")] = report["unknown_status"].get(m.get("status", ""), 0) + 1
            if not ev["event_date"]: report["no_date"] += 1
            report["events_seen"] += 1
            if ev["event_id"] in seen_ids: report["events_dupe_in_source"] += 1
            seen_ids.add(ev["event_id"]); events.append(ev)
        for m in c.get("matches", []): add(m, True)
        for m in c.get("competitionMatches", []) or []:   # fixture completo de la competencia (otros clubes)
            if racing_team_of(m.get("home"))[0] or racing_team_of(m.get("away"))[0]:
                report["other_matches_skipped_racing_dupe"] += 1; continue
            add(m, False)
        for t in c.get("tables", []) or []:
            cols = t.get("cols", [])
            for r in t.get("rows", []):
                d = _stat_cols(cols, r); label = d.get("Equipo") or (r[1] if len(r) > 1 else None)
                if not label: continue
                pos = d.get("#") if isinstance(d.get("#"), int) else None
                st = {k: v for k, v in d.items() if k not in ("#", "Equipo")}
                standings.append({"standing_id": "s:" + sha(comp["competition_id"], t.get("label"), normalize(label)), "competition_id": comp["competition_id"],
                                  "group_label": t.get("label"), "position": pos, "club_id": None, "club_label": label, "stats": st,
                                  "source_url": c.get("url"), "content_hash": sha(json.dumps(st, sort_keys=True), pos), "last_seen_at": ts})
    store.upsert("rd_competitions", comps, run_id)
    clubs = clubs_from_events(events)
    for s in standings:
        from .mapping import club_id_for
        s["club_id"] = club_id_for(s["club_label"])
    store.upsert("rd_clubs", clubs, run_id)
    ev_stats = store.upsert("rd_events", events, run_id)
    store.upsert("rd_standings", standings, run_id)
    report.update(competitions=len(comps), standings_rows=len(standings), events_written=ev_stats, clubs=len(clubs))
    # planteles e identidades de deportistas (identidad por nombre normalizado; confianza 'solo_nombre')
    athletes, roster = {}, []
    def add_player(raw, branch, url, note):
        m = re.match(r"^\s*(\d+)\s+(.*\S)\s*$", raw); shirt, name = (m.group(1), m.group(2)) if m else (None, raw.strip())
        aid = "a:" + slug(name); athletes.setdefault(aid, {"athlete_id": aid, "full_name": name, "normalized": normalize(name), "identity_confidence": "solo_nombre", "provenance": {"origen": "snapshot_v4_9"}})
        roster.append({"entry_id": "r:" + sha(aid, branch), "athlete_id": aid, "branch": branch, "shirt": shirt, "source_url": url, "source_note": note, "last_seen_at": ts})
    for raw in snap.get("roster", []): add_player(raw, "Fútbol profesional", None, "snapshot v4.9")
    for branch, info in (snap.get("extraRosters") or {}).items():
        for raw in info.get("names", []): add_player(raw, branch, info.get("url"), info.get("note"))
    store.upsert("rd_athletes", list(athletes.values()), run_id); store.upsert("rd_roster_entries", roster, run_id)
    stats_rows = []
    for key in ("individualStats2026", "youthStats2026"):
        for r in snap.get(key, []):
            label = r.get("name") or r.get("jugador") or ""; branch = r.get("category") or r.get("cat")
            body = {k: v for k, v in r.items() if k not in ("name", "category", "cat")}
            stats_rows.append({"stat_id": "st:" + sha(key, branch, label, json.dumps(body, sort_keys=True)), "athlete_id": None, "athlete_label": label,
                               "branch": branch, "season_year": 2026, "stats": body, "link_status": "sin_vincular", "source": key})
    store.upsert("rd_athlete_stats", stats_rows, run_id)
    report.update(athletes=len(athletes), roster_entries=len(roster), athlete_stats=len(stats_rows))
    return report
