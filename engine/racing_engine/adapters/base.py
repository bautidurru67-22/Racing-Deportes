import json, os, time, urllib.request
from dataclasses import dataclass, field

class NotConfigured(Exception):
    """El adaptador existe pero su acceso/endpoint todavía no fue verificado o autorizado."""

@dataclass
class Result:
    competitions: list = field(default_factory=list)
    events: list = field(default_factory=list)
    standings: list = field(default_factory=list)
    raw_docs: list = field(default_factory=list)     # {url, sha256, bytes, note}

def http_get_json(url, timeout=30, headers=None):
    """GET respetuoso: User-Agent identificable, timeout, sin evadir bloqueos. Un 403/429 se propaga como error (no se reintenta agresivamente)."""
    h = {"User-Agent": "RacingDeportesBot/0.1 (+contacto en README)", "Accept": "application/json"}
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

class Adapter:
    provider = "base"
    name = ""
    sport = None
    def __init__(self, fetch_json=http_get_json):
        self.fetch_json = fetch_json
    def collect(self, today) -> Result:
        raise NotImplementedError

class PendingAdapter(Adapter):
    """Marcador explícito de una fuente identificada pero sin adaptador verificado."""
    def __init__(self, provider, name, sport, base_url, reason):
        super().__init__(); self.provider, self.name, self.sport, self.base_url, self.reason = provider, name, sport, base_url, reason
    def collect(self, today):
        raise NotConfigured(self.reason)
