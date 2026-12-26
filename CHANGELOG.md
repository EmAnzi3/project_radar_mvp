# CHANGELOG — Project Radar MVP

Formato consigliato: voci brevi, orientate a cosa cambia per il progetto.

## Unreleased

- 2026-12-26 — Ricerca: i lavori ANAC di bonifica e smaltimento usano il segmento "Bonifiche e gestione rifiuti"; cruscotto di filiale leggibile anche nelle finestre strette.

- 2026-12-26 — Elenco unico per filiale: i 20.292 lavori ANAC senza progetto OpenCUP compaiono nella ricerca insieme ai progetti, che ricevono anche gli esiti mancanti (612 schede in più con aggiudicatario). Nuovi filtri "Tipo di lavoro", "Aggiudicati di recente" e "Origine", export "Imprese per CRM", ultimo contratto in evidenza, schede leggibili da telefono. La pagina "Lavori aggiudicati" rimanda alla ricerca.

- 2026-12-24 — Nuova pagina "Lavori aggiudicati": 36.649 lavori pubblici da 100.000 € vinti nel 2026, di cui 20.292 senza un progetto collegato nel radar. Impresa, P.IVA, importo, comune, filiale, tipo di lavoro e link all'esito; filtro "Lavori da mezzi pesanti"; CSV con una riga per impresa. Il raccoglitore salva anche comune, provincia, categorie SOA, CUP scritto nell'oggetto e accordo quadro.

- 2026-12-24 — Subappaltatori nella scheda progetto (ANAC e PNRR): 49.521 imprese su 41.956 progetti, con attività, data di autorizzazione e lavoro svolto. Due nuovi filtri, tre colonne in fondo all'export CSV, ricerca estesa a tutti gli aggiudicatari e ai subappaltatori. Corretto: importo, data, CIG e fonte dell'affidamento ora sono visibili nell'elenco aggiudicatari.

- 2026-12-24 — Nuova fonte per gli aggiudicatari: Pubblicità legale ANAC, usata solo dove i file mensili non hanno il vincitore o l'importo e indicata su ogni affidamento. Prova locale: 2.790 progetti in più con aggiudicatario, nessun affidamento esistente modificato.

- 2026-12-24 — Dati per filiale in formato compatto senza perdita di informazioni: sito da 834 a 297 MB, nessun cambio a contenuti, filtri o viste. I file nel vecchio formato restano leggibili.

- 2026-12-24 — ANAC: integrati gli aggiornamenti mensili di aggiudicatari e aggiudicazioni, con blocco della pubblicazione se i file coprono periodi troppo distanti. Corretti abbinamento impresa/P.IVA nei raggruppamenti, importi di aggiudicazione mancanti, totali nazionali della home e denominazioni "IMPRESA INESISTENTE".

- 2026-12-22 — OpenCUP: download diretto con timeout espliciti e fallback di rete; recupero via release multipart da 1 GiB con SHA-256 e dimensione verificati, selezione esplicita e regressioni offline. Nessun cambio a filtri o viste.

- 2026-10-15 — Serra: guardia incrementale ancorata alla scheda pubblicata alla base della PR; regressione sulla rigenerazione esatta e idempotente dei 51 progetti.

- 2026-10-15 — Serra: terzo lotto 24/24 acquisito e analizzato in modo mirato, totale 56 riferimenti / 54 PDF distinti, 223 residui e quarto lotto di 24 pronto. Parere ARPAB 09/10 condizione 4, laboratorio I.R.S.A.Q e programma relativo di 18 mesi documentati senza nuovi contratti EPC/BoP. Corrette identità cache, alias e coda duplicati; materiali operativi fuori dal sito pubblico.

- 2026-10-15 — Serra Giannina: 24 ulteriori URL MASE acquisiti, 22 PDF nuovi analizzati in modo mirato (2 coppie duplicate); totale 32 URL / 30 contenuti distinti, 279 censiti in quattro indici, 247 residui. Referente tecnico RWE, procedura D’Agostino/P.IVA, cartiglio STE/SINT e configurazione Nordex documentati con pagine. Memoria semantica persistente per hash e terzo lotto di 24 pronto; nessun EPC/BoP dedotto. Corretti gate indici incompleti e identità EGM. PR9 esclusa.

- 2026-10-12 — Serra Giannina: tre indici MASE 276/276, 8 PDF originali acquisiti con SHA; arricchimento source-backed 42 MW/6WTG, RWE/EGM P.IVA e recapiti, BoP relativo e condizione 3 parzialmente ottemperata; gap 268 PDF + ulteriore procedura 15213. Solo Serra, zero API a pagamento.


- 2026-10-08 — Tarsia institutional closeout: PAUR/voltura/variant and original technical reports linked with qualified scope; P.IVA verified or explicitly unknown; regional annex availability gap stated. Project-only enrichment, no unrelated radar changes.

### Tarsia pilot 2026-10-06

Test isolato dal master, senza integrare la Draft PR #9. Raccolta iniziale eseguita, ma includeva cinque PDF aziendali estranei: filtro corretto senza dichiararli letti. Scheda commerciale Tarsia materializzata con contatti pubblici, cronologia qualificata e Delta S.r.l. come nella fonte PLC. Un comunicato PDF acquisito e letto; tre fonti HTML usate mediante lettore web di riserva, con provenienza distinta e senza falso hash originale. OneDrive non collegato: copia/sincronizzazione cloud NON eseguita. Nessun altro progetto modificato; numero e MW invariati. Nessuna API a pagamento. Pubblicazione da verificare dopo merge mirato.


- 2026-09-30 — Aggiunto avvio **one-click locale** del Wind Radar con `aggiorna_wind_radar.bat`: ambiente Python, watch istituzionale/company per cadenza, execution queue, digest review-only, validator v0.5/v0.6, server HTTP locale e riquadro dashboard con esito dell'ultimo run. Nessuna promozione automatica nel canonico.

- 2026-09-06 — Completata la review browser della nuova **mappa ECharts per provincia**: introdotto filtro Provincia dedicato, il click sulla mappa non sovrascrive più la ricerca libera, `Mostra tutte` preserva gli altri filtri e reset/cambio metrica sono coerenti. Verificati desktop 1440×1100 e mobile 390×844 senza overflow orizzontale.
- 2026-09-06 — Corretto dopo review reale il tooltip della choropleth: `confine:true`, larghezza bounded e rimozione della duplicazione della metrica selezionata; aggiunti guard nel validator mappa per evitare regressioni desktop/mobile.
- 2026-09-06 — Aggiunta tranche additiva `commercial-enrichment-v06d.json`: PROGETTO ENERGIA S.r.l. A1 project-specific come progettista Greci-Montaguto (non execution) e rafforzamento B del lead D'Agostino su Serra Giannina tramite coinvolgimento employee-level diretto. **Nessun nuovo scope execution chiuso**.
- 2026-09-06 — `Wind Radar v0.6 checks #227` e `Wind Radar live source smoke #56` completati con SUCCESS prima del closeout documentale; il live smoke #56 chiude con successo anche il gruppo Sud/Isole.
- 2026-09-06 — Corretto il live smoke Sicilia dopo il timeout del CSV regionale: `sicilia-sivvi` usa ora timeout HTTP bounded e fallback project-specific sul layer ArcGIS ufficiale SI-VVI già sfruttato da `pv_agent_mvp` per l'enrichment GIS. Il fallback conserva il gate A1/project-specific e non modifica automaticamente canonico o scope.
- 2026-09-05 — Portata la copertura istituzionale v0.6 a **21 adapter eseguibili** aggiungendo Abruzzo, Liguria, Marche e Molise. Abruzzo/Molise usano un fallback trasparente `source_channel_snapshot` quando il portale non espone righe progetto server-side; Liguria mantiene il guard di riconciliazione MASE per le VIA nazionali del mirror regionale.
- 2026-09-05 — Aggiunto `app/wind_agents/execution_watch.py`: **Project Execution investigation queue** per canonici E4–E7 con scope aperti, urgency score basato su stage/priorità/milestone/gap e playbook di contractor hunt per singolo scope. La queue è review-only e richiede sempre evidenza project-specific A1/A2 per chiudere uno scope.
- 2026-09-05 — Esteso il Company Network da **50 a 58 player** con Blu Costruzioni, EGM Project, Barone Costruzione, Gruppo Novello, La Molisana Trasporti, Pizzulo Costruzioni, SIMIC e F&C Wind Service. Inseriti guard espliciti contro deduzioni Blu→Carlentini corrente, Pizzulo→Andretta-Bisaccia ed EGM→contractor esecutivo Serra Giannina.
- 2026-09-05 — Il workflow periodico ora genera anche `reports/wind-agent/execution-queue.json` e riporta nel GitHub Step Summary i progetti E4–E7 più urgenti e il numero di scope esecutivi aperti.
- 2026-09-05 — Portata la copertura istituzionale v0.6 a **17 adapter eseguibili**: aggiunti MASE Provvedimenti, Terna Econnextion, Emilia-Romagna VIA/VAS, Lombardia SILVIA, Piemonte SKVIA, Umbria VIA/PAUR e Veneto VIA/VAS. Terna resta solo intelligence aggregata; una VIA positiva MASE non viene elevata ad autorizzazione/procurement/cantiere.
- 2026-09-05 — Aggiunto `app/wind_agents/reconcile.py`: reconciliation conservativa dei finding `new/changed` verso canonico/Discovery e **digest review-only** delle variazioni commercialmente utili. Nessun match modifica automaticamente progetto, stage, ranking, scope o contractor; i finding company-direct `project_specific=false` non possono diventare execution evidence per auto-reconciliation.
- 2026-09-05 — Il workflow periodico source/company ora installa anche `openpyxl` per Terna e genera `reports/wind-agent/digest.json`, con riepilogo delle variazioni actionable e mantenimento del rumore non-actionable nel solo raw/history.
- 2026-09-05 — Portato il motore agent-style v0.6 a **10 adapter istituzionali eseguibili**: MASE, Lazio, Toscana GeA, ATOS Toscana, Sardegna SIRA, Sicilia SI-VVI, Sistema Puglia, Campania, Calabria e Basilicata. Gli ID degli adapter sono ora allineati al registry istituzionale; Sistema Puglia usa un cursore/high-water incrementale invece di rieseguire ogni volta un backfill massivo.
- 2026-09-05 — Aggiunto **Company Watch operativo** sul network commerciale: controllo delle `watch_urls`, snapshot filtrati sui segnali wind/commerciali, storico `new/changed/unchanged`, cadenze A/B/C da 7/14/30 giorni e separazione probatoria (`project_specific=false`, ceiling A2) finché non avviene la riconciliazione project-specific.
- 2026-09-05 — Predisposto workflow GitHub Actions **Wind Radar source and company watch**: trigger giornaliero, esecuzione solo delle fonti/player effettivamente dovuti, stato SQLite persistente via cache, resilienza al guasto di una singola fonte e report JSON/artifact. Il workflow schedulato diventerà attivo solo quando sarà presente sul branch di default; nessuna scrittura automatica nel canonico o su `master`.
- 2026-09-05 — Esteso il motore agent-style v0.6 a **6 adapter istituzionali eseguibili**: MASE VIA, Lazio VIA/PAUR, Toscana GeA, ATOS Toscana FER, Sardegna SIRA VIA/PAUR e Sicilia SI-VVI. Gli adapter riusano endpoint/request mechanics/parsing già maturati in `pv_agent_mvp`, sostituendo i filtri PV con logica wind; raw findings e storico restano separati dal canonico e non chiudono scope automaticamente.
- 2026-09-05 — Portata nella v0.6 l'architettura operativa già collaudata in `pv_agent_mvp`: pianificazione per cadenza, contract comune degli agenti/collector, persistenza raw separata dal canonico, change history e gate probatorio centralizzato. Primo adapter eseguibile: MASE VIA tarato su eolico/repowering/offshore; company, institutional e project watch vengono pianificati come code distinte.
- 2026-09-05 — Avviata **Wind Radar v0.6 — execution intelligence**: nuova baseline di lavoro dai 51 canonici pubblicati in v0.5, priorità a progetti E4–E7 e finestre di procurement/cantiere nei prossimi 12–18 mesi, con ricerca contractor A1/A2 per singolo scope e revisione del ranking solo su evidenza oggettiva.

## v0.5.0 — 2026-09-05

- Promossi **34/38 candidati current** dal discovery v0.4 al canonico tramite promotion gate controllato; il Radar passa a **51 progetti / 11.202,52 MW wind**. I 34 promossi valgono **9.705,62 MW wind + 311 MW BESS**, con BESS sempre separato.
- Restano blocked nel discovery: Med Wind Grecale, Rospo Offshore, Sindia-Macomer 43,4 MW e Le Chiancate.
- Introdotto commercial enrichment completo sui 34 promossi, mantenendo separati owner/developer/advisor/engineering/survey dai contractor esecutivi. Nessun nuovo scope viene chiuso senza evidenza A1/A2 esplicita.
- Aggiunto profilo scope offshore dedicato; corretti Florinas Repowering (E3) e Lujentu (Nardò, Copertino, Galatina).
- La UI carica tutte le tranche commerciali v0.5 nella scheda progetto e nella Contractor view; corretto anche il rendering ridondante “nessun progetto” nella pipeline E0–E8.
- PR #4 mergiata su `master` con commit `f2640616540e02448664677427698d808938520f`; GitHub Pages run `33972645972` **SUCCESS**.

## v0.4.x / v0.3.x — 2026-09-04/05

- 2026-09-05 — Wind contractor lead Tricarico: aggiunto segnale **B** Vestas `WTG supply + installation` dalla fonte company-supplied Rinnovabili.it, corroborata dal comunicato diretto Vestas per ordine/delivery/commissioning; lo scope erection resta aperto finché l'installazione non è confermata da fonte diretta. La Contractor view ora integra anche docpass2 e contractor leads senza alterare la scope coverage A1/A2.
- 2026-09-05 — Wind public/local source pass 2: riconciliata l'identità di Andretta-Bisaccia, aggiunto identity guard ALAS/Alas 2 e genealogia Tricarico/Corona Prima, ricostruita la catena PLT→Plenitude per Tarsia Ovest, aggiunti Comune di Osilo/Nulvi-Ploaghe e nuovi atti territoriali; nessun nuovo scope esecutivo A1/A2 chiuso senza prova diretta.
- 2026-09-04 — Wind document pass 2: acquisiti e letti i cronoprogrammi ALAS e Toritto, REL101/REL102 Fenice e `74402A` SE Casamassima; aggiunti Hydro A1 come progettista opere civili ALAS e ATS Engineering A1 come engineering Fenice senza chiudere scope esecutivi; avviata la nuova classe fonti enti pubblici regionali/provinciali/comunali sui 17 seed.
- 2026-09-04 — Wind enrichment v0.3: contractor hunt + deep-document sui 17 seed, introduzione della scope coverage (**230,9 MW** con almeno uno scope esecutivo A1/A2; **8/108** scope applicabili coperti), Commercial Window, investigation queue, document intelligence e nuove evidenze su Carlentini, Venusia, Nulvi-Ploaghe, Tricarico, Serra Giannina e Greci-Montaguto.
- 2026-09-04 — Review Wind Radar: chiarita la precisione geografica (marker territoriali, non coordinate WTG), aggiunti tooltip a pipeline/timeline, scroll interno alle opportunità e contractor view compatta con selettore azienda.
- 2026-09-04 — Evoluto `docs/wind/` in un Wind Project & Contractor Radar operativo: seed verificato di 17 progetti / 1.496,9 MW eolici, schema E0–E8, MW wind/BESS separati, storico configurazioni, supply chain con fonte/confidenza, 7 KPI, mappa a marker progetto, timeline di cantiere, opportunità responsive, contractor view inversa, dettaglio progetto ed export CSV.
- 2026-09-04 — Sostituito il vecchio dataset monolitico `docs/wind/data.json` con manifest + metadata + 3 chunk progetto; rimossa la dipendenza da librerie JS esterne per la dashboard Wind.
- 2026-09-04 — Avviato `docs/wind/` con Wind Construction Radar MVP: seed iniziale di 15 progetti, filtri, mappa regionale, pipeline per maturità, contractor view e schede progetto.

## Repository maintenance

- 2026-06-02 — Aggiunti file minimi di manutenzione repository: `CURRENT_STATE.md`, `AGENTS.md`, `CHANGELOG.md` e `scripts/check_before_publish.ps1`.
