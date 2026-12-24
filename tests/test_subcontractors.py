import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import apply_subcontractors_to_master as subs

FIELDS = ["cig", "id_subappalto", "data_autorizzazione", "oggetto", "cod_categoria", "codice_fiscale", "denominazione"]
PNRR = ["CUP", "CIG", "Codice Fiscale/P.IVA Sub-Appaltatore", "Denominazione Sub-Appaltatore", "Codice ATECO Sub-Appaltatore"]


def write_zip(folder, name, day, fields, rows):
    text = io.StringIO()
    writer = csv.writer(text, delimiter=";")
    writer.writerow(fields)
    writer.writerows(rows)
    with zipfile.ZipFile(Path(folder) / name, "w") as z:
        z.writestr(zipfile.ZipInfo(name.replace(".zip", ".csv"), (*day, 0, 0, 0)), text.getvalue())


class SubcontractorsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        write_zip(self.dir, "subappalti.zip", (2026, 1, 15), FIELDS, [
            ["G1", "1", "2024-01-10", "SCAVI", "OG3", "111", "ALFA"],
            ["G1", "2", "2025-05-01", "POSA", "OS 23", "111", ""],
            ["G1", "3", "2408-08-08", "X", "999", "222", ""],
            ["G1", "4", "2025-01-01", "ERRATO", "OG 1", "333", "GAMMA"],
            ["G1", "6", "", "", "", "666", ""],
            ["G1", "7", "", "", "", "777", ""],
            ["ALTRO", "5", "2025-01-01", "Y", "OG 1", "222", "BETA"],
        ])
        write_zip(self.dir, "20260401-subappalti_csv.zip", (2026, 4, 2), FIELDS, [["G1", "4", "2026-03-01", "CORRETTO", "OG 1", "444", "DELTA"]])
        write_zip(self.dir, "aggiudicatari.zip", (2026, 1, 15), ["cig", "id_aggiudicazione", "codice_fiscale", "denominazione"], [["Z", "1", "666", "ZETA"], ["Z", "1", "777", "IMPRESA INESISTENTE"]])
        write_zip(self.dir, "pnrr.zip", (2026, 11, 16), PNRR, [["C1", "G1", "111", "ALFA SRL", "43.12.00"], ["C1", "", "555", "EPSILON", "43.12.00"], ["FUORI", "", "9", "Z", ""]])
        self.result = subs.build({"G1": {"C1", "C2"}}, self.dir, self.dir / "pnrr.zip")

    def test_one_entry_per_company_with_latest_authorization(self):
        alfa = next(i for i in self.result["C1"] if i["tax_code"] == "111")
        self.assertEqual(alfa, {"name": "ALFA", "tax_code": "111", "date": "2025-05-01", "work": "POSA", "categories": ["OG 3", "OS 23"], "cig": "G1"})

    def test_update_replaces_previous_version(self):
        taxes = [i["tax_code"] for i in self.result["C2"]]
        self.assertIn("444", taxes)
        self.assertNotIn("333", taxes)
        self.assertEqual(taxes[0], "444")

    def test_name_recovered_and_impossible_date_removed(self):
        beta = next(i for i in self.result["C2"] if i["tax_code"] == "222")
        self.assertEqual(beta["name"], "BETA")
        self.assertNotIn("date", beta)
        self.assertNotIn("categories", beta)

    def test_name_recovered_from_award_winners(self):
        names = {i["tax_code"]: i["name"] for i in self.result["C2"]}
        self.assertEqual((names["666"], names["777"]), ("ZETA", "Denominazione non disponibile"))

    def test_pnrr_only_company(self):
        epsilon = next(i for i in self.result["C1"] if i["tax_code"] == "555")
        self.assertEqual(epsilon, {"name": "EPSILON", "tax_code": "555", "source": "PNRR", "ateco": "43.12.00"})

    def test_dates(self):
        self.assertEqual(subs.valid_date("2026-12-01", date(2026, 12, 24)), "2026-12-01")
        self.assertEqual(subs.valid_date("2027-07-01", date(2026, 12, 24)), "")

    @unittest.skipUnless(shutil.which("node"), "node non disponibile")
    def test_browser_box(self):
        script = (
            f"const s=require({json.dumps(str(ROOT / 'docs' / 'subcontractors.js'))});"
            "const r={subcontractors:JSON.parse(process.argv[1])};"
            "console.log(JSON.stringify([s.detailsHtml(r,x=>x),s.isRecent(r,Date.parse('2026-06-01')),s.isRecent(r,Date.parse('2027-06-01')),"
            "s.exportText(r,'tax_code'),s.detailsHtml({},x=>x)]))"
        )
        out = subprocess.run(["node", "-e", script, json.dumps(self.result["C1"])], capture_output=True, encoding="utf-8", check=True)
        html, recent, old, export, empty = json.loads(out.stdout)
        self.assertIn("Subappaltatori (6) - ultimo 01/03/2026", html)
        self.assertIn("Strade e ponti, Demolizioni", html)
        self.assertIn("Scavi e preparazione cantiere · Fonte: PNRR", html)
        self.assertEqual((recent, old, empty), (True, False, ""))
        self.assertTrue(export.startswith("444 | 111"))


if __name__ == "__main__":
    unittest.main()
