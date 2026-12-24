import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import shard_codec as codec

AWARD = {
    "cig": "9884598450", "contractors": "ALFA S.R.L. (MANDATARIA) | BETA & C.", "contractor_tax_codes": "1 | 2",
    "award_amount_eur": "3675474.68", "award_share_pct": "11.4", "award_date": "2026-10-24",
}


def full(data, branch="Lucca"):
    return codec.decode_record(data, branch)


def samples():
    base = {"cup": "G11B22001380009", "title": "CICLOVIA", "municipality": "LUCCA", "province": "LUCCA", "region": "TOSCANA"}
    plain = full({**base, "project_value": 11000000.0, "maps_precision": "named_poi", "maps_query": "L'ISOLA (A*B)! ~È, Italia"})
    street = full({**base, "address": "VIA ROMA", "maps_precision": "street_without_number"})
    awarded = full({**base, "project_value": "32293480.0", "awards": [AWARD, {**AWARD, "cig": "B", "contractors": "GAMMA"}]})
    # Valori diversi da quelli ricavabili: devono sopravvivere identici.
    odd = {**awarded, "cup": "X", "cup_year": None, "source_url": "https://altro", "award_weight": "Altro",
           "commercial_score": 0, "branch": "Pisa", "branch_candidates": "Pisa | Lucca",
           "change_status": "new", "change_badges": ["Nuovo nel radar"], "campo_futuro": {"a": 1}}
    return [plain, street, awarded, odd]


class ShardCodecTest(unittest.TestCase):
    def container(self):
        return {"generated_at_utc": "t", "branch": "Lucca", "slug": "Lucca", "count": 4, "projects": samples()}

    def test_round_trip_is_lossless(self):
        original = self.container()
        encoded = json.loads(codec.compact_json(codec.encode_container(original)))
        self.assertEqual(codec.decode_container(encoded), original)
        self.assertLess(len(codec.compact_json(encoded)), len(codec.compact_json(original)) * 0.6)

    def test_derived_values(self):
        awarded = samples()[2]
        self.assertEqual(awarded["contractors_summary"], "ALFA S.R.L. (MANDATARIA) + altri 2 OE")
        self.assertEqual(awarded["award_weight"], "Lotto rilevante")
        self.assertEqual(awarded["id"], "ANAC::G11B22001380009::9884598450")
        self.assertEqual(awarded["cup_year"], 2022)

    def test_file_round_trip_and_other_json_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.json"
            for payload in (self.container(), {"branches": [], "unique_records": 1}, [{"cup": "A"}]):
                codec.write_json(path, payload)
                self.assertEqual(codec.read_json(path), payload)

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(ValueError):
            codec.decode_container({"format": 3, "branch": "A", "projects": []})

    @unittest.skipUnless(shutil.which("node"), "node non disponibile")
    def test_browser_reader_matches_python(self):
        script = (
            f"const c=require({json.dumps(str(ROOT / 'docs' / 'shard_codec.js'))});"
            "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>"
            "process.stdout.write(JSON.stringify(c.decodeContainer(JSON.parse(s)).projects)));"
        )
        payload = codec.compact_json(codec.encode_container(self.container()))
        result = subprocess.run(["node", "-e", script], input=payload, capture_output=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(result.stdout), samples())


if __name__ == "__main__":
    unittest.main()
