"""Raccoglie esiti, affidamenti diretti e bandi dalla Pubblicita' a valore
legale ANAC (pubblicitalegale.anticorruzione.it).

Pubblica gli esiti in giornata, mentre i dataset ANAC arrivano una volta al
mese e non contengono tutti i vincitori. Lettura pubblica senza credenziali, al
massimo una richiesta al secondo. Il file di uscita e' incrementale: ogni
settimana completata viene salvata, quindi un'interruzione non perde lavoro.
"""

import argparse
import csv
import gzip
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

API = "https://pubblicitalegale.anticorruzione.it/api/v0/avvisi-full-text"
USER_AGENT = "project-radar-mvp (+https://github.com/EmAnzi3/project_radar_mvp)"
KINDS = {"esito": "7", "affidamento": "8a", "bando": "4"}
MIN_AMOUNT = 100_000
PAGE_SIZE = 100
MAX_PAGES = 200
MIN_COMPLETENESS = 0.99  # nuovi avvisi possono comparire durante la lettura
PAUSE_SECONDS = 1.1
OVERLAP_DAYS = 14  # gli avvisi possono comparire con data retroattiva
FIELDS = [
    "kind", "published", "notice_id", "cig", "nature", "amount_eur", "deadline",
    "contractors", "contractor_tax_codes", "buyer", "buyer_tax_code", "description",
    "municipality", "province", "categories", "cup", "framework",
]

CUP_RE = re.compile(r"\b[A-Z]\d{2}[A-Z]\d{11}\b")


def clean(value):
    return " ".join(str(value or "").replace("|", "/").split())


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def winners(item):
    found, amount = {}, 0.0
    for group in as_list(item.get("aggiudicatari") or item.get("aggiudicatari_ad")):
        amount += float(group.get("importo") or 0)
        for subject in as_list(group.get("soggetti")) or [group]:
            name = clean(subject.get("denominazione") or subject.get("ragione_sociale"))
            tax = clean(subject.get("codice_fiscale")).upper()
            if name or tax:
                found[(name, tax)] = True
    return list(found), amount


def flatten(notice, kind):
    """Una riga per lotto; gli esiti senza vincitore vengono scartati."""
    if notice.get("oscurato"):
        return
    template = ((notice.get("templates") or [{}])[0] or {}).get("template") or {}
    sections = {str(s.get("name"))[:6]: s for s in template.get("sections") or []}
    buyers = as_list(((sections.get("SEZ. A") or {}).get("fields") or {}).get("soggetti_sa"))
    buyer = buyers[0] if buyers else {}

    for item in (sections.get("SEZ. C") or {}).get("items") or []:
        cig = clean(item.get("cig")).upper()
        if not cig or item.get("comunicazione_annullamento_revoca"):
            continue
        found, amount = winners(item)
        if kind != "bando" and not found:
            continue
        if kind == "bando":
            amount = item.get("valore_complessivo_stimato") or 0
        else:
            # Negli accordi quadro ogni impresa riporta l'intero importo.
            amount = item.get("valore_offerta_vincente") or item.get("valore_affidamento") or amount
        yield {
            "kind": kind,
            "published": str(notice.get("dataPubblicazione") or "")[:10],
            "notice_id": notice.get("idAvviso"),
            "cig": cig,
            "nature": clean(item.get("natura_principale")),
            "amount_eur": round(float(amount or 0), 2),
            "deadline": str(notice.get("dataScadenza") or "")[:10],
            "contractors": " | ".join(name or "n.d." for name, _ in found),
            "contractor_tax_codes": " | ".join(tax or "n.d." for _, tax in found),
            "buyer": clean(buyer.get("denominazione_amministrazione")),
            "buyer_tax_code": clean(buyer.get("codice_fiscale")),
            "description": clean(item.get("descrizione"))[:200],
            "municipality": clean(item.get("luogo_istat")),
            "province": clean(item.get("luogo_nuts")),
            # La prima categoria e' la prevalente.
            "categories": " | ".join(dict.fromkeys(
                clean(c.get("codice")) for c in as_list(item.get("categorie")) if clean(c.get("codice"))
            )),
            # Il CUP non ha un campo dedicato: alcune stazioni appaltanti lo scrivono nell'oggetto.
            "cup": " | ".join(dict.fromkeys(CUP_RE.findall(str(item.get("descrizione") or "").upper()))),
            # Accordo quadro: l'importo e' un massimale, non un lavoro gia' definito.
            "framework": "1" if clean(item.get("accordo_quadro")).lower().startswith("accordo quadro") else "",
        }


def request(params, attempts=5):
    url = f"{API}?{urllib.parse.urlencode(params)}"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    for attempt in range(1, attempts + 1):
        time.sleep(PAUSE_SECONDS)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            # Un rifiuto esplicito non va forzato.
            if error.code in (401, 403) or attempt == attempts:
                raise
        except (OSError, ValueError, http.client.HTTPException):
            # Rete instabile o risposta troncata: si ritenta.
            if attempt == attempts:
                raise
        time.sleep(15 * attempt)


def fetch_window(kind, start, end, get=request):
    base = {
        "codiceScheda": KINDS[kind],
        "dataPubblicazioneStart": start.strftime("%d/%m/%Y"),
        "dataPubblicazioneEnd": end.strftime("%d/%m/%Y"),
        "importoLotto": f"{MIN_AMOUNT},0",
        "size": PAGE_SIZE,
        # Senza ordinamento esplicito le pagine si sovrappongono e perdono avvisi.
        "sortField": "dataPubblicazione",
        "sortDirection": "ASC",
    }
    notices, token, expected = {}, "", 0
    for _ in range(MAX_PAGES):
        params = dict(base)
        if token:
            params.update(direzionePaginazione="AVANTI", tokenPaginazione=token)
        page = get(params)
        if "content" not in page:
            raise RuntimeError(f"Risposta senza elenco avvisi: {str(page)[:200]}")
        # Oltre l'ultimo avviso il servizio risponde con un elenco nullo.
        content = page["content"] or []
        expected = max(expected, int(page.get("count") or 0))
        before = len(notices)
        notices.update((n["idAvviso"], n) for n in content)
        token = page.get("lastPaginationToken") or ""
        # Una pagina corta non indica la fine: capita anche a meta' elenco.
        if not content or not token:
            if len(notices) < expected * MIN_COMPLETENESS:
                raise RuntimeError(f"Elenco incompleto: {kind} {start}, {len(notices)} avvisi su {expected}")
            return notices.values()
        if len(notices) == before:
            raise RuntimeError(f"Paginazione ferma: {kind} {start}")
    raise RuntimeError(f"Troppe pagine: {kind} {start} - {end}")


def read_rows(path):
    if not Path(path).exists():
        return {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return {(r["notice_id"], r["cig"]): r for r in csv.DictReader(f, delimiter=";")}


def write_rows(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".tmp")
    with gzip.open(partial, "wt", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, FIELDS, delimiter=";")
        writer.writeheader()
        writer.writerows(sorted(rows.values(), key=lambda r: (r["published"], r["notice_id"], r["cig"])))
    partial.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/raw/anac/pvl.csv.gz")
    parser.add_argument("--from-date", type=date.fromisoformat, help="solo per la prima raccolta o un recupero")
    parser.add_argument("--to-date", type=date.fromisoformat, help="solo per un recupero")
    args = parser.parse_args()

    rows = read_rows(args.out)
    today = args.to_date or datetime.now(timezone.utc).date()
    if args.from_date:
        start = args.from_date
    elif rows:
        start = date.fromisoformat(max(r["published"] for r in rows.values())) - timedelta(days=OVERLAP_DAYS)
    else:
        parser.error("prima raccolta: indicare --from-date AAAA-MM-GG")

    print(f"Righe presenti: {len(rows):,} | raccolta da {start} a {today}", flush=True)
    while start <= today:
        end = min(start + timedelta(days=6), today)
        counts = []
        for kind in KINDS:
            notices = fetch_window(kind, start, end)
            rows.update(((r["notice_id"], r["cig"]), r) for n in notices for r in flatten(n, kind))
            counts.append(f"{kind} {len(notices):,}")
        write_rows(args.out, rows)
        print(f"{start} - {end}: {' | '.join(counts)} | righe {len(rows):,}", flush=True)
        start = end + timedelta(days=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
