"""Blocca la pubblicazione se i file ANAC non coprono lo stesso periodo."""

import argparse
import json
import sys
from pathlib import Path
from statistics import median

from anac_sources import DATASETS, DELTA_RE, RAW_DIR, iter_rows, list_sources, member_date

MAX_GAP_DAYS = 45
LOW_VOLUME_RATIO = 0.5


def month_index(name):
    stamp = DELTA_RE.match(name).group(1)
    return int(stamp[:4]) * 12 + int(stamp[4:6])


def inspect(raw_dir=RAW_DIR, count_rows=True):
    raw_dir = Path(raw_dir)
    errors, warnings = [], []
    cup_date = member_date(raw_dir / "cup.zip")
    report = {"cup": {"date": cup_date.isoformat()}}
    months = {}

    for dataset in DATASETS:
        sources = list_sources(dataset, raw_dir)
        latest = max(member_date(p) for p in sources)
        gap = (cup_date - latest).days
        if gap > MAX_GAP_DAYS:
            errors.append(
                f"{dataset}: ultimo dato {latest}, CUP {cup_date} ({gap} giorni). "
                f"Aggiungere alla release gli aggiornamenti mensili AAAAMMGG-{dataset}_csv.zip."
            )

        deltas = sources[1:]
        months[dataset] = [month_index(p.name) for p in deltas]
        for previous, current in zip(deltas, deltas[1:]):
            if month_index(current.name) - month_index(previous.name) > 1:
                errors.append(f"{dataset}: manca un mese tra {previous.name} e {current.name}")

        rows = {p.name: sum(1 for _ in iter_rows(p)) for p in deltas} if count_rows else {}
        if len(rows) >= 3:
            typical = median(rows.values())
            warnings += [
                f"{name}: {n:,} righe contro una mediana di {typical:,.0f}, possibile file parziale"
                for name, n in rows.items() if n < typical * LOW_VOLUME_RATIO
            ]
        report[dataset] = {
            "latest_date": latest.isoformat(),
            "sources": [p.name for p in sources],
            "delta_rows": rows,
        }

    if months["aggiudicatari"] != months["aggiudicazioni"]:
        errors.append("I mesi disponibili per aggiudicatari e aggiudicazioni non coincidono")

    # I subappalti integrano i dati: se mancano mesi si avvisa senza bloccare.
    if (raw_dir / "subappalti.zip").exists():
        sources = list_sources("subappalti", raw_dir)
        latest = max(member_date(p) for p in sources)
        if (cup_date - latest).days > MAX_GAP_DAYS:
            warnings.append(f"subappalti: ultimo dato {latest}, CUP {cup_date}")
        report["subappalti"] = {"latest_date": latest.isoformat(), "sources": [p.name for p in sources]}

    report["errors"], report["warnings"] = errors, warnings
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", default=str(RAW_DIR))
    args = parser.parse_args()

    report = inspect(args.raw_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    for text in report["warnings"]:
        print(f"::warning::{text}")
    for text in report["errors"]:
        print(f"::error::{text}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
