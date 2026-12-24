"""Aggiunge i subappaltatori ai progetti del master.

Fonti: dataset ANAC "subappalti" (file completo + aggiornamenti mensili),
collegato tramite CIG, e "Subappaltatori gare PNRR" di Italia Domani,
collegato tramite CUP. Ogni impresa compare una volta per progetto, con
l'autorizzazione piu' recente.
"""

import csv
import io
import json
import re
import zipfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from anac_sources import ANAC_UNKNOWN_NAME, RAW_DIR, UNKNOWN_NAME, clean, contractor_name, iter_rows, list_sources

MASTER = Path("reports/master_projects.json")
MATCHES = Path("reports/national_anac_cup_cig_matches.csv")
PNRR_FILE = RAW_DIR / "pnrr_subappaltatori.zip"
SUMMARY = Path("reports/subcontractors_summary.json")
MAX_WORK_LENGTH = 120
MAX_CATEGORIES = 4


def valid_date(value, today=None):
    """Scarta le date impossibili presenti nella fonte (es. anno 2408)."""
    text = clean(value)[:10]
    try:
        day = date.fromisoformat(text)
    except ValueError:
        return ""
    limit = (today or date.today()) + timedelta(days=31)
    return text if date(2000, 1, 1) <= day <= limit else ""


def category_code(value):
    """OG3 e OG 3 sono la stessa categoria; 999 e' un segnaposto."""
    text = clean(value).upper()
    text = re.sub(r"^(OG|OS)\s*(\d)", r"\1 \2", text)
    return "" if text == "999" else text


def one_line(value):
    text = " ".join(clean(value).replace("¿", "'").split())
    return text if len(text) <= MAX_WORK_LENGTH else text[: MAX_WORK_LENGTH - 1].rstrip() + "…"


def load_links(path=MATCHES):
    links = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            links.setdefault(clean(row["cig"]).upper(), set()).add(clean(row["cup"]).upper())
    return links


def read_pnrr(path=PNRR_FILE):
    if not Path(path).exists():
        print(f"::warning::File assente, subappaltatori PNRR non aggiornati: {path}")
        return
    with zipfile.ZipFile(path) as archive:
        with archive.open(archive.namelist()[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
            for row in csv.DictReader(text, delimiter=";"):
                yield {
                    "cup": clean(row["CUP"]).upper(),
                    "cig": clean(row["CIG"]).upper(),
                    "tax_code": clean(row["Codice Fiscale/P.IVA Sub-Appaltatore"]).upper(),
                    "name": clean(row["Denominazione Sub-Appaltatore"]),
                    "ateco": clean(row["Codice ATECO Sub-Appaltatore"]),
                }


def load_anac(links, raw_dir=RAW_DIR):
    """La versione piu' recente di ogni subappalto sostituisce le precedenti."""
    latest, names = {}, {}
    for path in list_sources("subappalti", raw_dir):
        incoming, scanned = {}, 0
        for _, row in iter_rows(path, required=("cig", "id_subappalto", "codice_fiscale")):
            scanned += 1
            tax, name = clean(row["codice_fiscale"]).upper(), clean(row.get("denominazione"))
            if tax and name:
                names[tax] = name
            cig = clean(row["cig"]).upper()
            if cig in links:
                # Solo i campi pubblicati: le righe intere non stanno in memoria.
                incoming.setdefault((cig, clean(row["id_subappalto"])), []).append((
                    tax,
                    valid_date(row.get("data_autorizzazione")),
                    category_code(row.get("cod_categoria")),
                    one_line(row.get("oggetto")),
                ))
        latest.update(incoming)
        print(f"{path.name}: righe {scanned:,} | subappalti collegati {len(incoming):,}")
    return latest, names


def recover_names(names, wanted, raw_dir=RAW_DIR):
    """Cerca tra gli aggiudicatari ANAC i nomi che il file subappalti non ha."""
    missing = {tax for tax in wanted if tax and tax not in names}
    found = {}
    if missing and (Path(raw_dir) / "aggiudicatari.zip").exists():
        for path in list_sources("aggiudicatari", raw_dir):
            for _, row in iter_rows(path):
                tax, name = clean(row["codice_fiscale"]).upper(), clean(row.get("denominazione"))
                if tax in missing and name and name.upper() != ANAC_UNKNOWN_NAME:
                    found[tax] = name
    print(f"Nomi mancanti: {len(missing):,} | recuperati dagli aggiudicatari: {len(found):,}")
    names.update(found)


def build(links, raw_dir=RAW_DIR, pnrr_path=PNRR_FILE):
    latest, names = load_anac(links, raw_dir)
    pnrr = list(read_pnrr(pnrr_path))
    for row in pnrr:
        if row["name"]:
            names.setdefault(row["tax_code"], row["name"])

    recover_names(names, {row[0] for rows in latest.values() for row in rows}, raw_dir)

    projects = {}
    for (cig, _), rows in latest.items():
        for tax, day, category, work in rows:
            if not tax:
                continue
            for cup in links[cig]:
                entry = projects.setdefault(cup, {}).setdefault(tax, {"date": "", "work": "", "categories": [], "cig": cig})
                if day >= entry["date"]:
                    entry["date"], entry["cig"] = day, cig
                    entry["work"] = work or entry["work"]
                if category and category not in entry["categories"]:
                    entry["categories"].append(category)

    for row in pnrr:
        if not row["tax_code"]:
            continue
        entry = projects.setdefault(row["cup"], {}).setdefault(row["tax_code"], {"cig": row["cig"], "source": "PNRR"})
        if not entry.get("categories") and row["ateco"]:
            entry["ateco"] = row["ateco"]

    result = {}
    for cup, companies in projects.items():
        items = []
        for tax, entry in companies.items():
            entry["categories"] = entry.get("categories", [])[:MAX_CATEGORIES]
            item = {"name": contractor_name(names.get(tax)), "tax_code": tax, **entry}
            items.append({k: v for k, v in item.items() if v})
        # Prima chi e' entrato in cantiere piu' di recente.
        items.sort(key=lambda i: i["name"])
        items.sort(key=lambda i: i.get("date", ""), reverse=True)
        result[cup] = items
    return result


def main():
    subcontractors = build(load_links())
    records = json.loads(MASTER.read_text(encoding="utf-8"))

    projects, companies, sources = 0, {}, Counter()
    for record in records:
        items = subcontractors.get(clean(record.get("cup")).upper())
        record.pop("subcontractors", None)
        if not items:
            continue
        record["subcontractors"] = items
        projects += 1
        for item in items:
            companies[item["tax_code"]] = item["name"]
            sources[item.get("source", "ANAC")] += 1

    with MASTER.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, separators=(",", ":"))
    summary = {
        "projects": projects,
        "companies": len(companies),
        "companies_without_name": sum(name == UNKNOWN_NAME for name in companies.values()),
        "rows_by_source": dict(sources),
    }
    SUMMARY.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
