/* Vista "Lavori aggiudicati": legge docs/data/awards.json (scripts/build_awards_dataset.py). */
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

  const plain = v => String(v || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  /* Riporta le righe compatte a oggetti leggibili. */
  function decode(data) {
    const at = Object.fromEntries(data.fields.map((name, i) => [name, i]));
    return data.rows.map(r => {
      const place = data.places[r[at.place]];
      const companies = r[at.companies].map(i => ({ id: i, name: data.companies[i][0], tax: data.companies[i][1] }));
      const subs = r[at.subcontractors].map(s => ({
        id: s[0], name: data.companies[s[0]][0], tax: data.companies[s[0]][1], date: s[1], categories: s[2]
      }));
      const a = {
        date: r[at.date], cig: r[at.cig], amount: r[at.amount], description: r[at.description],
        companies, subs, buyer: data.buyers[r[at.buyer]],
        municipality: place[0], province: place[1], region: place[2],
        // Roma e Milano: comuni serviti da piu' filiali.
        branch: place[3], branches: place[3].split(" | "),
        categories: r[at.categories].map(i => data.categories[i]),
        projects: r[at.projects].map(i => {
          const p = data.projects[i];
          return { cup: p[0], title: p[1], segment: p[2], branch: p[3] };
        }),
        notice: r[at.notice], framework: r[at.framework] === 1, otherCups: r[at.other_cups],
        // Senza categoria SOA il tipo di lavoro e' stimato dall'oggetto.
        guessed: r[at.deduced_groups],
        doubtful: r[at.doubtful_amount] === 1
      };
      a.heavy = a.categories.some(c => HEAVY.has(c)) || a.guessed.some(g => HEAVY_GROUPS.has(g));
      a.text = plain([a.cig, a.description, a.buyer, a.municipality, a.province, a.otherCups,
        ...companies.concat(subs).flatMap(c => [c.name, c.tax]), ...a.projects.flatMap(p => [p.cup, p.title])].join(" "));
      return a;
    });
  }

  function categoryTest(value) {
    if (!value) return () => true;
    if (value === "heavy") return a => a.heavy;
    if (value === "none") return a => !a.categories.length && !a.guessed.length;
    const wanted = new Set(GROUPS[value] ? GROUPS[value][1] : [value]);
    return a => a.categories.some(c => wanted.has(c)) || a.guessed.includes(value);
  }

  function filter(awards, f) {
    const words = plain(f.q).split(/\s+/).filter(Boolean);
    const inCategory = categoryTest(f.category);
    const min = Number(f.min) || 0, max = Number(f.max) || Infinity;
    return awards.filter(a =>
      (!f.branch || a.branches.includes(f.branch)) && (!f.province || a.province === f.province) &&
      (a.doubtful ? min === 0 && max === Infinity : a.amount >= min && a.amount <= max) &&
      (!f.from || a.date >= f.from) && (!f.to || a.date <= f.to) &&
      (!f.link || (f.link === "outside") === !a.projects.length) &&
      (!f.subs || a.subs.length > 0) && (!f.framework || (f.framework === "yes") === a.framework) &&
      inCategory(a) && words.every(w => a.text.includes(w)));
  }

  function sort(awards, key, dir) {
    const value = {
      date: a => a.date, amount: a => (a.doubtful ? 0 : a.amount), company: a => a.companies[0].name, buyer: a => a.buyer,
      place: a => a.municipality, branch: a => a.branch
    }[key];
    const sign = dir === "asc" ? 1 : -1;
    return awards.slice().sort((a, b) => {
      const x = value(a), y = value(b);
      const d = typeof x === "number" ? x - y : x.localeCompare(y, "it");
      return d ? d * sign : b.date.localeCompare(a.date) || b.amount - a.amount;
    });
  }

  const noticeUrl = a => `https://pubblicitalegale.anticorruzione.it/esiti/${encodeURIComponent(a.notice)}`;

  /* Una riga per impresa e lavoro: la P.IVA e' la chiave per il CRM. */
  function csv(awards) {
    const cell = v => {
      let t = String(v ?? "").replace(/\s+/g, " ").trim();
      if (/^[=+@-]/.test(t)) t = "'" + t;
      return `"${t.replace(/"/g, '""')}"`;
    };
    const head = ["P.IVA/CF", "Impresa", "Ruolo", "Filiale", "Comune", "Provincia", "Regione", "Data esito", "Importo lavoro EUR",
      "Accordo quadro", "Imprese aggiudicatarie", "Categorie SOA", "Tipo stimato dall'oggetto", "Lavoro", "Committente", "CIG", "CUP", "Progetto nel radar",
      "Data autorizzazione subappalto", "Categorie subappalto", "Link esito"];
    const lines = [head.map(cell).join(";")];
    awards.forEach(a => {
      const row = (c, role, day, cats) => lines.push([
        c.tax, c.name, role, a.branch, a.municipality, a.province, a.region, a.date, a.doubtful ? "" : a.amount, a.framework ? "Sì" : "No",
        a.companies.length, a.categories.join(" | "), a.guessed.map(g => GROUPS[g][0]).join(" | "), a.description, a.buyer, a.cig,
        a.projects.map(p => p.cup).join(" | ") || a.otherCups, a.projects.length ? "Sì" : "No", day, cats, noticeUrl(a)
      ].map(cell).join(";"));
      a.companies.forEach(c => row(c, "Aggiudicatario", "", ""));
      a.subs.forEach(s => row(s, "Subappaltatore", s.date, s.categories));
    });
    return lines.join("\r\n");
  }

  const api = { SOA, GROUPS, HEAVY, HEAVY_GROUPS, decode, filter, sort, csv, noticeUrl, plain };
  if (typeof module !== "undefined") module.exports = api;
  root.Awards = api;
})(typeof window === "undefined" ? globalThis : window);
