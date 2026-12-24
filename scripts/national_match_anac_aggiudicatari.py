import csv
from pathlib import Path

from anac_sources import PVL_SOURCE, UNKNOWN_TAX, contractor_name, load_merged, load_pvl_awards


CIG_TARGETS = Path("reports/national_anac_cig_targets.csv")
CUP_CIG_SUMMARY = Path("reports/national_anac_cup_cig_summary.csv")

OUT = Path("reports/national_anac_cig_aggiudicatari_matches.csv")
OUT_ENRICHED = Path("reports/national_anac_operational_enriched_step1.csv")


def clean(value):
    return str(value or "").strip()


def load_cig_targets():
    if not CIG_TARGETS.exists():
        raise SystemExit(f"File CIG target non trovato: {CIG_TARGETS}")

    cigs = set()
    cig_to_cups = {}

    with CIG_TARGETS.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            cig = clean(row.get("cig"))
            if not cig:
                continue

            cigs.add(cig)
            cig_to_cups[cig] = clean(row.get("cups"))

    return cigs, cig_to_cups


def load_cup_summary():
    if not CUP_CIG_SUMMARY.exists():
        return {}

    out = {}

    with CUP_CIG_SUMMARY.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            cup = clean(row.get("cup"))
            if cup:
                out[cup] = row

    return out


def main():
    cigs, cig_to_cups = load_cig_targets()
    cup_summary = load_cup_summary()

    print(f"CIG target: {len(cigs):,}")

    merged = load_merged("aggiudicatari", cigs)
    matches = []
    seen = set()

    for cig, items in merged.items():
        for source_name, row in items:
            tax_code = clean(row.get("codice_fiscale"))
            raw_name = clean(row.get("denominazione"))
            if not raw_name and not tax_code:
                continue

            match = {
                "cig": cig,
                "cups": cig_to_cups.get(cig, ""),
                "contractor_name": contractor_name(raw_name),
                "contractor_tax_code": tax_code,
                "contractor_vat": "",
                "contractor_role": clean(row.get("ruolo")),
                "source_dataset": source_name,
            }
            key = (cig, match["contractor_name"], tax_code, match["contractor_role"])
            if key not in seen:
                seen.add(key)
                matches.append(match)

    # La pubblicita' legale interviene solo dove i file mensili non hanno nomi.
    covered = {match["cig"] for match in matches}
    pvl_awards = load_pvl_awards(cigs - covered)
    for cig, award in pvl_awards.items():
        names = award["contractors"].split(" | ")
        taxes = award["contractor_tax_codes"].split(" | ")
        for name, tax_code in zip(names, taxes):
            matches.append({
                "cig": cig,
                "cups": cig_to_cups.get(cig, ""),
                "contractor_name": contractor_name("" if name == UNKNOWN_TAX else name),
                "contractor_tax_code": "" if tax_code == UNKNOWN_TAX else tax_code,
                "contractor_vat": "",
                "contractor_role": "",
                "source_dataset": PVL_SOURCE,
            })
    print(f"CIG con aggiudicatario solo da {PVL_SOURCE}: {len(pvl_awards):,}")

    OUT.parent.mkdir(parents=True, exist_ok=True)

    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        fieldnames = [
            "cig",
            "cups",
            "contractor_name",
            "contractor_tax_code",
            "contractor_vat",
            "contractor_role",
            "source_dataset",
        ]
        writer = csv.DictWriter(f, delimiter=";", fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(matches)

    # Join leggero: ogni match CIG-aggiudicatario viene collegato ai CUP e ai metadati OpenCUP.
    enriched_rows = []

    for m in matches:
        cups = [x.strip() for x in clean(m.get("cups")).split("|") if x.strip()]

        if not cups:
            enriched_rows.append({
                **m,
                "cup": "",
                "operational_score": "",
                "primary_segment": "",
                "title": "",
                "category": "",
                "region": "",
                "province": "",
                "municipality": "",
                "value_eur": "",
                "client": "",
                "source_url": "",
            })
            continue

        for cup in cups:
            meta = cup_summary.get(cup, {})
            enriched_rows.append({
                **m,
                "cup": cup,
                "operational_score": clean(meta.get("operational_score")),
                "primary_segment": clean(meta.get("primary_segment")),
                "title": clean(meta.get("title")),
                "category": clean(meta.get("category")),
                "region": clean(meta.get("region")),
                "province": clean(meta.get("province")),
                "municipality": clean(meta.get("municipality")),
                "value_eur": clean(meta.get("value_eur")),
                "client": clean(meta.get("client")),
                "source_url": clean(meta.get("source_url")),
            })

    with OUT_ENRICHED.open("w", encoding="utf-8-sig", newline="") as f:
        fieldnames = [
            "cup",
            "cups",
            "cig",
            "contractor_name",
            "contractor_tax_code",
            "contractor_vat",
            "contractor_role",
            "operational_score",
            "primary_segment",
            "title",
            "category",
            "region",
            "province",
            "municipality",
            "value_eur",
            "client",
            "source_url",
            "source_dataset",
        ]
        writer = csv.DictWriter(f, delimiter=";", fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(enriched_rows)

    unique_contractors = {
        (
            clean(m.get("contractor_name")),
            clean(m.get("contractor_tax_code")),
            clean(m.get("contractor_vat")),
        )
        for m in matches
        if clean(m.get("contractor_name"))
    }

    print(f"Match CIG-aggiudicatario trovati: {len(matches):,}")
    print(f"Aggiudicatari unici stimati: {len(unique_contractors):,}")
    print(f"Output match: {OUT}")
    print(f"Output enriched: {OUT_ENRICHED}")


if __name__ == "__main__":
    main()

