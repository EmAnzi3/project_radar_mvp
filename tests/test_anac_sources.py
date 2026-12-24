import csv
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import anac_sources as src
import apply_monthly_delta as delta
import build_master_dataset as master
import check_anac_sources as check
import national_build_anac_relevant_awards as relevant

FIELDS = ["cig", "id_aggiudicazione", "denominazione", "codice_fiscale"]


def write_zip(folder, name, day, rows):
    text = io.StringIO()
    writer = csv.DictWriter(text, FIELDS, delimiter=";")
    writer.writeheader()
    writer.writerows(dict(zip(FIELDS, r)) for r in rows)
    with zipfile.ZipFile(Path(folder) / name, "w") as z:
        z.writestr(zipfile.ZipInfo(name.replace(".zip", ".csv"), (*day, 0, 0, 0)), text.getvalue())


class AnacSourcesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def names(self, cigs):
        merged = src.load_merged("aggiudicatari", cigs, self.dir)
        return {c: sorted(r["denominazione"] for _, r in v) for c, v in merged.items()}

    def test_delta_adds_corrects_and_replaces_placeholder(self):
        write_zip(self.dir, "aggiudicatari.zip", (2026, 1, 23), [("A", "1", "VECCHIA", "1"), ("A", "2", "ALTRA", "2")])
        write_zip(self.dir, "20260401-aggiudicatari_csv.zip", (2026, 4, 2), [("A", "1", "NUOVA", "3"), ("B", "-1", "PROVVISORIA", "4")])
        write_zip(self.dir, "20260501-aggiudicatari_csv.zip", (2026, 5, 2), [("B", "9", "DEFINITIVA", "5"), ("X", "7", "FUORI", "6")])
        write_zip(self.dir, "20251201-aggiudicatari_csv.zip", (2025, 12, 2), [("A", "1", "SUPERATA", "7")])
        self.assertEqual(self.names({"A", "B"}), {"A": ["ALTRA", "NUOVA"], "B": ["DEFINITIVA"]})

    def _sources(self, months):
        for dataset in ("cup", *src.DATASETS):
            day = (2026, 12, 3) if dataset == "cup" else (2026, 1, 20)
            write_zip(self.dir, f"{dataset}.zip", day, [("A", "1", "N", "1")])
        for month in months:
            for dataset in src.DATASETS:
                write_zip(self.dir, f"2026{month:02d}01-{dataset}_csv.zip", (2026, month, 2), [("A", "1", "N", "1")])

    def test_freshness_blocks_stale_files(self):
        self._sources([])
        self.assertEqual(len(check.inspect(self.dir)["errors"]), 2)

    def test_freshness_blocks_missing_month(self):
        self._sources([10, 12])
        self.assertTrue(any("manca un mese" in e for e in check.inspect(self.dir)["errors"]))

    def test_freshness_accepts_aligned_files(self):
        self._sources([10, 11, 12])
        self.assertEqual(check.inspect(self.dir)["errors"], [])

    def test_amounts_and_names(self):
        for text, expected in {"52000000.0": 52e6, "27643919.88": 27643919.88, "1.234.567,89": 1234567.89, "1.234.567": 1234567, "": 0}.items():
            self.assertEqual(src.parse_amount(text), expected)
        self.assertEqual(src.contractor_name("IMPRESA INESISTENTE"), src.UNKNOWN_NAME)
        self.assertEqual(src.contractor_name("A | B"), "A / B")


class PublishedAwardsTest(unittest.TestCase):
    def test_tax_codes_follow_names(self):
        base = {"cup": "C", "cig": "G", "value_eur": "1000000.0", "award_amount_eur": "500000", "award_result": "AGGIUDICATA"}
        rows = [
            {**base, "contractor_name": "SEIR", "contractor_tax_code": "999", "contractor_role": "MANDANTE"},
            {**base, "contractor_name": "SENZA", "contractor_tax_code": ""},
            {**base, "contractor_name": "CISAF", "contractor_tax_code": "001"},
        ]
        captured = {}
        saved = relevant.load_rows, relevant.write_awards_html, relevant.OUT_CSV, relevant.OUT_ANOMALIES_CSV
        with tempfile.TemporaryDirectory() as tmp:
            relevant.load_rows = lambda: rows
            relevant.write_awards_html = lambda path, title, items, **k: captured.setdefault(title, items)
            relevant.OUT_CSV, relevant.OUT_ANOMALIES_CSV = Path(tmp) / "a.csv", Path(tmp) / "b.csv"
            try:
                relevant.main()
            finally:
                relevant.load_rows, relevant.write_awards_html, relevant.OUT_CSV, relevant.OUT_ANOMALIES_CSV = saved
        award = next(items[0] for items in captured.values() if items)
        self.assertEqual(award["contractors"], "SEIR (MANDANTE) | SENZA | CISAF")
        self.assertEqual(award["contractor_tax_codes"], "999 | n.d. | 001")

        project = master.group_projects([{**master.normalize(award, "x"), "has_anac": True}])[0]
        self.assertEqual(project["awards"][0]["award_amount_eur"], "500000.0")

    def test_format_fix_is_not_a_project_change(self):
        old = {"awards": [{"cig": "G", "contractors": "B | A | IMPRESA INESISTENTE", "contractor_tax_codes": "1 | 2"}]}
        new = {"awards": [{"cig": "G", "contractors": "A | B | Denominazione non disponibile", "contractor_tax_codes": "2 | 1 | n.d.", "award_amount_eur": "5"}]}
        self.assertEqual(delta.record_signature(old), delta.record_signature(new))
        new["awards"][0]["contractors"] = "A | C"
        self.assertNotEqual(delta.record_signature(old), delta.record_signature(new))


if __name__ == "__main__":
    unittest.main()
