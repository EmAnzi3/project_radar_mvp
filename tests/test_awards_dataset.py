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

    def test_page_reads_the_published_file(self):
        rows = {"C1": award(municipality="ROMA", description="Demolizione", published="2026-07-02"),
                "C2": award("C2", municipality="BARI", categories="OG 3", framework="1", cup="J11B22000000001")}
        projects = {"P": {"title": "Scuola", "segment": "S", "branch": "AMBIGUA", "province": "ROMA"}}
        links = defaultdict(set, {"C1": {"P"}, "C2": {"J11B22000000001"}})
        located = locate(rows.values())
        subs = {"C2": [{"name": "BETA", "tax_code": "7", "date": "2026-08-01", "categories": ["OS 1"]}]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "awards.json"
            awards.write(awards.build(rows, links, projects, located, subs), path)
            script = """
              const A = require(process.argv[1]), d = JSON.parse(require('fs').readFileSync(process.argv[2]));
              const all = A.decode(d), cigs = f => A.filter(all, f).map(a => a.cig);
              console.log(JSON.stringify({ aurelia: cigs({branch: 'Roma Aurelia'}), heavy: cigs({category: 'heavy'}), og3: cigs({category: 'OG 3'}),
                earth: cigs({category: 'earth'}), outside: cigs({link: 'outside'}), q: cigs({q: 'beta'}), noFramework: cigs({framework: 'no'}),
                newest: A.sort(all, 'date', 'desc')[0].cig, csv: A.csv(all).split('\\r\\n') }));"""
            result = json.loads(subprocess.run(["node", "-e", script, str(ROOT / "docs/awards.js"), str(path)], capture_output=True, text=True, check=True).stdout)
        self.assertEqual((result["aurelia"], result["heavy"], result["og3"], result["earth"]), (["C1"], ["C2", "C1"], ["C2"], ["C1"]))
        self.assertEqual((result["outside"], result["q"], result["noFramework"], result["newest"]), (["C2"], ["C2"], ["C1"], "C1"))
        # Una riga per impresa: 2 + 2 aggiudicatari e 1 subappaltatore, zeri iniziali della P.IVA intatti.
        self.assertEqual(len(result["csv"]), 6)
        self.assertTrue(result["csv"][1].startswith('"00123";"ALFA";"Aggiudicatario";"Bari"'))
        self.assertIn('"J11B22000000001";"No"', result["csv"][1])
        self.assertIn('"7";"BETA";"Subappaltatore"', result["csv"][3])


if __name__ == "__main__":
    unittest.main()
