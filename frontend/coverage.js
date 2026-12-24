(() => {
  "use strict";
  const status = document.getElementById("coverage-status");
  const gaps = document.getElementById("coverage-gaps");
  const provenance = document.getElementById("coverage-provenance");
  if (status && gaps) {
    async function fetchWithTimeout(url) {
      const controller = new AbortController();
      const timer = window.setTimeout(() => controller.abort(), 10000);
      try {
        const response = await fetch(url, { cache: "no-store", signal: controller.signal });
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      } finally {
        window.clearTimeout(timer);
      }
    }
    async function load() {
      try {
        const [formigal, panticosa] = await Promise.all([
          fetchWithTimeout("/api/pistes?resort=formigal"),
          fetchWithTimeout("/api/pistes?resort=panticosa")
        ]);
        if (!Array.isArray(formigal) || !Array.isArray(panticosa)) throw new Error("invalid_catalogue_payload");
        const selected = [...formigal, ...panticosa];
        const geometryMissing = selected.filter(row =>
          row.geometry_status !== "verified" || !row.geometry_geojson || row.geometry_is_valid !== true
        ).length;
        const elevationMissing = selected.filter(row => row.elevation_status !== "verified").length;
        const lengthMissing = selected.filter(row => row.length_status !== "verified").length;
        const sectors = new Set(selected.map(row => row.sector).filter(Boolean));
        const totalUnit = selected.length === 1 ? "pista" : "pistas";
        const sectorUnit = sectors.size === 1 ? "sector" : "sectores";
        const panticosaUnit = panticosa.length === 1 ? "pista" : "pistas";
        status.textContent = "Inventario declarado: " + selected.length + " " + totalUnit + " (" +
          formigal.length + " Formigal; " + panticosa.length + " Panticosa) en " +
          sectors.size + " " + sectorUnit + ". No equivale a cobertura oficial.";
        const items = [
          "Inventario oficial completo y vigente: no cotejado.",
          "Geometría GIS individual no verificada: " + geometryMissing + " de " + selected.length + " registros.",
          "Cotas individuales no verificadas: " + elevationMissing + " de " + selected.length + " registros.",
          "Longitudes de pista no verificadas: " + lengthMissing + " de " + selected.length + " registros.",
          "Estado oficial de apertura/cierre: feed no conectado.",
          "Panticosa está incluida en el inventario declarado (" + panticosa.length + " " +
            panticosaUnit + "); API meteorológica configurada, disponibilidad en vivo no verificada en esta vista."
        ];
        gaps.replaceChildren(...items.map(value => {
          const item = document.createElement("li"); item.textContent = value; return item;
        }));
        if (provenance) provenance.textContent =
          "Nombres y dificultad: transcripción del parte público de Aramón. Las cotas heredadas son proxies internos no verificados y no se presentan como mediciones. La presencia en el catálogo no certifica completitud, geometría, GIS oficial ni apertura.";
      } catch (error) {
        status.textContent = "Cobertura no verificable: " + error.message;
        gaps.replaceChildren();
        const item = document.createElement("li");
        item.textContent = "No se declara cobertura, geometría, cotas ni longitudes verificadas.";
        gaps.appendChild(item);
      }
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", load, { once: true });
    else load();
  }
  const module = document.createElement("script");
  module.src = "/static/p0-executive.js";
  module.defer = true;
  module.onerror = () => console.error("P0 executive module unavailable");
  document.head.appendChild(module);
})();