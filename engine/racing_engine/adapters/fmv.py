"""Federación Metropolitana de Voleibol (TorneoMax). Parsea el formato de partido del JSON de FMV_Racing_2026.json.
El endpoint HTTP NO está verificado: se configura con FMV_MATCHES_URL (plantilla con {year}). Sin eso => NotConfigured (no se inventa nada)."""
import os, json
from .base import Adapter, Result, NotConfigured
from ..mapping import competition_row
from ..events import make_event
from ..util import sha
from ..mapping import racing_team_of

def _label(n):
    is_r, team = racing_team_of(n or "")
    return ("Racing Club B" if team == "B" else "Racing Club") if is_r else n

class FMVAdapter(Adapter):
    provider = "fmv"; name = "Federación Metropolitana de Voleibol"; sport = "voley"

    def url_for(self, year):
        tpl = os.environ.get("FMV_MATCHES_URL")
        if not tpl: raise NotConfigured("FMV_MATCHES_URL sin definir: endpoint de partidos de Racing no verificado/autorizado")
        return tpl.format(year=year)

    def collect(self, today):
        year = today.year
        url = self.url_for(year)
        data = self.fetch_json(url)
        return self.parse(data, year, url)

    def parse(self, matches, year, url="fmv"):
        res = Result(); comps = {}
        for m in matches:
            cat = "Vóley femenino" if str(m.get("tournamentGenre", "")).lower().startswith("fem") else "Vóley masculino"
            cname = f"{m.get('categoryName')} {m.get('divisionName')} · {m.get('tournamentName')}"
            comp = comps.setdefault((cat, cname), competition_row(cat, cname, str(year), "https://metrovoley.com.ar/", {"origen": "fmv_api"}))
            sched = m.get("scheduledAt") or ""
            vi = m.get("venueInfo") or {}
            rnd = " · ".join(x for x in (m.get("stageName"), m.get("groupName"), f"Fecha {m['round']}" if m.get("round") is not None else None) if x)
            score = [m["homeScore"], m["awayScore"]] if m.get("homeScore") is not None and m.get("awayScore") is not None else None
            detail = {"sets": m["sets"]} if m.get("sets") else {}
            if vi: detail["venue_info"] = vi
            res.events.append(make_event(comp, home=_label((m.get("homeTeam") or {}).get("name")), away=_label((m.get("awayTeam") or {}).get("name")),
                date=sched[:10] or None, time=sched[11:16] or None, status_raw=m.get("statusLabel") or "", score=score, round_=rnd,
                detail=detail, venue=vi.get("place"), url=f"https://metrovoley.com.ar/matches/{m['id']}", external_id=m["id"], provider="fmv"))
        res.competitions = list(comps.values())
        res.raw_docs.append({"url": url, "sha256": sha(json.dumps(matches, sort_keys=True)), "bytes": len(json.dumps(matches)), "note": f"{len(matches)} partidos"})
        return res
