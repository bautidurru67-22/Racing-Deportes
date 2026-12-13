import re
from .util import normalize, content_hash
from .mapping import map_status, racing_team_of, club_id_for, event_id_for, provider_from_url

def _date(d):
    return d if isinstance(d, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", d) else None

def make_event(comp, *, home, away, date=None, time=None, status_raw="", score=None, round_="", group="", stage="",
               detail=None, venue=None, url=None, external_id=None, provider=None, racing_team_hint=None, ts=None):
    provider = provider or provider_from_url(url) or comp.get("provider")
    hs, as_ = (score if score and len(score) == 2 else (None, None))
    status = map_status(status_raw, hs is not None)
    if status == "scheduled" and hs is not None: status = "finished" if hs is not None and status_raw else status
    h_r, h_team = racing_team_of(home); a_r, a_team = racing_team_of(away)
    side = "home" if h_r else "away" if a_r else None
    team = (h_team if h_r else a_team if a_r else None) or racing_team_hint
    ev = {
        "event_id": event_id_for(comp["competition_id"], provider, external_id, round_, group, _date(date), home, away),
        "competition_id": comp["competition_id"], "sport": comp["sport"], "gender": comp["gender"], "category": comp["category"],
        "season_year": comp["season_year"], "round": round_ or None, "group_name": group or None, "stage": stage or None,
        "event_date": _date(date), "event_time": time or None, "status": status, "status_raw": status_raw or None,
        "home_label": home, "away_label": away, "home_club_id": club_id_for(home), "away_club_id": club_id_for(away),
        "home_score": hs, "away_score": as_, "detail": detail or {}, "venue": venue, "source_provider": provider,
        "source_url": url, "external_id": str(external_id) if external_id is not None else None,
        "racing_side": side, "racing_team": team, "last_seen_at": ts,
    }
    ev["content_hash"] = content_hash(ev, skip={"last_seen_at", "first_seen_at", "last_changed_at"})
    return ev

def clubs_from_events(events):
    out = {}
    for e in events:
        for lab, cid in ((e["home_label"], e["home_club_id"]), (e["away_label"], e["away_club_id"])):
            if not cid: continue
            is_r, team = racing_team_of(lab)
            out.setdefault(cid, {"club_id": cid, "name": "Racing Club" + (" B" if team == "B" else "") if is_r else lab,
                                 "normalized": normalize(lab) if not is_r else ("racing club b" if team == "B" else "racing club"),
                                 "is_racing": is_r, "racing_team": team, "provenance": {"aliases": []}})
            al = out[cid]["provenance"]["aliases"]
            if lab not in al: al.append(lab)
    return list(out.values())
