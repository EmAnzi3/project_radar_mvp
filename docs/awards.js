/* Esiti ANAC nell'elenco della filiale. Legge docs/data/awards/<filiale>.json (scripts/build_awards_dataset.py):
   gli esiti collegati completano la scheda del progetto, gli altri diventano record "work". */
(function (root) {
  "use strict";

  const SOA = {
    "OG 1": "Edifici civili e industriali", "OG 2": "Restauro beni tutelati", "OG 3": "Strade, ponti, ferrovie",
    "OG 4": "Gallerie", "OG 5": "Dighe", "OG 6": "Acquedotti, gasdotti, fognature", "OG 7": "Opere marittime e dragaggi",
    "OG 8": "Opere fluviali e di difesa", "OG 9": "Impianti di produzione energia", "OG 10": "Trasformazione e distribuzione energia",
    "OG 11": "Impianti tecnologici", "OG 12": "Bonifica ambientale", "OG 13": "Ingegneria naturalistica",
    "OS 1": "Lavori in terra", "OS 2-A": "Superfici decorate tutelate", "OS 2-B": "Beni archivistici e librari",
    "OS 3": "Impianti idrico-sanitari", "OS 4": "Ascensori e trasportatori", "OS 5": "Impianti antintrusione",
    "OS 6": "Finiture in legno, metallo, vetro", "OS 7": "Finiture edili", "OS 8": "Impermeabilizzazione",
    "OS 9": "Segnaletica luminosa e traffico", "OS 10": "Segnaletica stradale", "OS 11": "Apparecchiature strutturali speciali",
    "OS 12-A": "Barriere stradali", "OS 12-B": "Barriere paramassi", "OS 13": "Strutture prefabbricate in c.a.",
    "OS 14": "Smaltimento rifiuti", "OS 15": "Pulizia acque", "OS 16": "Centrali di produzione energia",
    "OS 17": "Linee telefoniche", "OS 18-A": "Strutture in acciaio", "OS 18-B": "Facciate continue",
    "OS 19": "Reti di telecomunicazione", "OS 20-A": "Rilevamenti topografici", "OS 20-B": "Indagini geognostiche",
    "OS 21": "Opere strutturali speciali", "OS 22": "Potabilizzazione e depurazione", "OS 23": "Demolizioni",
    "OS 24": "Verde e arredo urbano", "OS 25": "Scavi archeologici", "OS 26": "Pavimentazioni speciali",
    "OS 27": "Trazione elettrica", "OS 28": "Impianti termici", "OS 29": "Armamento ferroviario",
    "OS 30": "Impianti elettrici e reti", "OS 31": "Impianti di mobilità sospesa", "OS 32": "Strutture in legno",
    "OS 33": "Coperture speciali", "OS 34": "Barriere antirumore", "OS 35": "Interventi a basso impatto (no-dig)"
  };
  const GROUPS = {
    earth: ["Movimento terra, fondazioni, demolizioni", ["OS 1", "OS 12-B", "OS 21", "OS 23", "OS 35"]],
    roads: ["Strade, ponti, gallerie, ferrovie", ["OG 3", "OG 4", "OS 12-A", "OS 26", "OS 29"]],
    water: ["Reti, acquedotti, opere idrauliche", ["OG 5", "OG 6", "OG 7", "OG 8", "OG 13", "OS 22"]],
    waste: ["Bonifiche e smaltimento", ["OG 12", "OS 14"]],
    energy: ["Energia", ["OG 9", "OG 10", "OS 16"]],
    buildings: ["Edifici e restauro", ["OG 1", "OG 2"]]
  };
  const HEAVY_GROUPS = new Set(["earth", "roads", "water", "waste"]);
  const HEAVY = new Set([...HEAVY_GROUPS].flatMap(k => GROUPS[k][1]));

  const SOURCE = "Pubblicità legale ANAC";
  // Segmento prevalente nei progetti del radar con la stessa categoria o lo stesso tipo di lavoro.
  const ROADS = "Lavori pubblici strade", NETWORKS = "Impiantisti sottoservizi", BUILDINGS = "Edilizia", WASTE = "Bonifiche e gestione rifiuti";
  const SEGMENT = {
    "OG 3": ROADS, "OG 4": ROADS, "OG 10": ROADS, "OS 9": ROADS, "OS 10": ROADS, "OS 12-A": ROADS, "OS 12-B": ROADS, "OS 21": ROADS, "OS 26": ROADS, "OS 29": ROADS,
    "OG 5": NETWORKS, "OG 6": NETWORKS, "OG 7": NETWORKS, "OG 8": NETWORKS, "OG 12": WASTE, "OG 13": NETWORKS, "OS 14": WASTE, "OS 22": NETWORKS, "OS 35": NETWORKS,
    "OS 23": "Demolizioni"
  };
  const GROUP_SEGMENT = { roads: ROADS, water: NETWORKS, waste: WASTE, earth: ROADS, energy: BUILDINGS, buildings: BUILDINGS };
  let patterns = null;

  const isWork = r => r.record_type === "work";
  const noticeUrl = id => `https://pubblicitalegale.anticorruzione.it/esiti/${encodeURIComponent(id)}`;
  const mapsUrl = q => "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(q);

  function guess(text) {
    if (!patterns) return [];
    const clean = String(text || "").toLowerCase().replace(/segnaletica (?:stradale|orizzontale|verticale)/g, "");
    return Object.keys(patterns).filter(name => patterns[name].test(clean));
  }

  /* Tipi di lavoro: dalla categoria SOA se ANAC la indica, altrimenti stimati dal titolo. */
  function types(r) {
    if (!r.work_types) {
      const soa = r.soa || [];
      r.work_types = soa.length ? Object.keys(GROUPS).filter(g => soa.some(c => GROUPS[g][1].includes(c))) : guess(r.title);
    }
    return r.work_types;
  }

  function matchesType(r, value) {
    if (!value) return true;
    if (value === "heavy") return types(r).some(g => HEAVY_GROUPS.has(g));
    return types(r).includes(value);
  }

  function segmentOf(soa, groups) {
    if (soa.length) return SEGMENT[soa[0]] || BUILDINGS;
    return groups.length ? GROUP_SEGMENT[groups[0]] : "Da classificare";
  }

  function awardOf(row) {
    return {
      cig: row.cig, contractors: row.companies.map(c => c[0]).join(" | "), contractor_tax_codes: row.companies.map(c => c[1] || "n.d.").join(" | "),
      award_amount_eur: row.doubtful_amount ? "" : row.amount, award_date: row.date, award_result: "AGGIUDICATA", award_source: SOURCE
    };
  }

  function enrich(award, row) {
    award.notice_date = row.date;
    award.notice_url = noticeUrl(row.notice);
    award.soa = row.categories;
    award.framework = row.framework === 1;
  }

  function addToProject(p, row) {
    p.awards = Array.isArray(p.awards) ? p.awards : [];
    let award = p.awards.find(a => a && a.cig === row.cig);
    if (!award) {
      award = awardOf(row);
      p.awards.push(award);
      p.has_anac = true;
      p.awards_count = Number(p.awards_count || 0) + 1;
      p.anac_match_cig_count = Number(p.anac_match_cig_count || 0) + 1;
      p.anac_enriched_cig_count = Number(p.anac_enriched_cig_count || 0) + 1;
      if (!["confirmed", "review"].includes(p.anac_level)) {
        // Un importo ben oltre il valore del progetto fa pensare a un accordo che ne copre altri.
        const coherent = !row.doubtful_amount && row.amount <= Number(p.project_value || 0) * 1.2;
        p.anac_level = coherent ? "confirmed" : "review";
        p.anac_level_label = coherent ? "Aggiudicatario ANAC >=100k" : "ANAC da verificare";
        p.anac_level_detail = coherent ? "" : "Importo dell'esito superiore al valore del progetto";
        if (coherent) p.anac_confirmed_awards_count = Number(p.anac_confirmed_awards_count || 0) + 1;
        else p.anac_review_awards_count = Number(p.anac_review_awards_count || 0) + 1;
      }
      if (!p.contractors) p.contractors = award.contractors;
      if (!p.award_date) { p.award_date = row.date; p.award_result = "AGGIUDICATA"; }
    }
    enrich(award, row);
    p.soa = [...new Set((p.soa || []).concat(row.categories))];
    if (!p.latest_notice || row.date >= p.latest_notice) {
      p.latest_notice = row.date;
      p.latest_amount = row.doubtful_amount ? 0 : row.amount;
    }
  }

  function toRecord(row) {
    const [municipality, province, region, branches] = row.place;
    const several = branches.includes(" | "), unknown = branches === "DA VERIFICARE";
    const award = awardOf(row);
    enrich(award, row);
    const query = [municipality, province].filter(Boolean).join(", ");
    return {
      record_type: "work", title: row.description || "Oggetto non indicato", cup: row.other_cups, cig: row.cig,
      segment: segmentOf(row.categories, row.deduced_groups), region, province, municipality,
      branch: unknown ? "NON ASSEGNATA" : several ? "AMBIGUA" : branches, branch_candidates: unknown ? "" : branches,
      project_value: row.doubtful_amount ? "" : row.amount, doubtful_amount: row.doubtful_amount === 1, client: row.buyer,
      awards: [award], awards_count: 1, contractors: award.contractors, contractor_tax_codes: award.contractor_tax_codes,
      award_date: row.date, award_result: "AGGIUDICATA", latest_notice: row.date, has_anac: true,
      anac_level: row.doubtful_amount ? "review" : "confirmed", anac_level_label: row.doubtful_amount ? "ANAC da verificare" : "Aggiudicatario ANAC >=100k",
      anac_match_cig_count: 1, anac_enriched_cig_count: 1,
      anac_confirmed_awards_count: row.doubtful_amount ? 0 : 1, anac_review_awards_count: row.doubtful_amount ? 1 : 0,
      soa: row.categories, work_types: row.categories.length ? null : row.deduced_groups, source_url: noticeUrl(row.notice),
      maps_url: query ? mapsUrl(query) : "", maps_query: query,
      subcontractors: row.subcontractors.map(s => ({ name: s[0][0], tax_code: s[0][1], date: s[1], categories: s[2], source: "ANAC" }))
    };
  }

  /* Un solo elenco: i progetti completati dagli esiti, piu' i lavori senza progetto. */
  function merge(projects, data) {
    patterns = Object.fromEntries(Object.entries(data.group_patterns).map(([k, v]) => [k, new RegExp(v)]));
    const byCup = new Map();
    projects.forEach(p => {
      const cup = String(p.cup || "").toUpperCase();
      if (cup) byCup.set(cup, (byCup.get(cup) || []).concat(p));
    });
    const works = [];
    data.rows.forEach(values => {
      const row = Object.fromEntries(data.fields.map((name, i) => [name, values[i]]));
      row.companies = row.companies.map(i => data.companies[i]);
      row.subcontractors = row.subcontractors.map(s => [data.companies[s[0]], s[1], s[2]]);
      row.categories = row.categories.map(i => data.categories[i]);
      row.place = data.places[row.place];
      row.buyer = data.buyers[row.buyer];
      if (row.cups.length) row.cups.forEach(cup => (byCup.get(cup) || []).forEach(p => addToProject(p, row)));
      else works.push(toRecord(row));
    });
    // Prima i contratti piu' recenti: sono le imprese che stanno per iniziare.
    const day = a => a.notice_date || a.award_date || "";
    projects.forEach(p => { if (p.latest_notice) p.awards.sort((a, b) => day(b).localeCompare(day(a))); });
    return projects.concat(works);
  }

  /* Primo giorno del periodo, contato dall'ultimo esito disponibile. */
  function since(lastDate, days) {
    const from = new Date(lastDate + "T12:00:00Z");
    from.setUTCDate(from.getUTCDate() - Number(days) + 1);
    return from.toISOString().slice(0, 10);
  }

  function tagsHtml(r, escape) {
    const tags = [];
    if (isWork(r)) tags.push('<span class="tag tag-work" title="Lavoro aggiudicato senza un progetto OpenCUP nel radar">Senza progetto OpenCUP</span>');
    if (r.doubtful_amount) tags.push('<span class="tag tag-check">Importo da verificare</span>');
    if ((r.awards || []).some(a => a && a.framework)) tags.push('<span class="tag tag-framework" title="L\'importo è un massimale: i lavori partono con i contratti attuativi">Accordo quadro</span>');
    (r.soa || []).forEach(c => tags.push(`<span class="tag tag-soa" title="${escape(SOA[c] || "")}">${escape(c)}</span>`));
    return tags.join("");
  }

  /* Una riga per impresa e contratto: la P.IVA e' la chiave per il CRM. */
  function companiesCsv(records, from) {
    const cell = v => {
      let t = String(v ?? "").replace(/\s+/g, " ").trim();
      if (/^[=+@-]/.test(t)) t = "'" + t;
      return `"${t.replace(/"/g, '""')}"`;
    };
    const head = ["P.IVA/CF", "Impresa", "Ruolo", "Filiale", "Regione", "Provincia", "Comune", "Segmento", "Data", "Importo contratto EUR",
      "Accordo quadro", "Categorie SOA", "Tipo di lavoro", "Lavoro", "Committente", "CIG", "CUP", "Progetto OpenCUP", "Link"];
    const lines = [head.map(cell).join(";")];
    records.forEach(r => {
      const branch = r.branch === "AMBIGUA" ? r.branch_candidates : r.branch;
      const add = (tax, name, role, day, amount, framework, soa, cig, link) => lines.push([
        tax === "n.d." ? "" : tax, name, role, branch, r.region, r.province, r.municipality, r.segment, day, amount, framework ? "Sì" : "",
        soa.join(" | "), types(r).map(g => GROUPS[g][0]).join(" | "), r.title, r.client, cig, r.cup, isWork(r) ? "No" : "Sì", link
      ].map(cell).join(";"));
      (r.awards || []).forEach(a => {
        const day = a.notice_date || a.award_date || "";
        if (!a.contractors || (from && day < from)) return;
        const names = a.contractors.split(" | "), taxes = String(a.contractor_tax_codes || "").split(" | "), seen = new Set();
        names.forEach((name, i) => {
          const id = taxes[i] && taxes[i] !== "n.d." ? taxes[i] : name;
          if (seen.has(id)) return;
          seen.add(id);
          const amount = Math.round(Number(a.award_amount_eur) || 0) || "";
          add(taxes[i] || "", name, "Aggiudicatario", day, amount, a.framework, a.soa || [], a.cig, a.notice_url || r.source_url || "");
        });
      });
      (r.subcontractors || []).forEach(s => {
        if (from && (s.date || "") < from) return;
        add(s.tax_code, s.name, "Subappaltatore", s.date, "", false, s.categories || [], s.cig || (isWork(r) ? r.cig : ""), r.source_url || "");
      });
    });
    return lines.join("\r\n");
  }

  const api = { SOA, GROUPS, HEAVY_GROUPS, merge, types, matchesType, isWork, since, tagsHtml, companiesCsv, guess };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Awards = api;
})(typeof window === "undefined" ? globalThis : window);
