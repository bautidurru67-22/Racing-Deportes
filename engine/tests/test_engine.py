import copy, datetime, json, os, re, unittest
from racing_engine.store import SQLiteStore, TABLES
from racing_engine.importer import import_snapshot
from racing_engine.runner import run_adapter, run_daily
from racing_engine.adapters.fmv import FMVAdapter
from racing_engine.adapters.base import PendingAdapter
from racing_engine.audit import build_audit

HERE = os.path.dirname(__file__)
FIX = json.load(open(os.path.join(HERE, "fixtures", "fmv_racing_2026.json"), encoding="utf-8"))
SNAP = os.environ.get("RACING_SNAPSHOT", os.path.join(HERE, "fixtures", "snapshot_v4_9.json"))
SQL = open(os.path.join(HERE, "..", "..", "supabase", "migrations", "20261213000000_racing_deportes_core.sql"), encoding="utf-8").read()
D26, D27 = datetime.date(2026, 12, 13), datetime.date(2027, 1, 1)

def fmv(data_by_year, calls=None):
    os.environ["FMV_MATCHES_URL"] = "https://example.test/fmv?year={year}"
    def fetch(url):
        if calls is not None: calls.append(url)
        y = int(re.search(r"year=(\d+)", url).group(1)); v = data_by_year[y]
        if isinstance(v, Exception): raise v
        return v
    return FMVAdapter(fetch_json=fetch)

class T(unittest.TestCase):
    def test_sql_matches_python_schema(self):
        for t, (cols, pk) in TABLES.items():
            m = re.search(r"create table if not exists %s \((.*?)\n\);" % t, SQL, re.S)
            self.assertIsNotNone(m, t)
            sqlcols = {l.strip().split()[0] for l in re.split(r",\s*\n|,(?![^(]*\))", m.group(1)) if l.strip() and not l.strip().startswith(("primary", "references"))}
            for c in cols: self.assertIn(c, m.group(1), f"{t}.{c} falta en la migración")

    @unittest.skipUnless(os.path.exists(SNAP), "snapshot no disponible")
    def test_snapshot_import_is_idempotent_and_dedup(self):
        s = SQLiteStore(); r1 = import_snapshot(s, SNAP); n1 = s.execute("select count(*) n from rd_events")[0]["n"]
        r2 = import_snapshot(s, SNAP); n2 = s.execute("select count(*) n from rd_events")[0]["n"]
        self.assertEqual(n1, n2); self.assertEqual(r2["events_written"]["inserted"], 0); self.assertEqual(r2["events_written"]["updated"], 0)
        self.assertEqual(s.execute("select count(*) n from rd_changelog")[0]["n"], 0)
        self.assertEqual(r1["events_dupe_in_source"], 0)

    @unittest.skipUnless(os.path.exists(SNAP), "snapshot no disponible")
    def test_fmv_53_match_snapshot_field_by_field(self):
        s = SQLiteStore(); import_snapshot(s, SNAP)
        allfmv = {e["event_id"]: e for e in s.select("rd_events", "source_provider='fmv'")}
        before = {k: v for k, v in allfmv.items() if k in {"fmv:%d" % m["id"] for m in FIX}}
        self.assertEqual(len(before), 53)          # los 53 del JSON original están en el snapshot
        self.assertGreater(len(allfmv), 53)        # el snapshot trae además partidos FMV de otras categorías (no están en el JSON de 53)
        res = fmv({2026: FIX}).collect(D26); self.assertEqual(len(res.events), 53)
        diffs = []
        for e in res.events:
            b = before[e["event_id"]]
            for f in ("event_date", "event_time", "status", "home_score", "away_score", "home_label", "away_label", "round", "detail", "competition_id", "venue"):
                if b[f] != e[f]: diffs.append((e["event_id"], f, b[f], e[f]))
        self.assertEqual(diffs, [], diffs[:5])

    def test_daily_update_no_duplicates_and_corrections(self):
        s = SQLiteStore(); ad = fmv({2026: FIX}); run_adapter(s, ad, D26)
        self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 53)
        run_adapter(s, ad, D26)                                   # repetir: sin duplicados ni cambios
        self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 53)
        self.assertEqual(s.execute("select count(*) n from rd_changelog")[0]["n"], 0)
        fix2 = copy.deepcopy(FIX); fix2[0]["homeScore"], fix2[0]["awayScore"] = 3, 0       # corrección de marcador
        fix2[1]["scheduledAt"] = "2026-04-10T20:00:00"; fix2[1]["statusLabel"] = "Postergado"; fix2[1]["homeScore"] = fix2[1]["awayScore"] = None   # reprogramación
        run_adapter(s, fmv({2026: fix2}), D26)
        self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 53)
        ch = {(c["row_id"], c["field"]): (c["old_value"], c["new_value"]) for c in s.select("rd_changelog")}
        self.assertEqual(ch[("fmv:%d" % FIX[0]["id"], "away_score")], ("1", "0")) if FIX[0]["id"] == 157833 else None
        self.assertIn(("fmv:%d" % FIX[1]["id"], "event_date"), ch); self.assertIn(("fmv:%d" % FIX[1]["id"], "status"), ch)
        self.assertEqual(s.execute("select status from rd_events where event_id=?", ("fmv:%d" % FIX[1]["id"],))[0]["status"], "postponed")

    def test_reference_data_not_overwritten_by_adapter(self):
        s = SQLiteStore(); res = fmv({2026: FIX}).collect(D26)
        comp = dict(res.competitions[0]); comp["source_url"] = "https://curado.example/"; comp["provenance"] = {"origen": "curado"}
        s.upsert("rd_competitions", [comp]); s.upsert("rd_clubs", [{"club_id": "atlanta", "name": "Atlanta", "normalized": "atlanta", "is_racing": False, "racing_team": None, "provenance": {"aliases": ["Atlanta"]}}])
        run_adapter(s, fmv({2026: FIX}), D26)
        self.assertEqual(s.get_many("rd_competitions", [comp["competition_id"]])[comp["competition_id"]]["source_url"], "https://curado.example/")
        a = s.get_many("rd_clubs", ["atlanta"]).get("atlanta")
        if a: self.assertEqual(a["name"], "Atlanta")

    def test_source_down_keeps_last_valid_data(self):
        s = SQLiteStore(); run_adapter(s, fmv({2026: FIX}), D26)
        sleeps = []
        r = run_adapter(s, fmv({2026: OSError("fuente caída")}), D26, retries=2, sleep=sleeps.append)
        self.assertEqual(r["status"], "error"); self.assertEqual(len(sleeps), 2)                 # reintentos limitados
        self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 53)              # datos conservados
        src = s.get_many("rd_sources", ["fmv"])["fmv"]; self.assertIn("fuente caída", src["last_error"]); self.assertIsNotNone(src["last_ok_at"])
        self.assertEqual(s.select("rd_runs", "status='error'")[0]["provider"], "fmv")

    def test_empty_source_does_not_wipe(self):
        s = SQLiteStore(); run_adapter(s, fmv({2026: FIX}), D26)
        r = run_adapter(s, fmv({2026: []}), D26); self.assertEqual(r["status"], "empty")
        self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 53)

    def test_year_rollover_discovers_2027_and_keeps_2026(self):
        s = SQLiteStore(); calls = []
        data27 = copy.deepcopy(FIX[:5])
        for m in data27: m["id"] += 900000; m["scheduledAt"] = m["scheduledAt"].replace("2026", "2027")
        ad = fmv({2026: FIX, 2027: data27}, calls)
        run_adapter(s, ad, D26); run_adapter(s, ad, D27)
        self.assertTrue(calls[-1].endswith("year=2027"))
        years = {r["season_year"]: r["n"] for r in s.execute("select season_year, count(*) n from rd_events group by 1")}
        self.assertEqual(years, {2026: 53, 2027: 5})
        self.assertEqual(s.execute("select count(*) n from rd_competitions where season_year=2027")[0]["n"], 1)

    def test_legacy_event_adopted_by_official_id_not_duplicated(self):
        s = SQLiteStore(); res = fmv({2026: FIX}).collect(D26)
        legacy = copy.deepcopy(res.events[0]); legacy["external_id"] = None; legacy["source_provider"] = "fmv"
        legacy["event_id"] = "n:legacyxyz"; s.upsert("rd_competitions", res.competitions); s.upsert("rd_events", [legacy])
        run_adapter(s, fmv({2026: FIX[:1]}), D26)
        rows = s.select("rd_events"); self.assertEqual(len(rows), 1); self.assertTrue(rows[0]["event_id"].startswith("fmv:"))

    def test_not_configured_adapter_is_skipped_not_faked(self):
        s = SQLiteStore(); r = run_adapter(s, PendingAdapter("lpf", "LPF", "futbol", "https://x", "pendiente"), D26)
        self.assertEqual(r["status"], "skipped"); self.assertEqual(s.execute("select count(*) n from rd_events")[0]["n"], 0)

    def test_audit_never_reports_percentage_without_denominator(self):
        s = SQLiteStore(); run_adapter(s, fmv({2026: FIX}), D26)
        for row in build_audit(s): self.assertIsNone(row["cobertura_pct"]); self.assertEqual(row["denominador"], "sin verificar")

if __name__ == "__main__": unittest.main()
