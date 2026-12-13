import hashlib, re, unicodedata, json
from datetime import datetime, timezone

def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

def normalize(s):
    s = strip_accents(str(s or "")).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def slug(*parts):
    return "-".join(p for p in (normalize(x).replace(" ", "-") for x in parts) if p)

def sha(*parts, n=16):
    raw = "|".join(str(p) for p in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:n]

def content_hash(d, skip=()):
    clean = {k: v for k, v in d.items() if k not in skip}
    return hashlib.sha1(json.dumps(clean, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]
