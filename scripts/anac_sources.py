"""Lettura unificata dei dataset ANAC: file completo + aggiornamenti mensili.

ANAC pubblica un file completo (di norma a gennaio) e poi aggiornamenti
incrementali "AAAAMMGG-<dataset>_csv.zip". Leggere solo il file completo
significa perdere tutti gli affidamenti dei mesi successivi.

Regole di unione:
- le fonti sono lette dalla piu' vecchia alla piu' recente;
- per la stessa coppia CIG + id_aggiudicazione vale la fonte piu' recente;
- id_aggiudicazione = "-1" e' un segnaposto ANAC: viene scartato quando per lo
  stesso CIG esiste un id reale in una fonte uguale o successiva.
"""

import csv
import gzip
import io
import re
import zipfile
from datetime import date, datetime
from pathlib import Path

RAW_DIR = Path("data/raw/anac")
DELTA_RE = re.compile(r"^(\d{8})-(aggiudicatari|aggiudicazioni|subappalti)_csv\.zip$", re.I)
DATASETS = ("aggiudicatari", "aggiudicazioni")
PLACEHOLDER_ID = "-1"

# Etichetta usata da ANAC quando non risolve l'anagrafica dal codice fiscale.
ANAC_UNKNOWN_NAME = "IMPRESA INESISTENTE"
UNKNOWN_NAME = "Denominazione non disponibile"
UNKNOWN_TAX = "n.d."

# Esiti raccolti da scripts/fetch_anac_pvl.py: colmano i vuoti dei file mensili.
PVL_FILE = RAW_DIR / "pvl.csv.gz"
PVL_SOURCE = "Pubblicità legale ANAC"


def clean(value):
    return str(value or "").strip()


def parse_amount(value):
    """Converte importi in formato 52000000.0, 1.234.567,89 o 1.234.567."""
    text = clean(value).replace("€", "").replace("&euro;", "")
    text = text.replace("\u00a0", "").replace(" ", "")

    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1:
        text = text.replace(".", "")

    try:
        return float(text)
    except ValueError:
        return 0.0


def contractor_name(name):
    """Nome pubblicabile: il separatore di lista non puo' stare nel nome."""
    text = re.sub(r"\s+", " ", clean(name)).replace("|", "/")
    if not text or text.upper() == ANAC_UNKNOWN_NAME:
        return UNKNOWN_NAME
    return text


def list_sources(dataset, raw_dir=RAW_DIR):
    """File completo seguito dagli aggiornamenti in ordine cronologico."""
    raw_dir = Path(raw_dir)
    base = raw_dir / f"{dataset}.zip"
    if not base.exists():
        raise SystemExit(f"File ANAC non trovato: {base}")

    base_date = member_date(base)
    deltas = []
    for path in raw_dir.glob("*.zip"):
        match = DELTA_RE.match(path.name)
        if not match or match.group(2).lower() != dataset:
            continue
        # Un aggiornamento precedente al file completo e' gia' incluso in esso.
        if datetime.strptime(match.group(1), "%Y%m%d").date() > base_date:
            deltas.append((match.group(1), path))

    return [base] + [path for _, path in sorted(deltas)]


def csv_members(path):
    with zipfile.ZipFile(path) as archive:
        members = [i for i in archive.infolist() if i.filename.lower().endswith(".csv")]
    if not members:
        raise SystemExit(f"Nessun CSV trovato in {path}")
    return members


def member_date(path):
    return max(date(*i.date_time[:3]) for i in csv_members(path))


def iter_rows(path, required=("cig", "id_aggiudicazione")):
    """Restituisce (nome_csv, riga) per ogni riga dei CSV nello ZIP."""
    for info in csv_members(path):
        with zipfile.ZipFile(path) as archive, archive.open(info) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
            reader = csv.DictReader(text, delimiter=";")
            missing = set(required) - set(reader.fieldnames or [])
            if missing:
                raise SystemExit(f"Colonne mancanti in {info.filename}: {sorted(missing)}")
            for row in reader:
                yield info.filename, row


def load_merged(dataset, cigs, raw_dir=RAW_DIR):
    """Righe dei CIG richiesti dopo l'unione: {cig: [(nome_csv, riga), ...]}."""
    merged = {}

    for path in list_sources(dataset, raw_dir):
        scanned = 0
        incoming = {}
        for member, row in iter_rows(path):
            scanned += 1
            cig = clean(row.get("cig")).upper()
            if cig in cigs:
                award_id = clean(row.get("id_aggiudicazione")) or PLACEHOLDER_ID
                incoming.setdefault(cig, {}).setdefault(award_id, []).append((member, row))

        for cig, awards in incoming.items():
            current = merged.setdefault(cig, {})
            current.update(awards)
            if any(key != PLACEHOLDER_ID for key in awards):
                current.pop(PLACEHOLDER_ID, None)

        print(f"{path.name}: righe {scanned:,} | CIG target {len(incoming):,}")

    return {
        cig: [item for rows in awards.values() for item in rows]
        for cig, awards in merged.items()
    }


def load_pvl_awards(cigs, path=PVL_FILE):
    """Ultimo esito con vincitore pubblicato per ciascun CIG richiesto."""
    if not Path(path).exists():
        print(f"::warning::File assente, fonte non usata: {path}")
        return {}

    awards = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            cig = row["cig"]
            if cig not in cigs or row["kind"] == "bando" or not row["contractors"]:
                continue
            if cig not in awards or row["published"] >= awards[cig]["published"]:
                awards[cig] = row
    print(f"{PVL_SOURCE}: esiti per {len(awards):,} CIG target")
    return awards
