import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_awards_dataset as awards


def award(cig="C1", **extra):
    return {"cig": cig, "kind": "esito", "published": "2026-07-01", "amount_eur": "250000.4", "description": "Lavori", "contractors": "ALFA | n.d.",
            "contractor_tax_codes": "00123 | 9", "buyer": "ENTE", "buyer_tax_code": "B", "notice_id": "N", "municipality": "LIVO",
            "province": "", "categories": "", "cup": "", "framework": "", **extra}


PLACES = {"LIVO": {("COMO", "Lecco"): 9, ("TRENTO", "Trento"): 7}, "COMO": {("COMO", "Lecco"): 50}, "TRENTO": {("TRENTO", "Trento"): 50},
          "ROMA": {("ROMA", "Roma Aurelia | Roma Nomentana"): 5}, "BARI": {("BARI", "Bari"): 5}}


def places():
    return defaultdict(Counter, {town: Counter(found) for town, found in PLACES.items()})


def locate(rows, projects=None, links=None):
    municipalities = awards.read_municipalities(ROOT / "config/istat_municipalities.csv")
    return awards.locate({r["cig"]: r for r in rows}, defaultdict(set, links or {}), projects or {}, places(), municipalities)


class PlaceTest(unittest.TestCase):
    def test_homonym_needs_evidence(self):
        self.assertEqual(locate([award()])["C1"], ("Livo", "", "", awards.UNRESOLVED))
        self.assertEqual(locate([award(province="Trento")])["C1"][3], "Trento")
        self.assertEqual(locate([award()], {"P": {"province": "COMO"}}, {"C1": {"P"}})["C1"][3], "Lecco")
        self.assertEqual(locate([award(), award("C2", municipality="COMO")])["C1"][3], "Lecco")

    def test_istat_code_spelling_and_multiple_branches(self):
        self.assertEqual(locate([award(municipality="16072006")])["C1"], ("Bari", "Bari", "Puglia", "Bari"))
        self.assertEqual(locate([award(municipality="ROMA")])["C1"][3], "Roma Aurelia | Roma Nomentana")
        # Comune senza progetti nel radar: vale la filiale unica della provincia.
        self.assertEqual(locate([award(municipality="CANTU'")])["C1"][3], "Lecco")
        self.assertEqual(locate([award(municipality="99999999")])["C1"], ("", "", "", awards.UNRESOLVED))


class DatasetTest(unittest.TestCase):
    def test_soa_and_deduced_type(self):
        self.assertEqual(awards.soa_codes("OG3 | OS 12 - A | FS | 999 | OG 3"), ["OG 3", "OS 12-A"])
        self.assertEqual(awards.work_groups("Rifacimento asfalti e fognatura"), ["roads", "water"])
        self.assertEqual(awards.work_groups("Segnaletica stradale orizzontale"), [])

    def test_wrong_decimal_in_direct_award(self):
        self.assertTrue(awards.is_doubtful_amount(award(kind="affidamento", amount_eur="2651097501.35")))
        self.assertFalse(awards.is_doubtful_amount(award(amount_eur="2651097501.35")))

    def test_repeated_amount_uses_anac_file(self):
        rows = {"C1": award(amount_eur="800000"), "C2": award("C2", amount_eur="300000")}
        with mock.patch.object(awards, "list_sources", return_value=["x"]), mock.patch.object(awards, "iter_rows", return_value=[
                ("x", {"cig": "C1", "importo_aggiudicazione": "200000.0"}), ("x", {"cig": "C2", "importo_aggiudicazione": "149.99"})]):
            awards.correct_amounts(rows)
        self.assertEqual((rows["C1"]["amount_eur"], rows["C2"]["amount_eur"]), (200000.0, "300000"))

    def test_award_goes_to_project_or_place(self):
        rows = [award(municipality="ROMA"), award("C2", municipality="ROMA"), award("C3")]
        located, projects = locate(rows), {"P": {"province": "ROMA", "slugs": {"Lecco"}}}
        links = defaultdict(set, {"C2": {"P"}})
        self.assertEqual(awards.target_slugs("C1", links, projects, located), {"AMBIGUA", "Roma_Aurelia", "Roma_Nomentana"})
        self.assertEqual(awards.target_slugs("C2", links, projects, located), {"Lecco"})
        self.assertEqual(awards.target_slugs("C3", links, projects, located), {"NON_ASSEGNATA"})

    def test_waste_works_use_the_radar_segment(self):
        rows = {"C1": award(municipality="BARI", categories="OG 12"), "C2": award("C2", municipality="BARI", description="Rimozione amianto")}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "X.json"
            awards.write(awards.build(rows, defaultdict(set), {}, locate(rows.values()), {}, {}), path)
            script = "const A=require(process.argv[1]);console.log(A.merge([],JSON.parse(require('fs').readFileSync(process.argv[2]))).map(r=>r.segment).join())"
            out = subprocess.run(["node", "-e", script, str(ROOT / "docs/awards.js"), str(path)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "Bonifiche e gestione rifiuti,Bonifiche e gestione rifiuti")

    def test_page_merges_projects_and_works(self):
        rows = {"C1": award(description="Demolizione"), "C2": award("C2", municipality="BARI", categories="OG 3", framework="1", cup="J11B22000000001"),
                "C3": award("C3", published="2026-07-09", municipality="ROMA", contractors="GAMMA", contractor_tax_codes="8"),
                "C4": award("C4", kind="affidamento", amount_eur="9000000000", municipality="BARI")}
        projects = {"P": {"province": "ROMA", "slugs": {"X"}}, "Q": {"province": "ROMA", "slugs": {"X"}}}
        links = defaultdict(set, {"C1": {"P"}, "C2": {"J11B22000000001"}, "C3": {"P", "Q"}})
        subs = {"C2": [{"name": "BETA", "tax_code": "7", "date": "2026-08-01", "categories": ["OS 1"]}]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "X.json"
            awards.write(awards.build(rows, links, projects, locate(rows.values()), {"BARI": "BARI"}, subs), path)
            script = """
              const A = require(process.argv[1]), d = JSON.parse(require('fs').readFileSync(process.argv[2]));
              const projects = [{cup: 'P', title: 'Asfalti', project_value: '900000.0', awards: [{cig: 'C1', contractors: 'ALFA SPA', contractor_tax_codes: '00123', award_date: '2026-06-01'}], anac_level: 'confirmed'},
                {cup: 'Q', title: 'Scuola', project_value: '100000', anac_level: 'none'}, {cup: 'Z', title: 'Rifacimento fognatura'}];
              const all = A.merge(projects, d);
              console.log(JSON.stringify({ all, types: all.map(r => A.types(r)), since: A.since('2026-12-24', 7),
                csv: A.companiesCsv(all).split('\\r\\n'), recent: A.companiesCsv(all, '2026-07-05').split('\\r\\n') }));"""
            r = json.loads(subprocess.run(["node", "-e", script, str(ROOT / "docs/awards.js"), str(path)], capture_output=True, text=True, check=True).stdout)
        p, q, z, c2, c4 = r["all"]
        # L'esito gia' presente non viene duplicato ne' modificato, quello mancante si aggiunge.
        self.assertEqual([(a["cig"], a["contractors"], a["award_date"]) for a in p["awards"]], [("C3", "GAMMA", "2026-07-09"), ("C1", "ALFA SPA", "2026-06-01")])
        self.assertEqual((p["anac_level"], p["latest_notice"], p["latest_amount"]), ("confirmed", "2026-07-09", 250000))
        self.assertEqual((q["contractors"], q["anac_level"]), ("GAMMA", "review"))
        self.assertNotIn("latest_notice", z)
        self.assertEqual((c2["record_type"], c2["segment"], c2["province"], c2["cup"], c2["subcontractors"][0]["name"]),
                         ("work", "Lavori pubblici strade", "BARI", "J11B22000000001", "BETA"))
        self.assertEqual((c4["project_value"], c4["anac_level"]), ("", "review"))
        self.assertEqual(r["types"], [["roads"], ["buildings"], ["water"], ["roads"], []])
        self.assertEqual(r["since"], "2026-12-18")
        self.assertTrue(r["csv"][2].startswith('"00123";"ALFA SPA";"Aggiudicatario"'))
        # Con un periodo restano solo i contratti e i subappalti di quel periodo.
        self.assertEqual([line.split(";")[1] for line in r["recent"][1:]], ['"GAMMA"', '"GAMMA"', '"BETA"'])


if __name__ == "__main__":
    unittest.main()
