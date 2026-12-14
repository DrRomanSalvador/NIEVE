(() => {
  "use strict";
  const labels = {
    formigal: "Formigal",
    panticosa: "Panticosa"
  };
  const status = document.getElementById("coverage-status");
  const gaps = document.getElementById("coverage-gaps");
  const provenance = document.getElementById("coverage-provenance");
  if (!status || !gaps) return;

  function summarize(rows, resort) {
    const selected = rows.filter(row => row.resort === resort);
    const sectors = new Set(selected.map(row => row.sector).filter(Boolean));
    const geometryMissing = selected.filter(row =>
      row.geometry_status !== "verified" || !row.geometry_geojson || row.geometry_is_valid !== true
    ).length;
    const elevationMissing = selected.filter(row => row.elevation_status !== "verified").length;
    const lengthMissing = selected.filter(row => row.length_status !== "verified").length;
    return {
      count: selected.length,
      sectors: sectors.size,
      geometryMissing,
      elevationMissing,
      lengthMissing
    };
  }

  function render(rows) {
    const formigal = summarize(rows, "formigal");
    const panticosa = summarize(rows, "panticosa");
    const sectorWord = count => count === 1 ? "sector" : "sectores";
    const pisteWord = count => count === 1 ? "pista" : "pistas";
    status.textContent =
      labels.formigal + ": " + formigal.sectors + " " + sectorWord(formigal.sectors) + ", " + formigal.count + " " + pisteWord(formigal.count) + " registradas. " +
      "Panticosa: " + (panticosa.count ? "incluida" : "no incluida") +
      (panticosa.count ? " — " + panticosa.sectors + " " + sectorWord(panticosa.sectors) + ", " + panticosa.count + " " + pisteWord(panticosa.count) + " registradas." : ".");
    const missing = [
      "Inventario oficial completo y vigente: cotejo no verificado; el recuento solo describe los registros recibidos por el catálogo.",
      "Geometría GPS individual no verificada: " + (formigal.geometryMissing + panticosa.geometryMissing) +
        " de " + rows.length + " registros.",
      "Cotas individuales no verificadas: " + (formigal.elevationMissing + panticosa.elevationMissing) +
        " de " + rows.length + " registros.",
      "Longitudes de pista no verificadas: " + (formigal.lengthMissing + panticosa.lengthMissing) +
        " de " + rows.length + " registros.",
      "Estado oficial de apertura/cierre: fuente operativa no conectada."
    ];
    gaps.replaceChildren(...missing.map(value => {
      const item = document.createElement("li");
      item.textContent = value;
      return item;
    }));
    if (provenance) provenance.textContent =
      "Fuente nominal: transcripción del parte público de Aramón. La presencia de una pista en el catálogo no certifica que el inventario esté completo ni informa de su apertura.";
  }

  async function load() {
    try {
      const response = await fetch("/api/pistes", { cache: "no-store" });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const rows = await response.json();
      if (!Array.isArray(rows)) throw new Error("invalid_catalogue_payload");
      render(rows);
    } catch {
      status.textContent = "Cobertura no verificable: no se pudo leer el catálogo. No se declara cobertura completa.";
      gaps.replaceChildren();
      const item = document.createElement("li");
      item.textContent = "Inventario, geometría, cotas y longitudes no disponibles en esta sesión.";
      gaps.appendChild(item);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", load, { once: true });
  } else {
    load();
  }
})();
