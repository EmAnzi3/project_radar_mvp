/* Etichette e riquadro dei subappaltatori nella scheda progetto. */
(function (root) {
  "use strict";

  const CATEGORIES = {
    "OG 1": "Edifici", "OG 2": "Restauro", "OG 3": "Strade e ponti", "OG 4": "Opere nel sottosuolo",
    "OG 5": "Dighe", "OG 6": "Acquedotti e fognature", "OG 7": "Opere marittime", "OG 8": "Opere fluviali",
    "OG 9": "Impianti di produzione elettrica", "OG 10": "Rete elettrica e illuminazione",
    "OG 11": "Impianti tecnologici", "OG 12": "Bonifiche ambientali", "OG 13": "Ingegneria naturalistica",
    "OS 1": "Lavori in terra", "OS 2": "Superfici decorate", "OS 2-A": "Superfici decorate",
    "OS 2-B": "Beni librari", "OS 3": "Impianti idrico-sanitari", "OS 4": "Ascensori e trasportatori",
    "OS 5": "Impianti antintrusione", "OS 6": "Finiture e serramenti", "OS 7": "Finiture edili",
    "OS 8": "Impermeabilizzazioni", "OS 9": "Segnaletica luminosa", "OS 10": "Segnaletica stradale",
    "OS 11": "Apparecchiature strutturali", "OS 12": "Barriere stradali", "OS 12-A": "Barriere stradali",
    "OS 12-B": "Barriere paramassi", "OS 13": "Prefabbricati in cemento", "OS 14": "Impianti rifiuti",
    "OS 15": "Pulizia acque", "OS 16": "Centrali elettriche", "OS 17": "Linee telefoniche",
    "OS 18": "Carpenteria metallica", "OS 18-A": "Carpenteria in acciaio", "OS 18-B": "Facciate continue",
    "OS 19": "Reti di telecomunicazione", "OS 20": "Rilievi topografici", "OS 20-A": "Rilievi topografici",
    "OS 20-B": "Indagini geognostiche", "OS 21": "Fondazioni e opere strutturali speciali",
    "OS 22": "Potabilizzazione e depurazione", "OS 23": "Demolizioni", "OS 24": "Verde e arredo urbano",
    "OS 25": "Scavi archeologici", "OS 26": "Pavimentazioni speciali", "OS 27": "Trazione elettrica",
    "OS 28": "Impianti termici", "OS 29": "Armamento ferroviario", "OS 30": "Impianti elettrici",
    "OS 31": "Mobilità sospesa", "OS 32": "Strutture in legno", "OS 33": "Coperture speciali",
    "OS 34": "Barriere antirumore", "OS 35": "Lavori a basso impatto", "FB": "Forniture", "FS": "Servizi",
    "AA": "Altro"
  };
  // Prefissi ATECO, dal piu' specifico al piu' generico.
  const ATECO = [
    ["43.11", "Demolizioni"], ["43.12", "Scavi e preparazione cantiere"], ["43.13", "Trivellazioni"],
    ["43.21", "Impianti elettrici"], ["43.22", "Impianti idraulici e termici"], ["43.29", "Altri impianti"],
    ["43.31", "Intonaci"], ["43.32", "Serramenti e cartongessi"], ["43.33", "Pavimenti e rivestimenti"],
    ["43.34", "Tinteggiatura e vetri"], ["43.39", "Finiture edili"], ["43.91", "Coperture"],
    ["43.99", "Lavori specializzati di costruzione"], ["41", "Edifici"], ["42.11", "Strade"], ["42.12", "Ferrovie"],
    ["42.13", "Ponti e gallerie"], ["42.21", "Reti idriche"], ["42.22", "Reti elettriche"],
    ["42.91", "Opere idrauliche"], ["42", "Opere civili"], ["25.11", "Carpenteria metallica"],
    ["25.12", "Serramenti in metallo"], ["49.41", "Trasporto merci"], ["77.3", "Noleggio macchinari"],
    ["81.30", "Verde"]
  ];
  const VISIBLE = 50;
  const EXPORT_LIMIT = 100;
  const RECENT_DAYS = 183;

  function list(record) {
    return record && Array.isArray(record.subcontractors) ? record.subcontractors : [];
  }

  function activity(item) {
    if (item.categories) return item.categories.map(c => CATEGORIES[c] || c).join(", ");
    const match = ATECO.find(([prefix]) => String(item.ateco || "").startsWith(prefix));
    return match ? match[1] : "";
  }

  function italianDate(value) {
    return String(value || "").split("-").reverse().join("/");
  }

  function isRecent(record, now) {
    const limit = new Date((now || Date.now()) - RECENT_DAYS * 86400000).toISOString().slice(0, 10);
    return list(record).some(item => (item.date || "") >= limit);
  }

  function searchText(record) {
    return list(record).map(item => `${item.name} ${item.tax_code}`).join(" ");
  }

  function itemHtml(item, escape) {
    const facts = [
      activity(item),
      item.date ? "autorizzato il " + italianDate(item.date) : "",
      item.source ? "Fonte: " + item.source : ""
    ].filter(Boolean).join(" · ");
    return `
      <div class="oe-item">
        <strong>${escape(item.name)}</strong>
        <small>P.IVA/CF: ${escape(item.tax_code)}</small>
        ${facts ? `<small>${escape(facts)}</small>` : ""}
        ${item.work ? `<small>${escape(item.work)}</small>` : ""}
      </div>`;
  }

  function detailsHtml(record, escape) {
    const items = list(record);
    if (!items.length) return "";
    const latest = items[0].date ? ` - ultimo ${italianDate(items[0].date)}` : "";
    const hidden = items.length - VISIBLE;
    return `
      <details class="oe-details">
        <summary>Subappaltatori (${items.length})${latest}</summary>
        <div class="oe-list">
          ${items.slice(0, VISIBLE).map(item => itemHtml(item, escape)).join("")}
          ${hidden > 0 ? `<div class="oe-more">+ altri ${hidden}, meno recenti</div>` : ""}
        </div>
      </details>`;
  }

  // Una cella Excel non supera 32.767 caratteri.
  function exportText(record, field) {
    const items = list(record);
    const text = items.slice(0, EXPORT_LIMIT).map(item => item[field]).join(" | ");
    return items.length > EXPORT_LIMIT ? `${text} | + altri ${items.length - EXPORT_LIMIT}` : text;
  }

  const api = { list, activity, isRecent, searchText, detailsHtml, exportText };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Subcontractors = api;
})(typeof window !== "undefined" ? window : globalThis);
