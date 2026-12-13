import argparse, datetime, json, os, sys
from .store import SQLiteStore, SupabaseStore
from .importer import import_snapshot
from .runner import run_daily
from .audit import build_audit, write_audit
from .adapters.registry import default_adapters

def get_store(a):
    return SupabaseStore() if a.store == "supabase" else SQLiteStore(a.db)

def main(argv=None):
    p = argparse.ArgumentParser("racing-engine")
    p.add_argument("--store", choices=["sqlite", "supabase"], default="sqlite"); p.add_argument("--db", default="racing_local.db")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("import-snapshot"); s.add_argument("path")
    d = sub.add_parser("daily"); d.add_argument("--today", help="YYYY-MM-DD (por defecto hoy, hora Argentina)")
    au = sub.add_parser("audit"); au.add_argument("--out", default="out"); au.add_argument("--official", default=os.path.join(os.path.dirname(__file__), "..", "config", "official_totals.json"))
    a = p.parse_args(argv); st = get_store(a)
    if a.cmd == "import-snapshot": print(json.dumps(import_snapshot(st, a.path), ensure_ascii=False, indent=1))
    elif a.cmd == "daily":
        today = datetime.date.fromisoformat(a.today) if a.today else (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)).date()
        r = run_daily(st, default_adapters(), today); print(json.dumps(r, ensure_ascii=False, indent=1))
        sys.exit(0 if r["overall"] in ("ok", "partial", "skipped") else 1)
    elif a.cmd == "audit": rows = build_audit(st, a.official); write_audit(rows, a.out); print(f"{len(rows)} competiciones auditadas -> {a.out}")
if __name__ == "__main__": main()
