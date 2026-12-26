# Current State

### Elenco unico: progetti e lavori ANAC 2026-12-26

`scripts/build_awards_dataset.py` crea `docs/data/awards/<filiale>.json` dopo i file per filiale, nei workflow "Refresh ANAC only" e OpenCUP. `docs/awards.js` li unisce ai progetti nella pagina di ricerca: un esito collegato a un CUP del radar completa la scheda del progetto, gli altri diventano record con origine "Lavori ANAC senza progetto". Se il file manca, la pagina mostra i soli progetti.

- L'unione avviene nel browser: file per filiale, totali OpenCUP, home e Aggiornamenti contano solo i progetti.
- Un esito già presente sul progetto non viene modificato. Uno aggiunto porta il livello a "confermato", oppure a "da verificare" se supera del 20% il valore del progetto.
- Il segmento Alayan dei lavori senza progetto deriva dalla categoria SOA o dal tipo stimato, secondo il segmento prevalente nei progetti del radar; senza indizi è "Da classificare".
- Tipo di lavoro dei progetti: categoria SOA dell'esito, altrimenti stima dal titolo. Misura su 7.717 progetti con SOA nota, per "mezzi pesanti": precisione 88%, richiamo 63%.
- `docs/awards.html` resta solo per reindirizzare i collegamenti salvati.
- Fonte: Pubblicità legale ANAC, solo lavori, ultimo esito per CIG. Subappaltatori collegati tramite CIG.
- Comuni: elenco ISTAT in `config/istat_municipalities.csv` (da comuni-json su dati ISTAT). La filiale è quella che il radar usa per lo stesso comune. Gli omonimi si assegnano solo con un riscontro, altrimenti vanno in "NON ASSEGNATA" (64 lavori). Roma, Milano e i comuni con più filiali possibili compaiono in ciascuna.
- Categorie SOA: ANAC le pubblica da luglio 2026. Dove mancano, il tipo di lavoro è stimato dall'oggetto. Misura su 17.347 lavori con SOA nota, per "mezzi pesanti": precisione 84%, richiamo 68%. Sui singoli gruppi è meno affidabile, soprattutto movimento terra e bonifiche.
- Importi: se il file mensile ANAC riporta meno della metà dell'avviso vale il file mensile (206 casi, quasi tutti accordi quadro con più imprese). Affidamenti diretti oltre 5,5 milioni: "Da verificare".
- I file hanno una voce per riga, dalla più vecchia, per pesare poco sullo storico Git.

### Subappaltatori 2026-12-24

`scripts/apply_subcontractors_to_master.py` aggiunge `subcontractors` ai progetti subito prima della creazione dei file per filiale. Il riquadro e le etichette delle categorie sono in `docs/subcontractors.js`.

File richiesti nella release `anac-raw-2026`:

- `subappalti.zip`: file completo ANAC (su ANAC si chiama `subappalti_csv.zip`, va rinominato);
- `AAAAMMGG-subappalti_csv.zip`: tutti gli aggiornamenti mensili, senza rinominarli;
- `pnrr_subappaltatori.zip`: `PNRR_Subappaltatori_Gare.csv` di Italia Domani, compresso.

Limiti: circa 8.600 imprese hanno solo la P.IVA perché ANAC non fornisce il nome; un subappalto è collegato al CIG, quindi un CIG con più CUP lo mostra su ognuno; le autorizzazioni più recenti arrivano con qualche mese di ritardo.

### Aggiudicatari — Pubblicità legale ANAC 2026-12-24

`scripts/fetch_anac_pvl.py` raccoglie esiti, affidamenti diretti e bandi da 100.000 € in su, al massimo una richiesta al secondo, nel file `pvl.csv.gz` della release `anac-raw-2026`. "Refresh ANAC only" lo aggiorna (ultimi 14 giorni) e lo ricarica; se il sito non risponde usa l'ultimo file. Primo caricamento: dal 2026-01-01.

- I file mensili ANAC hanno sempre la precedenza; un esito diverso da "aggiudicata" non viene mai sostituito.
- Se manca la data di aggiudicazione si usa quella di pubblicazione dell'esito.
- L'ordinamento per data nella richiesta è obbligatorio: senza, le pagine si sovrappongono e si perdono avvisi.
- I CIG si collegano ai progetti tramite `cup.zip`: quelli emessi dopo l'ultimo file CUP compaiono al mese successivo.
- I bandi sono raccolti ma non ancora mostrati.

Fonti misurate e non integrate, progetti senza aggiudicatario confermato: PNRR Italia Domani circa 320 (affidamenti coerenti da 100.000 €), OpenCoesione circa 1.800 ma in gran parte vecchi e misti a professionisti, TED nessun risultato su 100 ricerche per CUP.

### Dati per filiale — formato compatto 2026-12-24

I file in `docs/data/branches` omettono i campi vuoti o ricavabili da altri. Le regole sono in `scripts/shard_codec.py` e, per la pagina di ricerca, in `docs/shard_codec.js`: **vanno modificate sempre insieme** (il test `tests/test_shard_codec.py` le confronta). Per leggere o scrivere questi file usare `read_json` e `write_json`, mai `json.loads` diretto. Un campo nuovo non previsto viene conservato com'è.

La conversione avviene da sola alla prima esecuzione di un workflow che rigenera i file ("Refresh ANAC only" è il più rapido). Verifica: 559.353 record ricostruiti in modo identico, stesso ordine e stessa pagina di ricerca. Alleggerisce il sito, non lo storico Git già accumulato.

### ANAC — aggiornamenti mensili 2026-12-24

La release `anac-raw-2026` deve contenere `cup.zip`, i due file completi e **tutti** gli aggiornamenti mensili successivi, con il nome originale ANAC (`AAAAMMGG-aggiudicatari_csv.zip`, `AAAAMMGG-aggiudicazioni_csv.zip`). `scripts/anac_sources.py` li unisce; `scripts/check_anac_sources.py` ferma i workflow se la distanza dal file CUP supera 45 giorni o manca un mese, e segnala i file con poche righe. Con un nuovo file completo gli aggiornamenti precedenti vengono ignorati da soli.

Dalla cartella Downloads: `gh release upload anac-raw-2026 (Get-ChildItem 2026*-aggiudica*_csv.zip).FullName --clobber`, poi avviare "Refresh ANAC only".

Prova locale sui file fino al 2026-12-01: progetti con aggiudicatario >=100k da 132.783 a 150.760. Il file di novembre ha volumi anomali (ottobre 2026 quasi vuoto): da ricontrollare al prossimo aggiornamento.

### OpenCUP — recupero download 2026-12-22

Timeout TCP ricorrente dal runner GitHub, anche nell'esecuzione 51020330769. Download diretto con curl e retry IPv4/default; percorso esplicito via release multipart per l'archivio ufficiale scaricato dall'operatore, manifest SHA-256 e dimensione verificati prima del parsing. Nessun fallback storico automatico, nessun cambio al dataset Wind o alle guardie di pubblicazione. Verifica end-to-end da eseguire con un archivio reale.
### Serra Giannina — terzo lotto completato 2026-10-15

PR14 aggiornata, ancora senza merge/pubblicazione. Terzo lotto: **24/24 riferimenti acquisiti, 24 nuovi PDF distinti analizzati in modo mirato**, zero errori. Totale **56 riferimenti / 54 contenuti distinti**, su 279 censiti; residuo **223**, quarto lotto di 24 preparato. I tre allegati della procedura 15213 sono acquisiti; ARPAB 09/10 condizione 4: i/ii/iii parzialmente idonei e iv idoneo, giudizio finale MASE da acquisire. Nuovo contatto laboratorio I.R.S.A.Q con P.IVA/recapiti; sfalci, aree logistiche e programma generale relativo di 18 mesi documentati, nessun nuovo EPC/BoP o COD certo.

Risolti i rilievi di review: validazione identità ID/URL degli indici offline; URL alias registrati senza alterare l'analisi per hash; materiali operativi in `docs_admin/wind-research`, fuori dalla radice pubblicata. La coda deduplica anche i nuovi hash identici nello stesso lotto. Memoria: 54 revisioni, riavvio terzo lotto: 24 skip / 0 pending / 0 nuove analisi. Pagine e limiti espliciti; le 1.616 pagine del lotto non sono dichiarate lette integralmente. Dettagli commerciali in `docs/wind/research/serra-third-lot-review.md`; prove operative in `docs_admin/wind-research/serra-third-lot-review.md`.

### Serra Giannina — secondo lotto 2026-10-15

Quattro indici MASE completi: **279 URL / 30 pagine indice**; procedura 15213 associata all'indice 19356 e censita (3 allegati, ancora non acquisiti). Acquisiti **32 riferimenti = 30 PDF distinti**, con **30 analisi mirate**: 8 riusate e 22 nuove da 24 URL del secondo lotto, zero errori. Duplicati per SHA 1395173/1385044 e 1433468/1420190. Residuo **247 riferimenti**, terzo lotto di 24 preparato. Dettagli e limiti in `docs/wind/research/serra-second-lot-review.md`.

Nuovi elementi: referente tecnico RWE Antonia Rianò e recapiti; D’Agostino procedura calce con P.IVA; STE/SINT nel cartiglio SSE; Nordex N163/6.X nel capitolato, non ordine OEM. Nessun nuovo EPC/BoP attribuito. Persistono inventario, registro acquisizioni e analisi per hash: nuove versioni in coda mirata, invariati già letti saltati. Estratti e pagine verificati prima dell'arricchimento. Originali nella cache/pacchetto di acquisizione; memoria e prove testuali nel repository. Nessun altro progetto modificato, nessun merge/pubblicazione, PR9 intatta.

### Serra Giannina – documento commerciale 2026-10-12

Il lotto MASE 7112 ha 276 documenti in tre indici completi (29 pagine indice); 8 originali acquisiti e testo estratto, ma il quarto procedimento 15213 non è ancora inventariato e gli altri 268 allegati non sono acquisiti. Analisi mirata: 42 MW/6 WTG attuali distinti dalla vecchia denominazione amministrativa 45 MW/10 WTG; RWE Renewables Italia S.r.l. proponente P.IVA 06400370968, EGM Project S.r.l. progettista P.IVA 02094310766; nessun BoP dedotto. Gantt senza date assolute, RWE prevede generazione dal 2027, MASE 24/09 condizione 3 parzialmente ottemperata. File originali temporanei SHA-256, riuso senza rilettura, nessuna API AI a pagamento. Progetto canonical Serra soltanto, altri 50 intatti, PR9 Draft non mergiata.

### Tarsia institutional closeout – 2026-10-08

Only Tarsia Ovest: PAUR 3509/2023 (T1 T5 T6 only), voltura 18794/2025 (EPRI VAT), VPA variant 6500/2026 (3 × 4.3 MW), legacy 2020 SIA/electrical plan distinguished from current schedule. Corporate VAT verified for EPRI, historic PLT, PLC System and Idoka; Mammana/Delta unresolved. Public document links source/paged evidence recorded; SUAP 698 CS attachment inventory unavailable and no certain current construction end/COD. Thus dossier NOT complete. All 50 other projects, totals, BAT, and PR9 unaffected. No paid API.


### Tarsia pilot 2026-10-06

Test isolato dal master, senza integrare la Draft PR #9. Raccolta iniziale eseguita, ma includeva cinque PDF aziendali estranei: filtro corretto senza dichiararli letti. Scheda commerciale Tarsia materializzata con contatti pubblici, cronologia qualificata e Delta S.r.l. come nella fonte PLC. Un comunicato PDF acquisito e letto; tre fonti HTML usate mediante lettore web di riserva, con provenienza distinta e senza falso hash originale. OneDrive non collegato: copia/sincronizzazione cloud NON eseguita. Nessun altro progetto modificato; numero e MW invariati. Nessuna API a pagamento. Pubblicazione da verificare dopo merge mirato.


## Wind Project & Contractor Radar

Baseline pubblicata su `master`: **v0.5.0** (`f2640616540e02448664677427698d808938520f`).

Baseline canonica invariata:
- **51 progetti / 11.202,52 MW wind**;
- **17 seed originari / 1.496,9 MW**;
- **34 progetti integrati dopo promotion gate / 9.705,62 MW**;
- BESS sempre separato dai MW wind.

## Fase corrente — v0.6

Branch: `feat/wind-radar-v0.6-execution-intelligence`

Draft PR: **#5 — Wind Radar v0.6 — execution intelligence e commercial timing**.

La PR resta **Draft**. Nessun merge o pubblicazione senza autorizzazione esplicita.

### Regola probatoria

- solo evidenza **project-specific A1/A2** può chiudere uno scope esecutivo;
- nessun contractor per deduzione;
- B/C restano segnali;
- owner/developer/advisor/engineering/DL/supervision non equivalgono a execution;
- storico stesso sito non implica award sul progetto corrente;
- OEM non implica BoP;
- BESS resta separato dai MW wind.

## Runtime e network

- **61 player commerciali**;
- **31 nodi istituzionali/pubblici**;
- **21 adapter istituzionali eseguibili**;
- Company Watch operativo;
- Project Execution investigation queue sui canonici E4–E7 con scope aperti;
- SQLite operativo separato dal canonico per raw finding, history, cursori e `watch_status`;
- reconciliation conservativa e digest review-only;
- nessuna scrittura automatica nel canonico.

Player & Network Watch e Institutional & Source Watch **non sono più sezioni a piena pagina della dashboard**: alimentano il motore e sono documentati nella metodologia.

## Discovery — policy corrente

Discovery è una **coda tecnica interna**, non una vista pubblica.

Regola:
- promuovere nel canonico solo candidati con identità, attività corrente, configurazione e stage sufficientemente verificati;
- mantenere internamente i progetti reali ma incompleti;
- rimuovere dalla coda attiva falsi, duplicati o opportunità non più valide;
- conservare guardie negative solo quando servono a evitare reintroduzioni errate o collisioni di identità.

Triage corrente in `docs/wind/data/discovery-triage-v06.json`:
- **Med Wind Grecale** — reale/attivo, hold interno: 698,25 MW; MASE + GU confermano fino a 45 WTG ma non una configurazione finale univoca;
- **Rospo Offshore** — reale/attivo, hold interno: 1.005 MW + 350 MW BESS; exact 67×15 MW ancora privo di conferma A1/A2 sufficiente;
- **Sindia-Macomer 43,4 MW** — reale/attivo, hold interno: procedura MASE in istruttoria, configurazione WTG A1/A2 ancora da chiudere;
- **Le Chiancate** — reale/attivo, hold interno: vecchia istanza archiviata ma nuova istanza MASE del 08/06/2026 in verifica amministrativa; configurazione WTG ancora incompleta.

Nessuno dei quattro current viene cassato; nessuno viene esposto pubblicamente finché non supera il gate.

## UI v0.6 — results first

La home pubblica è ora orientata ai risultati:
- **51 progetti / 11.202,52 MW** canonici;
- origine del canonico: **17 seed + 34 integrati dopo validazione**;
- **12 progetti E4+ / 689,7 MW**;
- **9 progetti E7 / 437,7 MW**;
- **47 progetti / 11.068,62 MW senza contractor esecutivo A1/A2 attribuito**.

Discovery e le due viste Watch non occupano più spazio nella dashboard pubblica.

Restano visibili e operativi:
- KPI e filtri;
- mappa ECharts choropleth per provincia;
- stato per maturità E0–E8;
- calendario attività/milestone;
- opportunità prioritarie;
- Contractor view;
- metodologia con copertura del motore di intelligence.

## Mappa per provincia

- metriche: **MW eolici**, **N. progetti**, **MW E4+**;
- ogni progetto conteggiato una sola volta sulla provincia canonica principale;
- BESS separato;
- filtro Provincia dedicato;
- click mappa non sovrascrive la ricerca testuale;
- tooltip confinato e senza duplicazione della metrica selezionata;
- `roam`/zoom ECharts attivi.

## Browser review

Verifica reale desktop **1440×1100** e mobile **390×844** completata anche sulla nuova home results-first:
- Discovery visibile: **0 sezioni**;
- Player/Source Watch visibili: **0 sezioni**;
- Opportunità prioritarie presente;
- metodologia con 61 player / 31 nodi fonte / 21 adapter presente;
- nessun errore console;
- nessun overflow orizzontale desktop/mobile.

La review visiva precedente della mappa è stata approvata dall'utente; la nuova home results-first è in revisione tramite artifact locale.

## Project-specific enrichment v0.6

Le tranche `commercial-enrichment-v06.json`, `v06b.json`, `v06c.json` e `v06d.json` restano additive.

Principali punti:
- Andretta-Bisaccia: Progeco A2 site management/construction supervision, non execution award; configurazione MASE/Edison 18 WTG / 88,5 MW;
- Tricarico: UniCredit financial close e Vector Renewables LTA, nessun BoP dedotto;
- Nulvi-Ploaghe: ERG 27 WTG × 4,5 MW, procurement/execution principali ancora aperti;
- Serra Giannina: D'Agostino resta lead B, nessuno scope chiuso;
- Greci-Montaguto: PROGETTO ENERGIA A1 progettazione/executive design, non execution;
- Alia-Sclafani: PAS corrente 9 WTG / 55 MW, SOCEP storico non trasferito al repowering;
- Carlentini: Mammana foundation contractor A2 confirmed; nessuna estensione al full Civil BoP.


## Avvio locale one-click

Disponibile `aggiorna_wind_radar.bat` alla radice del repository.

Flusso:
- crea/riusa `.venv` e verifica le dipendenze;
- esegue di default solo Institutional/Company Watch dovuti per cadenza;
- aggiorna execution investigation queue e digest review-only;
- scrive uno status locale ignorato da Git in `docs/wind/data/local-run-status.json`;
- esegue i validator Wind v0.5/v0.6;
- avvia un server HTTP locale su `127.0.0.1:8766` e apre la dashboard;
- non promuove finding né modifica automaticamente il canonico.

Varianti: `all` forza tutti i watch; `offline` salta la rete.

## Validazione

I validator v0.6 includono regressioni canoniche, promotion, commercial/institutional network, agent architecture, project-specific enrichment, mappa province e sintassi JS.

L'ultimo full live smoke completato prima delle modifiche UI results-first è **#64 — SUCCESS** su tutti i quattro gruppi. Le modifiche successive riguardano UI/documentazione/triage e non cambiano le implementazioni degli adapter live.

## Gate successivo

Il prossimo gate è la revisione dell'artifact **public/results-first**. Dopo approvazione esplicita: riallineamento finale PR body/CI e solo successivamente eventuale autorizzazione a merge/pubblicazione.

**Nessun merge e nessuna pubblicazione prima dell'approvazione esplicita.**
