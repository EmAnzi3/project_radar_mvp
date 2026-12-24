"""Costruisce docs/data/awards.json: i lavori pubblici aggiudicati, uno per CIG.

Il radar parte dai progetti OpenCUP e cerca chi li ha vinti; qui si parte dagli
esiti della Pubblicita' a valore legale ANAC, quindi compaiono anche i lavori
senza un progetto collegato. Va eseguito dopo la creazione dei file per
filiale: da questi ricava i progetti collegati e la filiale di ogni comune,
cosi' le assegnazioni coincidono con quelle della ricerca progetti.
"""

import csv
import gzip
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from anac_sources import PVL_FILE, RAW_DIR, UNKNOWN_NAME, clean, contractor_name, iter_rows, list_sources, parse_amount
from apply_subcontractors_to_master import build as build_subcontractors
from shard_codec import read_json

BRANCH_DIR = Path("docs/data/branches")
MUNICIPALITIES = Path("config/istat_municipalities.csv")
OUT = Path("docs/data/awards.json")
MIN_AMOUNT = 100_000
# Un affidamento diretto di lavori oltre la soglia europea e' quasi sempre una virgola sbagliata.
MAX_DIRECT_AWARD = 5_500_000
UNRESOLVED = "DA VERIFICARE"
# Colonne assenti nei file raccolti prima di questa versione.
NEW_COLUMNS = ("municipality", "province", "categories", "cup", "framework")
SOA_RE = re.compile(r"^(OG|OS) \d+(-[AB])?$")
MAX_AWARD_SUBCONTRACTORS = 20
# ANAC indica le categorie SOA solo da luglio 2026: prima si usa l'oggetto del lavoro.
GROUP_PATTERNS = {name: re.compile(pattern) for name, pattern in {
    "earth": r"demoli|scav[oi]\b|fran[ae]\b|franos|dissest|versant|paramassi|palific|micropal|movimenti? (?:di )?terra|idrogeolog|mur[oi] di (?:sostegno|contenimento)|consolidamento del (?:versant|pendio|movimento)",
    "roads": r"strad|asfalt|paviment|incroci[o ]|manto|piano viabile|infrastrutture viarie|\bpont[ei]\b|viadott|galleri|ferrovi|viabil|marciapied|rotator|ciclab|ciclopedon|carreggiat|\bs\.?[sp]\.? ?\d|barriere di sicurezza|parchegg|autostrad|svincol|cavalcavia",
    "water": r"acquedott|fognat|fognar|idric|condott|depurat|collettor|argin|\bfium|torrent|\balveo|\brio\b|opere idrauliche|oo\.? ?ii|rischio idraulic|sicurezza idraulic|metanodott|rete gas|reti gas|gasdott|fondal|sottoserviz|bacino|canale|bonifica idraulica|costier|\bport[oi]\b|banchin|dragag|scoglier|litoral|vasc[ah]e? di laminazione|\bdig[ah]",
    "waste": r"bonifica (?!idraulic)|discaric|amianto|rifiut|centro (?:comunale )?di raccolta|raccolta differenziata|sito orfano|messa in sicurezza permanente",
    "energy": r"fotovolt|cabin[ae]|media tensione|\bmt\b|linee elettric|elettrodott|rete elettric|illuminazione pubblic|eolic|idroelettric",
    "buildings": r"scuol|scolastic|edific|palestr|ospedal|allogg|immobil|restaur|facciat|municip|asilo|nido\b|caserm|impianto sportiv|museo|teatro|chiesa|copertur|fabbricat|palazz|residen|\berp\b|primaria|secondaria|infanzia|universit|uffici|cimiter|ristrutturaz",
}.items()}


def key(value):
    """Chiave di confronto: BOLZANO/BOZEN -> BOLZANO, San Remo = Sanremo."""
    text = unicodedata.normalize("NFD", clean(value).split("/")[0].upper())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", "", text)


def split_list(value):
    return [part.strip() for part in clean(value).split("|") if part.strip()]


def soa_codes(value):
    codes = (re.sub(r"^(OG|OS)\s*", r"\1 ", c.upper().replace(" -", "-").replace("- ", "-")) for c in split_list(value))
    return [c for c in dict.fromkeys(codes) if SOA_RE.match(c)]


def latest_awards(path=PVL_FILE):
    """Ultimo esito con vincitore di ogni CIG, solo lavori."""
    awards = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["kind"] == "bando" or row["nature"] != "Lavori" or not row["contractors"]:
                continue
            if float(row["amount_eur"] or 0) < MIN_AMOUNT:
                continue
            for column in NEW_COLUMNS:
                row[column] = row.get(column) or ""
            current = awards.get(row["cig"])
            if current is None or row["published"] >= current["published"]:
                awards[row["cig"]] = row
    return awards


def correct_amounts(awards, raw_dir=RAW_DIR):
    """Negli accordi con piu' imprese l'avviso puo' sommare l'importo piu' volte:
    se il file mensile ANAC riporta meno della meta', vale quello."""
    official = {}
    for path in list_sources("aggiudicazioni", raw_dir):
        for _, row in iter_rows(path):
            cig = clean(row["cig"]).upper()
            amount = parse_amount(row.get("importo_aggiudicazione")) if cig in awards else 0
            if amount >= MIN_AMOUNT:
                official[cig] = amount
    corrected = 0
    for cig, amount in official.items():
        if float(awards[cig]["amount_eur"]) >= 2 * amount:
            awards[cig]["amount_eur"] = amount
            corrected += 1
    print(f"Importi confrontati con i file ANAC: {len(official):,} | corretti: {corrected:,}")


def is_doubtful_amount(row):
    return row["kind"] == "affidamento" and float(row["amount_eur"]) > MAX_DIRECT_AWARD


def link_cups(awards, cup_zip=RAW_DIR / "cup.zip"):
    links = defaultdict(set)
    for _, row in iter_rows(cup_zip, required=("CIG", "CUP")):
        cig = clean(row["CIG"]).upper()
        if cig in awards:
            links[cig].add(clean(row["CUP"]).upper())
    for cig, row in awards.items():
        links[cig].update(split_list(row["cup"]))
    return links


def read_radar(cups, branch_dir=BRANCH_DIR):
    """Progetti collegati e filiali dei comuni, letti dai file per filiale."""
    projects, places = {}, defaultdict(Counter)
    index = read_json(branch_dir / "index.json")
    for branch in index["branches"]:
        for part in branch["files"]:
            for r in read_json(branch_dir / part["file"])["projects"]:
                # Roma e Milano hanno piu' filiali possibili: si tengono tutte.
                name = clean(r.get("branch"))
                if name == "AMBIGUA":
                    name = " | ".join(split_list(r.get("branch_candidates")))
                if name and name != "NON ASSEGNATA":
                    places[key(r.get("municipality"))][(key(r.get("province")), name)] += 1
                cup = clean(r.get("cup")).upper()
                if cup in cups:
                    projects[cup] = {
                        "title": clean(r.get("title")), "segment": clean(r.get("segment")),
                        "branch": clean(r.get("branch")), "province": key(r.get("province")),
                    }
    return projects, places


def read_municipalities(path=MUNICIPALITIES):
    """Elenco ISTAT: per codice e per nome (gli omonimi hanno piu' voci)."""
    by_code, by_name = {}, defaultdict(list)
    with Path(path).open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            item = (row["municipality"].split("/")[0], row["province"].split("/")[0], row["region"].split("/")[0])
            by_code[row["code"]] = item
            by_name[key(row["municipality"])].append(item)
    return by_code, by_name


def find_municipality(value, by_code, by_name):
    text = clean(value)
    if text.isdigit():
        # Codice regione + codice ISTAT del comune: 16072006 -> 072006.
        item = by_code.get(text[-6:].zfill(6))
        return [item] if item else []
    return by_name.get(key(text)) or by_name.get(key(text.split("-")[0])) or []


def find_branch(item, places, homonym):
    """Stessa filiale usata dal radar; altrimenti quella di tutta la provincia."""
    town, province = key(item[0]), key(item[1])
    found = places.get(town, Counter())
    same = Counter({k: n for k, n in found.items() if k[0] == province}) or (Counter() if homonym else found)
    return same.most_common(1)[0][0][1] if same else places["@" + province].most_common(1)[0][0][1] if places.get("@" + province) else UNRESOLVED


def add_province_branches(places, share=0.95):
    """Voci "@PROVINCIA" per le province servite da una sola filiale."""
    totals = defaultdict(Counter)
    for found in list(places.values()):
        for (province, branch), count in found.items():
            totals[province][branch] += count
    for province, branches in totals.items():
        branch, count = branches.most_common(1)[0]
        if province and count >= share * sum(branches.values()):
            places["@" + province][(province, branch)] = count


def locate(awards, links, projects, places, municipalities):
    """Comune -> provincia e filiale. Gli omonimi si sciolgono solo con un riscontro."""
    add_province_branches(places)
    located, doubtful, buyer_provinces = {}, {}, defaultdict(Counter)
    for cig, row in awards.items():
        found = find_municipality(row["municipality"], *municipalities)
        homonym = len(found) > 1
        if homonym:
            hints = [key(row["province"]), *(projects[c]["province"] for c in sorted(links[cig]) if c in projects)]
            found = next((m for h in hints if len(m := [i for i in found if key(i[1]) == h]) == 1), found)
        if len(found) == 1:
            located[cig] = (*found[0], find_branch(found[0], places, homonym))
            buyer_provinces[row["buyer_tax_code"]][key(found[0][1])] += 1
        else:
            doubtful[cig] = found

    for cig, found in doubtful.items():
        # Un committente locale lavora quasi sempre nella stessa provincia.
        known = buyer_provinces.get(awards[cig]["buyer_tax_code"], Counter())
        sure = [p for p, n in known.items() if n >= 0.8 * sum(known.values())]
        match = [i for i in found if key(i[1]) in sure]
        if not match and not found:
            # Comuni nuovi o soppressi, assenti dall'elenco ISTAT ma presenti nel radar.
            radar = places.get(key(awards[cig]["municipality"]), Counter())
            if radar and len({province for province, _ in radar}) == 1:
                (province, branch), _ = radar.most_common(1)[0]
                located[cig] = (clean(awards[cig]["municipality"]).title(), province.title(), "", branch)
                continue
        name = "" if clean(awards[cig]["municipality"]).isdigit() else clean(awards[cig]["municipality"]).title()
        located[cig] = (*match[0], find_branch(match[0], places, True)) if match else (name, "", "", UNRESOLVED)
    return located


def work_groups(description):
    """Tipo di lavoro dedotto dall'oggetto, quando ANAC non indica la categoria SOA."""
    text = re.sub(r"segnaletica (?:stradale|orizzontale|verticale)", "", clean(description).lower())
    return [name for name, pattern in GROUP_PATTERNS.items() if pattern.search(text)]


class Table:
    """Valori ripetuti (committenti, comuni...) salvati una volta sola."""

    def __init__(self):
        self.values, self.index = [], {}

    def add(self, value):
        key = json.dumps(value, ensure_ascii=False)
        if key not in self.index:
            self.index[key] = len(self.values)
            self.values.append(value)
        return self.index[key]


def companies(row):
    names, taxes = row["contractors"].split(" | "), row["contractor_tax_codes"].split(" | ")
    result = []
    for i, name in enumerate(names):
        tax = taxes[i].strip() if i < len(taxes) else ""
        item = [contractor_name("" if name.strip() == "n.d." else name), "" if tax == "n.d." else tax]
        if item not in result:
            result.append(item)
    return result


def build(awards, links, projects, located, subcontractors):
    company, buyer, place, category, project = Table(), Table(), Table(), Table(), Table()
    rows = []
    for cig, row in sorted(awards.items(), key=lambda kv: (kv[1]["published"], kv[0])):
        codes = soa_codes(row["categories"])
        linked = sorted(c for c in links[cig] if c in projects)
        subs = [
            [company.add([s["name"], s["tax_code"]]), s.get("date", ""), " | ".join(s.get("categories", []))]
            for s in subcontractors.get(cig, [])[:MAX_AWARD_SUBCONTRACTORS]
        ]
        rows.append([
            row["published"], cig, round(float(row["amount_eur"])), row["description"],
            [company.add(c) for c in companies(row)], buyer.add(row["buyer"]),
            place.add(list(located[cig])),
            [category.add(c) for c in codes],
            [project.add([c, projects[c]["title"][:140], projects[c]["segment"], projects[c]["branch"]]) for c in linked],
            row["notice_id"], 1 if row["framework"] == "1" else 0, subs,
            "" if linked else " ".join(sorted(links[cig])[:2]),
            [] if codes else work_groups(row["description"]),
            1 if is_doubtful_amount(row) else 0,
        ])
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "first_date": min(r[0] for r in rows), "last_date": max(r[0] for r in rows),
        "min_amount": MIN_AMOUNT, "count": len(rows),
        "fields": ["date", "cig", "amount", "description", "companies", "buyer", "place", "categories",
                   "projects", "notice", "framework", "subcontractors", "other_cups", "deduced_groups", "doubtful_amount"],
        "companies": company.values, "buyers": buyer.values, "places": place.values,
        "categories": category.values, "projects": project.values, "rows": rows,
    }


def write(data, path=OUT):
    """Una voce per riga, dalla piu' vecchia: git salva solo le righe nuove."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    parts = []
    for name, value in data.items():
        body = "[\n" + ",\n".join(map(dump, value)) + "\n]" if isinstance(value, list) and name != "fields" else dump(value)
        parts.append(f"{dump(name)}:{body}")
    Path(path).write_text("{" + ",\n".join(parts) + "}\n", encoding="utf-8")


def main():
    if not PVL_FILE.exists():
        # Fonte integrativa: senza file resta pubblicata la versione precedente.
        print(f"::warning::File assente, lavori aggiudicati non aggiornati: {PVL_FILE}")
        return
    awards = latest_awards()
    if sum(not row["municipality"] for row in awards.values()) > len(awards) * 0.2:
        print("::warning::Comune mancante in troppi esiti: rifare la raccolta con --from-date. Lavori aggiudicati non aggiornati")
        return
    correct_amounts(awards)
    links = link_cups(awards)
    projects, places = read_radar({c for cups in links.values() for c in cups})
    located = locate(awards, links, projects, places, read_municipalities())
    subcontractors = build_subcontractors({cig: {cig} for cig in awards})
    data = build(awards, links, projects, located, subcontractors)
    write(data)

    unresolved = sum(place[3] == UNRESOLVED for place in located.values())
    print(json.dumps({
        "awards": data["count"], "outside_radar": sum(not r[8] for r in data["rows"]),
        "companies": len(data["companies"]), "without_branch": unresolved,
        "companies_without_name": sum(c[0] == UNKNOWN_NAME for c in data["companies"]),
        "with_soa": sum(bool(r[7]) for r in data["rows"]), "with_deduced_type": sum(bool(r[13]) for r in data["rows"]), "with_subcontractors": sum(bool(r[11]) for r in data["rows"]),
        "size_mb": round(OUT.stat().st_size / 1e6, 1),
    }, indent=2))


if __name__ == "__main__":
    main()
