"""Formato compatto (v2) dei file per filiale pubblicati in docs/data/branches.

Un campo viene scritto solo se il suo valore e' diverso da quello ricavabile
dagli altri campi. La lettura ricostruisce il record completo, quindi nessun
dato va perso. I file nel vecchio formato restano leggibili.

La stessa logica e' in docs/shard_codec.js: ogni modifica va fatta in entrambi
(tests/test_shard_codec.py confronta i due risultati).
"""

import json
from pathlib import Path
from urllib.parse import quote_plus

FORMAT = 2
OPENCUP_URL = "https://www.opencup.gov.it/portale/progetto/-/cup/"
MAPS_URL = "https://www.google.com/maps/search/?api=1&query="

LEVEL_LABELS = {
    "none": "Nessun match ANAC",
    "technical": "CIG ANAC collegato",
    "small": "Affidamento ANAC <100k",
    "review": "ANAC da verificare",
    "confirmed": "Aggiudicatario ANAC >=100k",
}
MAPS_SOURCE = {
    "named_poi": "project_title",
    "named_poi_with_street": "project_title+opencup_address",
}
MAPS_CONFIDENCE = {
    "street_without_number": "medium",
    "named_poi": "medium_high",
}


def number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def award_weight(award, row):
    amount, value = number(award["award_amount_eur"]), number(row["project_value"])
    if not amount or not value:
        return ""
    ratio = amount / value
    if ratio >= 0.5:
        return "Appalto principale / molto rilevante"
    if ratio >= 0.1:
        return "Lotto rilevante"
    if ratio >= 0.01:
        return "Lotto / servizio significativo"
    return "Affidamento minore"


def text(_):
    return ""


def zero(_):
    return 0


def const(value):
    return lambda _: value


def first_award(field):
    return lambda r: r["awards"][0][field] if r["awards"] else ""


def contractors_summary(r):
    names = []
    for award in r["awards"]:
        for name in award["contractors"].split("|"):
            name = name.strip()
            if name and name not in names:
                names.append(name)
    if not names:
        return ""
    return names[0] + (f" + altri {len(names) - 1} OE" if len(names) > 1 else "")


def cup_year(r):
    year = r["cup"][4:6]
    if len(year) < 2 or not (year.isascii() and year.isdigit()):
        return None
    return int(year) + (2000 if int(year) <= 40 else 1900)


def record_id(r):
    if r["has_anac"]:
        return f"ANAC::{r['cup']}::{r['cig']}"
    return f"OPENCUP::{r['cup']}"


def level_detail(r):
    level = r["anac_level"]
    if level == "confirmed":
        return f"{r['anac_confirmed_awards_count']} affidamento/i ANAC coerente/i con importo >=100k."
    if level == "small":
        return f"{r['anac_small_awards_count']} affidamento/i ANAC sotto soglia 100k."
    if level == "review":
        return "Dati ANAC presenti, ma non classificati come aggiudicatario confermato."
    if level == "technical":
        return f"{r['anac_match_cig_count']} CIG collegato/i al CUP nei dati ANAC."
    return ""


def maps_query(r):
    parts = [r["address"], r["municipality"], r["province"], r["region"], "Italia"]
    return ", ".join(p for p in parts if p)


# Ogni regola puo' usare solo campi che la precedono nell'elenco.
AWARD_RULES = [
    ("cig", lambda a, r: ""),
    ("contractors", lambda a, r: ""),
    ("contractor_tax_codes", lambda a, r: ""),
    ("award_amount_eur", lambda a, r: ""),
    ("award_share_pct", lambda a, r: ""),
    ("award_weight", award_weight),
    ("ratio_note", lambda a, r: ""),
    ("award_date", lambda a, r: ""),
    ("award_result", lambda a, r: "AGGIUDICATA"),
    ("award_criteria", lambda a, r: ""),
    ("included_services", lambda a, r: ""),
    ("id_aggiudicazione", lambda a, r: ""),
    ("award_source", lambda a, r: ""),
]
RULES = [
    ("cup", text),
    ("title", text),
    ("segment", const("Edilizia")),
    ("category", text),
    ("region", text),
    ("province", text),
    ("municipality", text),
    ("address", text),
    ("project_value", zero),
    ("client", text),
    ("branch", None),  # nome della filiale del file
    ("branch_candidates", lambda r: r["branch"]),
    ("branch_confidence", const("alta")),
    ("branch_assignment_method", const("exact_or_alias_province")),
    ("awards", lambda r: []),
    ("awards_count", lambda r: len(r["awards"])),
    ("has_anac", lambda r: bool(r["awards"])),
    ("source", lambda r: "ANAC" if r["has_anac"] else "OpenCUP"),
    ("sources", lambda r: ["OpenCUP", "ANAC"] if r["has_anac"] else ["OpenCUP"]),
    ("cig", first_award("cig")),
    ("contractors", first_award("contractors")),
    ("contractor_tax_codes", first_award("contractor_tax_codes")),
    ("award_date", first_award("award_date")),
    ("award_result", first_award("award_result")),
    ("award_amount_eur", first_award("award_amount_eur")),
    ("award_share_pct", first_award("award_share_pct")),
    ("award_weight", first_award("award_weight")),
    ("ratio_note", text),
    ("id", record_id),
    ("source_url", lambda r: OPENCUP_URL + r["cup"]),
    ("contractors_summary", contractors_summary),
    ("cup_year", cup_year),
    ("quality_flags", lambda r: [] if r["has_anac"] else ["NO_ANAC_MATCH"]),
    ("commercial_score", zero),
    ("data_reliability", const("BASSA")),
    ("anac_level", lambda r: "confirmed" if r["has_anac"] else "none"),
    ("anac_match_cig_count", zero),
    ("anac_enriched_cig_count", zero),
    ("anac_confirmed_awards_count", lambda r: r["awards_count"]),
    ("anac_small_awards_count", zero),
    ("anac_review_awards_count", zero),
    ("anac_level_label", lambda r: LEVEL_LABELS.get(r["anac_level"], "")),
    ("anac_level_detail", level_detail),
]
# Presenti solo nei record con un collegamento Google Maps (maps_precision).
MAPS_RULES = [
    ("maps_query", maps_query),
    ("maps_url", lambda r: MAPS_URL + quote_plus(r["maps_query"])),
    ("maps_source", lambda r: MAPS_SOURCE.get(r["maps_precision"], "opencup_address")),
    ("maps_confidence", lambda r: MAPS_CONFIDENCE.get(r["maps_precision"], "high")),
]
AWARD_FIELDS = {name for name, _ in AWARD_RULES}
KNOWN_FIELDS = {name for name, _ in RULES}
MAPS_FIELDS = {name for name, _ in MAPS_RULES}


def same(left, right):
    return type(left) is type(right) and left == right


def encode_award(award, row):
    award = {**{name: "" for name in AWARD_FIELDS}, **award}
    out = {}
    for name, rule in AWARD_RULES:
        if not same(award[name], rule(award, row)):
            out[name] = award[name]
    out.update({k: v for k, v in award.items() if k not in AWARD_FIELDS})
    return out


def decode_award(data, row):
    award = {}
    for name, rule in AWARD_RULES:
        award[name] = data[name] if name in data else rule(award, row)
    award.update({k: v for k, v in data.items() if k not in AWARD_FIELDS})
    return award


def rule_value(name, rule, row, branch):
    return branch if name == "branch" else rule(row)


def encode_record(record, branch):
    """Campi assenti nel record originale equivalgono al valore vuoto."""
    row, out = {}, {}
    for name, rule in RULES:
        expected = rule_value(name, rule, row, branch)
        if name == "awards":
            row[name] = [decode_award(encode_award(a, row), row) for a in record.get(name) or []]
            if row[name]:
                out[name] = [encode_award(a, row) for a in row[name]]
            continue
        # Nei record senza affidamenti ratio_note puo' mancare: equivale a vuoto.
        row[name] = record[name] if name in record else ("" if name == "ratio_note" else expected)
        if not same(row[name], expected):
            out[name] = row[name]

    if record.get("maps_precision"):
        row["maps_precision"] = out["maps_precision"] = record["maps_precision"]
        for name, rule in MAPS_RULES:
            row[name] = record.get(name, rule(row))
            if not same(row[name], rule(row)):
                out[name] = row[name]
        skipped = KNOWN_FIELDS | MAPS_FIELDS | {"maps_precision"}
    else:
        skipped = KNOWN_FIELDS

    out.update({k: v for k, v in record.items() if k not in skipped})
    return out


def decode_record(data, branch):
    row = {}
    for name, rule in RULES:
        if name == "awards":
            row[name] = [decode_award(a, row) for a in data.get(name, [])]
        else:
            row[name] = data[name] if name in data else rule_value(name, rule, row, branch)

    if data.get("maps_precision"):
        row["maps_precision"] = data["maps_precision"]
        for name, rule in MAPS_RULES:
            row[name] = data[name] if name in data else rule(row)

    for name, value in data.items():
        if name not in row:
            row[name] = value
    return row


def encode_container(container):
    if not isinstance(container, dict) or container.get("format") == FORMAT:
        return container
    if "branch" not in container or not isinstance(container.get("projects"), list):
        return container
    branch = container["branch"]
    return {
        "format": FORMAT,
        **{k: v for k, v in container.items() if k != "projects"},
        "projects": [encode_record(r, branch) for r in container["projects"]],
    }


def decode_container(container):
    """Riporta un file v2 alla struttura completa; lascia invariato il resto."""
    if not isinstance(container, dict) or "format" not in container:
        return container
    if container["format"] != FORMAT:
        raise ValueError(f"Formato shard non supportato: {container['format']}")
    branch = container["branch"]
    return {
        **{k: v for k, v in container.items() if k not in ("format", "projects")},
        "projects": [decode_record(r, branch) for r in container["projects"]],
    }


def compact_json(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def read_json(path):
    return decode_container(json.loads(Path(path).read_text(encoding="utf-8-sig")))


def write_json(path, payload):
    Path(path).write_text(compact_json(encode_container(payload)), encoding="utf-8", newline="\n")
