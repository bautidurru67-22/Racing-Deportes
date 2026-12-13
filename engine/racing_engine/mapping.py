import re
from urllib.parse import urlparse
from .util import normalize, slug, sha

PRIORITY_SPORTS = {"futbol", "basquet", "futsal", "voley", "hockey", "handball"}
PROVIDER_BY_DOMAIN = {
    "ligaprofesional.ar": "lpf", "afa.com.ar": "afa", "metrovoley.com.ar": "fmv", "webadc.gesdeportiva.es": "adc",
    "datopotrero.com": "datopotrero", "parenlapelotafutsal.com.ar": "paren", "femebal.com": "femebal",
    "buenosaireshockey.ar": "ahba", "tournamenttracker.buenosaireshockey.ar": "ahba", "sinte.ar": "sinte",
    "racingclub.com.ar": "racing", "copaargentina.org": "copaargentina", "elfemenino.com.ar": "elfemenino",
    "laliganacional.com.ar": "lnb",
}

def provider_from_url(url):
    host = (urlparse(url or "").hostname or "").lower().removeprefix("www.")
    for dom, p in PROVIDER_BY_DOMAIN.items():
        if host == dom or host.endswith("." + dom): return p
    return host or "desconocido"

def parse_cat(cat):
    """'Fútbol juvenil' -> (sport, gender, category). Solo mapea lo que el texto dice; no inventa."""
    n = normalize(cat)
    sport = {"futbol": "futbol", "basquet": "basquet", "futsal": "futsal", "voley": "voley", "hockey": "hockey",
             "handball": "handball", "boxeo": "boxeo"}.get(n.split(" ")[0], n.split(" ")[0] or "otro")
    gender = "F" if re.search(r"femenin", n) else "M" if re.search(r"masculin|profesional|reserva|juvenil", n) else None
    rest = re.sub(r"^\w+\s*", "", n)
    rest = re.sub(r"\b(femenino|masculino)\b", "", rest).strip()
    if sport == "hockey" and gender is None and "caballeros" in n: gender = "M"
    return sport, gender, (rest or None)

def season_year(label):
    m = re.search(r"(20\d\d)", str(label or ""))
    return int(m.group(1)) if m else None

def competition_row(cat, name, season, url, extra=None):
    sport, gender, category = parse_cat(cat)
    cid = slug(sport, gender or "", category or "", name, season)
    return {"competition_id": cid, "sport": sport, "gender": gender, "category": category or cat, "name": name,
            "season_label": season, "season_year": season_year(season), "provider": provider_from_url(url), "source_url": url,
            "priority": sport in PRIORITY_SPORTS, "provenance": dict(extra or {})}

_STATUS = [
    (r"^(finalizado|terminado|final|fin|jugado|w o|wo)$", "finished"),
    (r"resultado pendiente", "result_pending"),
    (r"suspend", "suspended"), (r"posterg|aplaz", "postponed"), (r"reprogram", "rescheduled"),
    (r"en vivo|en juego|jugando|live|primer tiempo|segundo tiempo|entretiempo", "live"),
    (r"^(|programado|pendiente|a confirmar|a definir|por jugar|sin jugar)$", "scheduled"),
]
def map_status(raw, has_score=False):
    n = normalize(raw)
    for pat, st in _STATUS:
        if re.search(pat, n): return st
    return "unknown"

_RACING_RE = re.compile(r"^racing( club)?( de avellaneda)?( [ab])?$")
def racing_team_of(label):
    """Devuelve (es_racing, equipo 'A'/'B'/None). Solo coincidencias exactas: 'Racing de Córdoba' u otros homónimos NO califican."""
    n = normalize(label)
    if not _RACING_RE.match(n): return False, None
    m = re.search(r" ([ab])$", n)
    return True, (m.group(1).upper() if m else None)

def club_id_for(label):
    is_r, team = racing_team_of(label)
    if is_r: return "racing-club-b" if team == "B" else "racing-club"
    return slug(label) or None

def event_id_for(competition_id, provider, external_id, round_, group, date, home, away):
    if external_id is not None: return f"{provider}:{external_id}"
    key_round = normalize(round_) or str(date or "")
    return "n:" + sha(competition_id, key_round, normalize(group), normalize(home), normalize(away))
