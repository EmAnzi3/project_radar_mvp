import http.client
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import anac_sources as src
import fetch_anac_pvl as pvl


def notice(items, **extra):
    return {"idAvviso": "N1", "dataPubblicazione": "2026-12-24T07:00:00+00:00", "templates": [{"template": {"sections": [
        {"name": "SEZ. A - Committente", "fields": {"soggetti_sa": [{"denominazione_amministrazione": "COMUNE", "codice_fiscale": "9"}]}},
        {"name": "SEZ. C - Oggetto", "items": items}]}}], **extra}


class PvlTest(unittest.TestCase):
    def test_flatten_award(self):
        item = {"cig": "bd8bb3742a", "natura_principale": "Lavori", "valore_offerta_vincente": 154533.09, "aggiudicatari": [
            {"importo": 154533.09, "soggetti": [{"denominazione": "ALFA | SRL ", "codice_fiscale": "1"}, {"denominazione": "BETA"}]}]}
        (row,) = pvl.flatten(notice([item, {"cig": "SENZAVINC", "valore_offerta_vincente": 0.0}]), "esito")
        self.assertEqual((row["cig"], row["published"], row["amount_eur"]), ("BD8BB3742A", "2026-12-24", 154533.09))
        self.assertEqual((row["contractors"], row["contractor_tax_codes"]), ("ALFA / SRL | BETA", "1 | n.d."))

    def test_place_category_cup_and_framework(self):
        item = {"cig": "A", "valore_affidamento": 1.0, "aggiudicatari_ad": [{"soggetti": [{"denominazione": "G"}]}],
                "descrizione": "Ponte - cup d71b19000550004 - " + "x" * 300, "luogo_istat": "SARNANO", "luogo_nuts": "Macerata",
                "categorie": [{"codice": "OG 3"}, {"codice": "OG 2"}, {"codice": "OG 3"}], "accordo_quadro": "Accordo quadro, senza riapertura"}
        (row,) = pvl.flatten(notice([item]), "affidamento")
        self.assertEqual((row["municipality"], row["province"], row["categories"]), ("SARNANO", "Macerata", "OG 3 | OG 2"))
        self.assertEqual((row["cup"], row["framework"]), ("D71B19000550004", "1"))
        (row,) = pvl.flatten(notice([{**item, "descrizione": "x", "accordo_quadro": "Nulla", "categorie": None}]), "affidamento")
        self.assertEqual((row["cup"], row["framework"], row["categories"]), ("", "", ""))

    def test_direct_award_and_exclusions(self):
        item = {"cig": "A", "valore_affidamento": 120130.0, "aggiudicatari_ad": [{"importo": 120130.0, "soggetti": [{"denominazione": "G"}]}]}
        self.assertEqual([r["amount_eur"] for r in pvl.flatten(notice([item]), "affidamento")], [120130.0])
        self.assertEqual(list(pvl.flatten(notice([{**item, "comunicazione_annullamento_revoca": "Altro"}]), "affidamento")), [])
        self.assertEqual(list(pvl.flatten(notice([item], oscurato=True), "affidamento")), [])

    def test_pagination_follows_token(self):
        pages = [{"content": [{"idAvviso": f"{p}-{i}"} for i in range(n)], "lastPaginationToken": f"t{p}"} for p, n in enumerate((100, 40, 65))] + [{"content": None}]
        calls = []

        def get(params):
            calls.append(params.get("tokenPaginazione"))
            return pages[len(calls) - 1]

        self.assertEqual(len(pvl.fetch_window("esito", date(2026, 1, 1), date(2026, 1, 7), get)), 205)
        self.assertEqual(calls, [None, "t0", "t1", "t2"])

    def test_exact_multiple_ends_with_null_page(self):
        full = {"content": [{"idAvviso": str(i)} for i in range(100)], "count": 100.0, "lastPaginationToken": "t"}
        pages = iter([full, {"content": None, "count": None, "lastPaginationToken": None}])
        self.assertEqual(len(pvl.fetch_window("esito", date(2026, 1, 1), date(2026, 1, 7), lambda p: next(pages))), 100)

    def test_incomplete_list_is_rejected(self):
        full = {"content": [{"idAvviso": str(i)} for i in range(100)], "count": 500.0, "lastPaginationToken": "t"}
        pages = iter([full, {"content": None, "count": None, "lastPaginationToken": None}])
        with self.assertRaises(RuntimeError):
            pvl.fetch_window("esito", date(2026, 1, 1), date(2026, 1, 7), lambda p: next(pages))

    def test_error_page_is_not_an_empty_result(self):
        with self.assertRaises(RuntimeError):
            pvl.fetch_window("esito", date(2026, 1, 1), date(2026, 1, 7), lambda params: {"errore": "x"})

    def test_truncated_response_is_retried(self):
        answers = [http.client.IncompleteRead(b""), io.BytesIO(b'{"content": []}')]
        with mock.patch.object(pvl.time, "sleep"), mock.patch.object(pvl.urllib.request, "urlopen", side_effect=answers):
            self.assertEqual(pvl.request({}), {"content": []})

    def test_refusal_is_not_retried(self):
        refusal = pvl.urllib.error.HTTPError("u", 403, "no", {}, None)
        with mock.patch.object(pvl.time, "sleep"), mock.patch.object(pvl.urllib.request, "urlopen", side_effect=refusal) as call:
            with self.assertRaises(pvl.urllib.error.HTTPError):
                pvl.request({})
        self.assertEqual(call.call_count, 1)

    def test_latest_award_per_cig(self):
        def row(kind, day, name, notice_id):
            return {**{f: "" for f in pvl.FIELDS}, "kind": kind, "published": day, "contractors": name, "cig": "A", "notice_id": notice_id}

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pvl.csv.gz"
            rows = [row("esito", "2026-01-02", "VECCHIA", "1"), row("affidamento", "2026-03-02", "NUOVA", "2"), row("bando", "2026-05-02", "", "3")]
            pvl.write_rows(path, {(r["notice_id"], r["cig"]): r for r in rows})
            self.assertEqual(len(pvl.read_rows(path)), 3)
            self.assertEqual(src.load_pvl_awards({"A", "B"}, path)["A"]["contractors"], "NUOVA")
            self.assertEqual(src.load_pvl_awards({"B"}, path), {})


if __name__ == "__main__":
    unittest.main()
