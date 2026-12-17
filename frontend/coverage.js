(() => {
  "use strict";
  const status = document.getElementById("coverage-status");
  const gaps = document.getElementById("coverage-gaps");
  const provenance = document.getElementById("coverage-provenance");
  if (status && gaps) {
    async function load() {
      try {
        const response = await fetch("/api/pistes?resort=formigal", { cache: "no-store" });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const rows = await response.json();
        if (!Array.isArray(rows)) throw new Error("invalid_catalogue_payload");
        const selected = rows.filter(row => row.resort === "formigal");
        const sectors = new Set(selected.map(row => row.sector).filter(Boolean));
        const geometryMissing = selected.filter(row =>
          row.geometry_status !== "verified" || !row.geometry_geojson || row.geometry_is_valid !== true
        ).length;
        const elevationMissing = selected.filter(row => row.elevation_status !== "verified").length;
        const lengthMissing = selected.filter(row => row.length_status !== "verified").length;
        const sectorLabel = sectors.size === 1 ? "sector" : "sectores";
        const recordLabel = selected.length === 1 ? "registro" : "registros";
        status.textContent = "Formigal: " + sectors.size + " " + sectorLabel + " y " + selected.length +
          " " + recordLabel + " del catálogo. No se declara inventario oficial completo.";
        const items = [
          "Inventario oficial completo y vigente: no cotejado.",
          "Geometría GPS individual no verificada: " + geometryMissing + " de " + selected.length + " registros.",
          "Cotas individuales no verificadas: " + elevationMissing + " de " + selected.length + " registros.",
          "Longitudes de pista no verificadas: " + lengthMissing + " de " + selected.length + " registros.",
          "Estado oficial de apertura/cierre: feed no conectado.",
          "Panticosa: no incluida en esta versión; faltan cotas individuales verificadas y una configuración meteorológica admitida para ese ámbito."
        ];
        gaps.replaceChildren(...items.map(value => {
          const item = document.createElement("li"); item.textContent = value; return item;
        }));
        if (provenance) provenance.textContent =
          "Nombres y dificultad: transcripción del parte público de Aramón. Las cotas heredadas son proxies internos no verificados y no se presentan como mediciones. La presencia en el catálogo no certifica completitud, geometría ni apertura.";
      } catch {
        status.textContent = "Cobertura no verificable: no se pudo leer el catálogo de Formigal.";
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
