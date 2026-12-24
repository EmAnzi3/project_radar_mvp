/* Lettura dei file compatti per filiale. Stessa logica di scripts/shard_codec.py. */
(function (root) {
  "use strict";

  const FORMAT = 2;
  const OPENCUP_URL = "https://www.opencup.gov.it/portale/progetto/-/cup/";
  const MAPS_URL = "https://www.google.com/maps/search/?api=1&query=";
  const LEVEL_LABELS = {
    none: "Nessun match ANAC",
    technical: "CIG ANAC collegato",
    small: "Affidamento ANAC <100k",
    review: "ANAC da verificare",
    confirmed: "Aggiudicatario ANAC >=100k"
  };
  const MAPS_SOURCE = {
    named_poi: "project_title",
    named_poi_with_street: "project_title+opencup_address"
  };
  const MAPS_CONFIDENCE = { street_without_number: "medium", named_poi: "medium_high" };

  const empty = () => "";
  const zero = () => 0;
  const firstAward = field => r => (r.awards.length ? r.awards[0][field] : "");

  function awardWeight(award, row) {
    const amount = Number(award.award_amount_eur) || 0;
    const value = Number(row.project_value) || 0;
    if (!amount || !value) return "";
    const ratio = amount / value;
    if (ratio >= 0.5) return "Appalto principale / molto rilevante";
    if (ratio >= 0.1) return "Lotto rilevante";
    if (ratio >= 0.01) return "Lotto / servizio significativo";
    return "Affidamento minore";
  }

  function contractorsSummary(r) {
    const names = new Set();
    r.awards.forEach(a => a.contractors.split("|").forEach(n => {
      if (n.trim()) names.add(n.trim());
    }));
    if (!names.size) return "";
    const first = names.values().next().value;
    return first + (names.size > 1 ? ` + altri ${names.size - 1} OE` : "");
  }

  function cupYear(r) {
    const year = r.cup.slice(4, 6);
    if (!/^[0-9]{2}$/.test(year)) return null;
    return Number(year) + (Number(year) <= 40 ? 2000 : 1900);
  }

  function levelDetail(r) {
    switch (r.anac_level) {
      case "confirmed": return `${r.anac_confirmed_awards_count} affidamento/i ANAC coerente/i con importo >=100k.`;
      case "small": return `${r.anac_small_awards_count} affidamento/i ANAC sotto soglia 100k.`;
      case "review": return "Dati ANAC presenti, ma non classificati come aggiudicatario confermato.";
      case "technical": return `${r.anac_match_cig_count} CIG collegato/i al CUP nei dati ANAC.`;
      default: return "";
    }
  }

  // Equivalente di urllib.parse.quote_plus.
  function quotePlus(value) {
    return encodeURIComponent(value)
      .replace(/[!'()*]/g, c => "%" + c.charCodeAt(0).toString(16).toUpperCase())
      .replace(/%20/g, "+");
  }

  const AWARD_RULES = [
    ["cig", empty],
    ["contractors", empty],
    ["contractor_tax_codes", empty],
    ["award_amount_eur", empty],
    ["award_share_pct", empty],
    ["award_weight", awardWeight],
    ["ratio_note", empty],
    ["award_date", empty],
    ["award_result", () => "AGGIUDICATA"],
    ["award_criteria", empty],
    ["included_services", empty],
    ["id_aggiudicazione", empty],
    ["award_source", empty]
  ];
  const RULES = [
    ["cup", empty],
    ["title", empty],
    ["segment", () => "Edilizia"],
    ["category", empty],
    ["region", empty],
    ["province", empty],
    ["municipality", empty],
    ["address", empty],
    ["project_value", zero],
    ["client", empty],
    ["branch", (r, branch) => branch],
    ["branch_candidates", r => r.branch],
    ["branch_confidence", () => "alta"],
    ["branch_assignment_method", () => "exact_or_alias_province"],
    ["awards", () => []],
    ["awards_count", r => r.awards.length],
    ["has_anac", r => r.awards.length > 0],
    ["source", r => (r.has_anac ? "ANAC" : "OpenCUP")],
    ["sources", r => (r.has_anac ? ["OpenCUP", "ANAC"] : ["OpenCUP"])],
    ["cig", firstAward("cig")],
    ["contractors", firstAward("contractors")],
    ["contractor_tax_codes", firstAward("contractor_tax_codes")],
    ["award_date", firstAward("award_date")],
    ["award_result", firstAward("award_result")],
    ["award_amount_eur", firstAward("award_amount_eur")],
    ["award_share_pct", firstAward("award_share_pct")],
    ["award_weight", firstAward("award_weight")],
    ["ratio_note", empty],
    ["id", r => (r.has_anac ? `ANAC::${r.cup}::${r.cig}` : `OPENCUP::${r.cup}`)],
    ["source_url", r => OPENCUP_URL + r.cup],
    ["contractors_summary", contractorsSummary],
    ["cup_year", cupYear],
    ["quality_flags", r => (r.has_anac ? [] : ["NO_ANAC_MATCH"])],
    ["commercial_score", zero],
    ["data_reliability", () => "BASSA"],
    ["anac_level", r => (r.has_anac ? "confirmed" : "none")],
    ["anac_match_cig_count", zero],
    ["anac_enriched_cig_count", zero],
    ["anac_confirmed_awards_count", r => r.awards_count],
    ["anac_small_awards_count", zero],
    ["anac_review_awards_count", zero],
    ["anac_level_label", r => LEVEL_LABELS[r.anac_level] || ""],
    ["anac_level_detail", levelDetail]
  ];
  const MAPS_RULES = [
    ["maps_query", r => [r.address, r.municipality, r.province, r.region, "Italia"].filter(Boolean).join(", ")],
    ["maps_url", r => MAPS_URL + quotePlus(r.maps_query)],
    ["maps_source", r => MAPS_SOURCE[r.maps_precision] || "opencup_address"],
    ["maps_confidence", r => MAPS_CONFIDENCE[r.maps_precision] || "high"]
  ];

  function fill(rules, data, extra) {
    const out = {};
    for (const [name, rule] of rules) {
      out[name] = name in data ? data[name] : rule(out, extra);
    }
    return out;
  }

  function decodeRecord(data, branch) {
    const row = {};
    for (const [name, rule] of RULES) {
      if (name === "awards") {
        row.awards = (data.awards || []).map(a => Object.assign(fill(AWARD_RULES, a, row), a));
      } else {
        row[name] = name in data ? data[name] : rule(row, branch);
      }
    }
    if (data.maps_precision) {
      row.maps_precision = data.maps_precision;
      for (const [name, rule] of MAPS_RULES) {
        row[name] = name in data ? data[name] : rule(row);
      }
    }
    for (const name in data) {
      if (!(name in row)) row[name] = data[name];
    }
    return row;
  }

  function decodeContainer(container) {
    if (!container || Array.isArray(container) || !("format" in container)) return container;
    if (container.format !== FORMAT) {
      throw new Error("Formato dati non supportato: ricaricare la pagina.");
    }
    return Object.assign({}, container, {
      projects: container.projects.map(r => decodeRecord(r, container.branch))
    });
  }

  const api = { decodeContainer, decodeRecord };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ShardCodec = api;
})(typeof window !== "undefined" ? window : globalThis);
