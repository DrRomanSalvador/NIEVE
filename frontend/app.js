const $ = (selector) => document.querySelector(selector);
const state = { rows: [], selected: null, alerts: [], alertFilter: "all", alertSummary: null, busy: false, currentPayload: null, selectedHorizon: "24h", pollTimer: null, playTimer: null, persistenceReady: null, persistenceState: "checking", persistenceDetail: null, mapConfig: null, mapPistes: null, mapSectors: null };
const horizonLabels = { "24h":"24 horas", "48h":"48 horas", "72h":"72 horas", "7d":"7 días", "14d":"14 días" };

function newCycleId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") return window.crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, char => {
    const random = Math.random() * 16 | 0;
    return (char === "x" ? random : (random & 3 | 8)).toString(16);
  });
}
function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[char]);
}
function setConnection(online, label, source = "") {
  $("#connection-dot").className = "connection-dot " + (online ? "online" : "offline");
  $("#connection-label").textContent = label;
  $("#source-label").textContent = source;
}
function renderPersistenceBanner() {
  const banner = $("#persistence-banner");
  if (!banner) return;
  banner.hidden = state.persistenceReady === true;
  if (banner.hidden) return;
  const detail = state.persistenceDetail ? " · " + state.persistenceDetail : "";
  $("#persistence-banner-detail").textContent = "Estado: " + state.persistenceState + detail;
  banner.dataset.state = state.persistenceState || "unknown";
}
async function refreshPersistenceStatus() {
  try {
    const response = await fetch("/ready", { cache: "no-store" });
    let payload = {};
    try { payload = await response.json(); } catch { payload = {}; }
    if (response.ok && payload.status === "ready") {
      state.persistenceReady = true;
      state.persistenceState = "ready";
      state.persistenceDetail = null;
    } else {
      const readiness = payload.persistence || payload.detail?.persistence || {};
      state.persistenceReady = false;
      state.persistenceState = readiness.status || (response.status === 503 ? "not_ready" : "connection_error");
      state.persistenceDetail = readiness.detail || ("HTTP " + response.status);
    }
  } catch {
    state.persistenceReady = false;
    state.persistenceState = "connection_error";
    state.persistenceDetail = "No se pudo consultar /ready";
  }
  renderPersistenceBanner();
  return state.persistenceReady;
}
function persistenceFailureText() {
  if (state.persistenceState === "schema_missing") return "La persistencia no está disponible (schema_missing; migración pendiente). La simulación no se ha ejecutado y no se han guardado resultados.";
  if (state.persistenceState === "connection_error") return "No se pudo verificar la conexión con PostgreSQL. La simulación no se ha ejecutado y no se han guardado resultados.";
  if (state.persistenceReady === false) return "La persistencia no está disponible (" + state.persistenceState + "). La simulación no se ha ejecutado y no se han guardado resultados.";
  return "La API respondió HTTP 503. No se ha recibido un resultado ni se puede confirmar su persistencia.";
}
function provenance(meta) {
  if (!meta) return "Procedencia meteorológica no informada.";
  if (meta.synthetic || meta.source === "synthetic_demo") return "FIXTURE · datos de demostración; no son observaciones reales.";
  const source = meta.source === "open_meteo" ? "Open-Meteo · previsión horaria · MODELADO" : "Proveedor meteorológico · MODELADO";
  const freshness = meta.stale ? "caché desactualizada" : meta.served_from_cache ? "caché reciente" : "consulta al proveedor";
  return source + " · " + freshness + (meta.fetched_at ? " · " + meta.fetched_at : "");
}
function snowProvenance(payload) {
  const obs = payload.snow_observation;
  if (obs) return "MEDIDA_ESTACION_PUBLICA · Aramón · rango sectorial " + obs.depth_min_cm + "–" + obs.depth_max_cm +
    " cm · " + (obs.observed_at || "fecha no disponible") + ". No es una medición individual de esta pista.";
  if (payload.snow_report_provenance?.stale) return "MEDIDA_ESTACION_PUBLICA · parte desactualizado; no se usa. Estado inicial MODELADO.";
  return "AUSENTE / NO VERIFICADO · sin observación sectorial fresca; SWE inicial MODELADO, no medido.";
}
function renderSectors() {
  const current = $("#sector").value;
  const sectors = [...new Set(state.rows.map(row => row.sector).filter(Boolean))].sort((a,b) => a.localeCompare(b,"es"));
  $("#sector").innerHTML = '<option value="">Todos los sectores</option>' +
    sectors.map(s => '<option value="' + escapeHTML(s) + '">' + escapeHTML(s) + '</option>').join("");
  $("#sector").value = sectors.includes(current) ? current : "";
}
function renderList() {
  const query = $("#filter").value.trim().toLocaleLowerCase("es");
  const sector = $("#sector").value;
  const filtered = state.rows.filter(p =>
    (!sector || p.sector === sector) &&
    (p.name + " " + p.sector).toLocaleLowerCase("es").includes(query)
  );
  $("#count").textContent = filtered.length + " / " + state.rows.length + " · MEDIDA_ESTACION_PUBLICA";
  $("#pistes").innerHTML = filtered.length ? filtered.map(p =>
    '<button type="button" class="piste ' + (state.selected === p.id ? "active" : "") +
    '" data-id="' + escapeHTML(p.id) + '" aria-pressed="' + (state.selected === p.id) + '">' +
    '<strong>' + escapeHTML(p.name) + '</strong><small>' + escapeHTML(p.sector) + " · " +
    escapeHTML(p.difficulty || "Dificultad no indicada") + '</small></button>'
  ).join("") : '<p class="muted">No hay pistas para estos filtros.</p>';
  document.querySelectorAll(".piste[data-id]").forEach(button => {
    button.addEventListener("click", () => selectPiste(button.dataset.id));
  });
}
function renderAlertRows() {
  const filtered = state.alerts.filter(item => state.alertFilter === "all" || item.type === state.alertFilter);
  const groups = new Map();
  for (const item of filtered) {
    const sector = item.sector || "Sector no identificado";
    const key = sector + "|" + item.type;
    if (!groups.has(key)) groups.set(key, { ...item, sector, horizons: [], highCount: 0 });
    const group = groups.get(key);
    group.horizons.push(item.horizon);
    group.value = Math.max(Number(group.value) || 0, Number(item.value) || 0);
    if (item.severity === "high") group.highCount += 1;
  }
  const grouped = [...groups.values()].map(group => ({ ...group, horizons: [...new Set(group.horizons)] }));
  grouped.sort((a,b) => Number(b.highCount > 0) - Number(a.highCount > 0) ||
    Number(b.value) - Number(a.value) || a.sector.localeCompare(b.sector,"es"));
  const totalRecords = state.alertSummary?.total_alert_records ?? state.alerts.length;
  const affected = new Set(filtered.map(item => item.sector || "Sector no identificado")).size;
  const highRecords = filtered.filter(item => item.severity === "high").length;
  const recordLabel = state.alertFilter === "all" ? totalRecords + " registros" : filtered.length + "/" + totalRecords + " registros";
  $("#alert-count").textContent = recordLabel + " · " + affected + " sectores · " + highRecords + " señales altas · MODELADO";
  $("#alerts").innerHTML = grouped.length ? grouped.slice(0,24).map(group => {
    const title = group.type === "ROS_RISK" ? "Riesgo ROS" : "Continuidad física baja";
    const horizons = group.horizons.map(key => horizonLabels[key] || key).join(", ");
    const percent = Math.round(Number(group.value) * 100);
    return '<article class="alert-row"><div><strong>Sector que podría requerir revisión: ' + escapeHTML(group.sector) +
      '</strong><small>' + title + " · " + escapeHTML(horizons) +
      '</small></div><span class="alert-tag ' + (group.highCount ? "high" : "") + '">' +
      (group.highCount ? group.highCount + " señales altas" : "SEÑAL MODERADA") + " · " + percent + '% · MODELADO</span></article>';
  }).join("") : '<p class="muted">No hay sectores que requieran revisión para este filtro y estación.</p>';
}
async function loadAlerts(resort, mode, cycleId = newCycleId()) {
  $("#alerts").textContent = "Consultando sectores…";
  try {
    const response = await fetch("/api/alerts?resort=" + encodeURIComponent(resort) + "&mode=" + encodeURIComponent(mode) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    state.alerts = Array.isArray(payload.items) ? payload.items : [];
    state.alertSummary = { total_alert_records: payload.total_alert_records ?? payload.count ?? state.alerts.length };
    renderAlertRows();
    return true;
  } catch (error) {
    state.alertError = error.message;
    state.alerts = [];
    state.alertSummary = null;
    $("#alert-count").textContent = "—";
    $("#alerts").textContent = error.message === "HTTP 503"
      ? persistenceFailureText() + " Los sectores no se han actualizado."
      : "No se pudieron consultar los sectores.";
    return false;
  }
}
function renderGeospatial(meta) {
  if (!meta) return '<div class="geo-meta">AUSENTE / NO VERIFICADO · cartografía y cotas individuales no disponibles.</div>';
  const rawSource = String(meta.provenance || meta.geometry_source || meta.source || "").toUpperCase();
  const geometryStatus = String(meta.geometry_status || "").toUpperCase();
  const evidence = rawSource.includes("OSM") || geometryStatus === "OSM_COMMUNITY" ? "OSM"
    : rawSource.includes("SATELITE") || rawSource.includes("SATELLITE") ? "SATELITE"
    : rawSource.includes("STATION_OFFICIAL") || geometryStatus === "STATION_OFFICIAL" ? "MEDIDA_ESTACION_PUBLICA"
    : "AUSENTE / NO VERIFICADO";
  const bits = [evidence];
  if (meta.cota_max_m != null && meta.cota_min_m != null) bits.push("Cotas " + meta.cota_min_m + "–" + meta.cota_max_m + " m");
  if (meta.length_m != null) bits.push("Longitud " + Number(meta.length_m).toLocaleString("es-ES",{maximumFractionDigits:0}) + " m");
  if (meta.geometry_geojson && meta.geometry_is_valid) bits.push("Geometría con metadatos declarados");
  else bits.push("Geometría no disponible");
  if (meta.license) bits.push("Licencia " + meta.license);
  if (meta.positional_accuracy_m != null) bits.push("Incertidumbre posicional " + meta.positional_accuracy_m + " m");
  if (meta.fetched_at) bits.push("Captura " + meta.fetched_at);
  if (meta.sha256) bits.push("SHA-256 " + meta.sha256);
  return '<div class="geo-meta">' + bits.map(escapeHTML).join(" · ") + '</div>';
}
function horizonKeys() { return ["24h", "48h", "72h", "7d", "14d"]; }
function selectedHorizonValue(payload = state.currentPayload) {
  return payload?.result?.horizons?.[state.selectedHorizon] || null;
}
function renderSnapshotMeta(payload) {
  const meta = payload.weather_provenance || {};
  const observed = payload.snow_observation ? "MEDIDA_ESTACION_PUBLICA · observación sectorial disponible; no individual" : "AUSENTE / NO VERIFICADO · sin observación sectorial utilizable";
  const provenanceStatus = meta.provenance_status || "desconocida";
  const weatherEvidence = meta.synthetic || meta.source === "synthetic_demo" ? "FIXTURE" : "MODELADO";
  const updated = meta.ingested_at || meta.fetched_at || "no disponible";
  const snapshotAt = meta.snapshot_at || "no disponible";
  $("#snapshot-meta").innerHTML =
    '<div><strong>Última captura registrada:</strong> ' + escapeHTML(updated) + '</div>' +
    '<div><strong>Hora de referencia del pronóstico:</strong> ' + escapeHTML(snapshotAt) + '</div>' +
    '<div><strong>snapshot_id:</strong> ' + escapeHTML(meta.snapshot_id || "no disponible") + '</div>' +
    '<div><strong>capture_id:</strong> ' + escapeHTML(meta.capture_id || "no disponible") + '</div>' +
    '<div><strong>Procedencia:</strong> <span class="provenance-pill provenance-' + escapeHTML(provenanceStatus) + '">' + escapeHTML(provenanceStatus) + '</span></div>' +
    '<div><strong>Evidencia de nieve:</strong> ' + escapeHTML(observed) + '</div>';
}
function flattenCoordinates(value, out = []) {
  if (!Array.isArray(value)) return out;
  if (value.length >= 2 && Number.isFinite(Number(value[0])) && Number.isFinite(Number(value[1]))) out.push([Number(value[0]), Number(value[1])]);
  else value.forEach(child => flattenCoordinates(child, out));
  return out;
}


function initializeMap() {
  if (state.mapInstance || !window.maplibregl) return;
  try {
    const resort = $("#resort").value;
    const center = resort === "panticosa" ? [-0.28, 42.70] : [-0.36, 42.77];
    state.mapInstance = new maplibregl.Map({
      container: "maplibre-map",
      style: {
        version: 8,
        sources: {},
        layers: [{ id: "nieve-background", type: "background", paint: { "background-color": "#0b1c28" } }]
      },
      center,
      zoom: 11,
      attributionControl: false,
      cooperativeGestures: true
    });
    state.mapInstance.addControl(new maplibregl.NavigationControl({ showCompass: true }), "top-right");
    state.mapInstance.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");
    state.mapPopupBound = false;
  } catch {
    state.mapInstance = null;
    $("#map-empty").hidden = false;
    $("#map-empty").textContent = "Motor cartográfico no disponible en este navegador. La API y sus estados siguen consultables.";
  }
}
function applyMapFilters() {
  const map = state.mapInstance;
  if (!map || !map.getLayer("nieve-pistes")) return;
  const filters = ["all"];
  const provenanceFilter = $("#map-provenance-filter")?.value || "all";
  if (provenanceFilter !== "all") filters.push(["==", ["get", "provenance"], provenanceFilter]);
  const query = ($("#filter")?.value || "").trim().toLocaleLowerCase("es");
  if (query) filters.push([">=", ["index-of", query, ["downcase", ["to-string", ["get", "name"]]]], 0]);
  map.setFilter("nieve-pistes", filters);
  map.setLayoutProperty("nieve-pistes", "visibility", $("#map-layer-pistes")?.checked ? "visible" : "none");
  if (map.getLayer("nieve-sectors-fill")) {
    map.setLayoutProperty("nieve-sectors-fill", "visibility", $("#map-layer-sectors")?.checked ? "visible" : "none");
    map.setLayoutProperty("nieve-sectors-line", "visibility", $("#map-layer-sectors")?.checked ? "visible" : "none");
  }
}

function renderMapLayers(map) {
  if (!map || !map.isStyleLoaded()) return;
  const pisteData = state.mapPistes || { type: "FeatureCollection", features: [] };
  const sectorData = state.mapSectors || { type: "FeatureCollection", features: [] };
  if (!map.getSource("nieve-pistes")) {
    map.addSource("nieve-pistes", { type: "geojson", data: pisteData });
    map.addLayer({
      id: "nieve-pistes", type: "line", source: "nieve-pistes",
      paint: { "line-color": "#d9efff", "line-width": 4, "line-opacity": 0.9 },
      layout: { "line-cap": "round", "line-join": "round" }
    });
  } else {
    map.getSource("nieve-pistes").setData(pisteData);
  }
  if (!map.getSource("nieve-sectors")) {
    map.addSource("nieve-sectors", { type: "geojson", data: sectorData });
    map.addLayer({
      id: "nieve-sectors-fill", type: "fill", source: "nieve-sectors",
      paint: { "fill-color": "#e4bd67", "fill-opacity": 0.18 }
    });
    map.addLayer({
      id: "nieve-sectors-line", type: "line", source: "nieve-sectors",
      paint: { "line-color": "#e4bd67", "line-width": 2 }
    });
  } else {
    map.getSource("nieve-sectors").setData(sectorData);
  }
  if (!state.mapPopupBound) {
    map.on("click", "nieve-pistes", event => {
      const feature = event.features?.[0];
      if (!feature) return;
      const properties = feature.properties || {};
      const popup = document.createElement("div");
      popup.innerHTML = [
        "<strong>" + escapeHTML(properties.name || "Pista sin nombre") + "</strong>",
        "<div>Procedencia: " + escapeHTML(properties.provenance || "AUSENTE / NO VERIFICADO") + "</div>",
        "<div>Licencia: " + escapeHTML(properties.license || "no informada") + "</div>",
        "<div>Captura: " + escapeHTML(properties.fetched_at || "no informada") + "</div>",
        "<div>SHA-256: " + escapeHTML(properties.sha256 || "no informado") + "</div>",
        "<div>Estado geométrico: " + escapeHTML(properties.geometry_status || "no informado") + "</div>",
        "<div>Incertidumbre posicional (m): " + escapeHTML(properties.positional_accuracy_m ?? "no informada") + "</div>"
      ].join("");
      new maplibregl.Popup({ maxWidth: "320px" }).setLngLat(event.lngLat).setDOMContent(popup).addTo(map);
    });
    map.on("mouseenter", "nieve-pistes", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "nieve-pistes", () => { map.getCanvas().style.cursor = ""; });
    state.mapPopupBound = true;
  }
  applyMapFilters();
  const geometryCount = Array.isArray(pisteData.features) ? pisteData.features.length : 0;
  if (geometryCount) {
    const points = flattenCoordinates(pisteData.features.map(feature => feature.geometry?.coordinates));
    if (points.length) {
      const xs = points.map(point => point[0]), ys = points.map(point => point[1]);
      map.fitBounds([[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]], { padding: 45, maxZoom: 14 });
    }
    $("#map-empty").hidden = true;
  } else {
    $("#map-empty").hidden = false;
    $("#map-empty").textContent = "No hay geometría aceptada para esta estación. No se representa cartografía sintética.";
  }
}
async function refreshMap() {
  const resort = $("#resort").value;
  const horizon = state.selectedHorizon;
  try {
    const [configResponse, pisteResponse, sectorResponse] = await Promise.all([
      fetch("/api/v1/map/config", { cache: "no-store" }),
      fetch("/api/v1/map/pistes?resort=" + encodeURIComponent(resort), { cache: "no-store" }),
      fetch("/api/v1/map/sectors?horizon=" + encodeURIComponent(horizon), { cache: "no-store" })
    ]);
    if (!configResponse.ok || !pisteResponse.ok || !sectorResponse.ok) throw new Error("map_api_error");
    state.mapConfig = await configResponse.json();
    if (state.mapConfig.demo_mode && $("#source").value !== "demo") {
      $("#source").value = "demo";
      $("#source").dispatchEvent(new Event("change"));
    }
    state.mapPistes = await pisteResponse.json();
    state.mapSectors = await sectorResponse.json();
    initializeMap();
    const geometryCount = Array.isArray(state.mapPistes.features) ? state.mapPistes.features.length : 0;
    const sectorCount = Array.isArray(state.mapSectors.features) ? state.mapSectors.features.length : 0;
    if (state.mapInstance) {
      const map = state.mapInstance;
      map.setCenter(resort === "panticosa" ? [-0.28, 42.70] : [-0.36, 42.77]);
      const base = state.mapConfig.base_map || {};
      const render = () => {
        if (state.mapInstance !== map) return;
        try {
          if (base.url && base.style && window.pmtiles?.Protocol && !state.pmtilesProtocol) {
            state.pmtilesProtocol = new pmtiles.Protocol();
            maplibregl.addProtocol("pmtiles", state.pmtilesProtocol.tile);
          }
          if (base.url && base.style && !state.pmtilesStyleApplied) {
            state.pmtilesStyleApplied = true;
            map.once("style.load", () => renderMapLayers(map));
            map.setStyle(base.style);
          } else {
            renderMapLayers(map);
          }
        } catch {
          $("#map-empty").hidden = false;
          $("#map-empty").textContent = "Motor cartográfico no disponible. La API conserva el estado y la procedencia.";
        }
      };
      if (map.isStyleLoaded()) render();
      else map.once("load", render);
      if (geometryCount && !map.isStyleLoaded()) {
        $("#map-empty").hidden = false;
        $("#map-empty").textContent = "Geometría con procedencia recibida; motor cartográfico cargando.";
      }
    } else {
      $("#map-empty").hidden = false;
      $("#map-empty").textContent = geometryCount
        ? "Geometría con procedencia disponible; motor cartográfico no disponible en este navegador."
        : "No hay geometría aceptada para esta estación. No se representa cartografía sintética.";
    }
    $("#map-evidence").textContent = geometryCount ? "OSM · GEOMETRÍA CON PROCEDENCIA" : "OSM · SIN GEOMETRÍA";
    const attribution = state.mapConfig.base_map?.attribution || "Atribución no disponible";
    const disclaimer = state.mapConfig.disclaimer || "Información experimental de cribado.";
    $("#map-status").textContent = "Base PMTiles: " + (state.mapConfig.base_map?.status || "no informada") +
      " · Geometrías OSM: " + geometryCount + " · Sectores MODELADO: " + sectorCount +
      " · Geometría: " + (state.mapPistes.meta?.status || "no informada") +
      " · Sectores: " + (state.mapSectors.meta?.status || "no informados") +
      " · " + (state.mapPistes.meta?.reason || "sin metadatos") +
      " · " + attribution + " · " + disclaimer;
    $("#export-png").disabled = false;
    $("#export-geojson").disabled = false;
  } catch {
    $("#map-evidence").textContent = "ERROR";
    if ($("#map-empty")) { $("#map-empty").hidden = false; $("#map-empty").textContent = "No se pudo consultar la API cartográfica."; }
    $("#map-status").textContent = "Error al consultar procedencia y estado del mapa.";
    $("#export-geojson").disabled = true;
    $("#export-png").disabled = true;
  }
}
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url; link.download = filename; link.click();
  URL.revokeObjectURL(url);
}
function exportMapGeoJSON() {
  const collection = state.mapPistes || { type: "FeatureCollection", features: [], meta: { reason: "map_not_loaded" } };
  const payload = {
    ...collection,
    attribution: state.mapConfig?.base_map?.attribution || "Attribution unavailable",
    license: state.mapConfig?.base_map?.license || "not_available",
    disclaimer: state.mapConfig?.disclaimer || "Experimental screening information.",
    exported_at: new Date().toISOString()
  };
  downloadBlob(new Blob([JSON.stringify(payload, null, 2)], { type: "application/geo+json" }),
    "nieve-" + $("#resort").value + "-map-" + state.selectedHorizon + ".geojson");
}
async function exportMapPNG() {
  if (!state.mapPistes) return;
  const canvas = document.createElement("canvas");
  canvas.width = 1600; canvas.height = 900;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#091722"; ctx.fillRect(0, 0, canvas.width, canvas.height);
  if (state.mapInstance?.getCanvas()) ctx.drawImage(state.mapInstance.getCanvas(), 0, 0, canvas.width, 760);
  ctx.fillStyle = "#e8f4fb"; ctx.font = "bold 46px sans-serif";
  ctx.fillText("NivoFusion-Pyrenees", 80, 120);
  ctx.font = "34px sans-serif"; ctx.fillText($("#resort").value.toUpperCase() + " · " + state.selectedHorizon, 80, 205);
  ctx.font = "28px sans-serif"; ctx.fillText("SIN GEOMETRÍA · no hay datos cartográficos publicables", 80, 330);
  ctx.font = "22px sans-serif"; ctx.fillText("No se ha añadido geometría sintética.", 80, 390);
  ctx.font = "18px sans-serif";
  ctx.fillText(state.mapConfig?.base_map?.attribution || "Atribución no disponible", 80, 760);
  ctx.fillText(state.mapConfig?.disclaimer || "Información experimental de cribado.", 80, 815, 1440);
  if ($("#source").value === "demo") { ctx.save(); ctx.globalAlpha = 0.28; ctx.font = "bold 54px sans-serif"; ctx.fillText("EJEMPLO – NO REAL", 80, 650); ctx.restore(); }
  canvas.toBlob(blob => { if (blob) downloadBlob(blob, "nieve-" + $("#resort").value + "-map-empty.png"); }, "image/png");
}

function renderMap(payload) {
  const geo = payload.piste_geospatial || {};
  if (!geo.geometry_geojson || geo.geometry_is_valid !== true) {
    if ($("#map-empty") && (!state.mapPistes || !state.mapPistes.features?.length)) {
      $("#map-empty").hidden = false;
      $("#map-empty").textContent = "Geometría GPS individual AUSENTE / NO VERIFICADA. No se dibujan trazados sintéticos.";
    }
  }
}
function renderPrediction(payload) {
  state.currentPayload = payload;
  const data = payload.result || {};
  const horizons = data.horizons || {};
  if (!horizons[state.selectedHorizon]) state.selectedHorizon = horizonKeys().find(key => horizons[key]) || "24h";
  const entries = Object.entries(horizons);
  const cards = entries.map(([key, value]) => {
    const continuityValue = Number(value.physical_continuity_probability);
    const continuity = Number.isFinite(continuityValue) ? Math.round(continuityValue * 100) : null;
    const ros = Number(value.ros_risk_probability);
    const swe = value.swe_mm || {}, depth = value.snow_depth_cm || {}, drain = value.liquid_water_drainage_mm || {};
    const range = (metric, digits, unit) => metric && Number.isFinite(Number(metric.p10)) && Number.isFinite(Number(metric.p90))
      ? Number(metric.p10).toFixed(digits) + "–" + Number(metric.p90).toFixed(digits) + " " + unit : "No disponible";
    const drainage = drain.p50 != null ? Number(drain.p50).toFixed(1) + " mm" : "No disponible";
    const tone = continuity == null ? "unknown" : continuity <= 35 ? "low" : continuity < 65 ? "mid" : "good";
    return '<article class="horizon ' + (key === state.selectedHorizon ? "selected" : "") + '"><small>' + escapeHTML(horizonLabels[key] || key) + '</small>' +
      '<div class="continuity"><b>' + (continuity == null ? "—" : continuity + "%") + '</b><span>Continuidad física<br>estimada · MODELADO</span></div>' +
      '<div class="bar probability-' + tone + '" role="meter" aria-label="Continuidad física modelada" aria-valuemin="0" aria-valuemax="100" ' + (continuity == null ? "" : 'aria-valuenow="' + continuity + '"') + '><i style="width:' + (continuity == null ? 0 : Math.max(0,Math.min(100,continuity))) + '%"></i></div>' +
      '<div class="metric-line"><span>SWE P10–P90 · MODELADO</span><b>' + range(swe,0,"mm") + '</b></div>' +
      '<div class="metric-line"><span>Espesor P10–P90 · MODELADO</span><b>' + range(depth,1,"cm") + '</b></div>' +
      '<div class="metric-line"><span>Agua drenada P50 · MODELADO</span><b>' + drainage + '</b></div>' +
      '<div class="metric-line"><span>Riesgo ROS · MODELADO</span><b>' + (Number.isFinite(ros) ? Math.round(ros * 100) + "%" : "No disponible") + '</b></div>' +
      '<p class="uncertainty">MODELADO · Incertidumbre: ' + escapeHTML(value.uncertainty || "no informada") + ' · ' + escapeHTML(value.ensemble_members ?? "—") + ' miembros</p></article>';
  }).join("");
  const modeText = payload.mode === "demo" ? "Modo demo · FIXTURE" : "Modo meteorológico · MODELADO";
  const meta = payload.weather_provenance || {};
  $("#source-label").textContent = meta.synthetic ? "Fuente sintética" : (meta.source === "open_meteo" ? "Open-Meteo" : "Fuente no identificada");
  $("#horizon").value = state.selectedHorizon;
  $("#horizon-scrubber").value = String(horizonKeys().indexOf(state.selectedHorizon));
  $("#horizon-label").textContent = horizonLabels[state.selectedHorizon] || state.selectedHorizon;
  $("#prediction").innerHTML =
    '<p class="model-meta">' + escapeHTML(data.model_version || payload.model_version || "Modelo") + " · " + modeText + ' · modelo experimental / evidencia limitada</p>' +
    '<div class="data-status"><p><strong>Meteorología:</strong> ' + escapeHTML(provenance(meta)) + '</p><p><strong>Manto:</strong> ' + escapeHTML(snowProvenance(payload)) + '</p></div>' +
    renderGeospatial(payload.piste_geospatial) +
    '<div class="horizons">' + (cards || '<p class="muted">Horizontes no disponibles.</p>') + '</div>' +
    '<p class="model-warning">Los cuantiles P10–P90 son dispersión del ensemble, no intervalos calibrados. La continuidad y el riesgo ROS son probabilidades modeladas experimentales; la apertura operativa es desconocida.</p>';
  renderSnapshotMeta(payload);
  renderMap(payload);
}
function setHorizon(key) {
  if (!horizonKeys().includes(key)) return;
  state.selectedHorizon = key;
  $("#horizon").value = key;
  $("#horizon-scrubber").value = String(horizonKeys().indexOf(key));
  $("#horizon-label").textContent = horizonLabels[key];
  if (state.currentPayload) {
    document.querySelectorAll(".horizon").forEach((card, index) => card.classList.toggle("selected", horizonKeys()[index] === key));
    renderMap(state.currentPayload);
  }
  refreshMap();
}
async function refreshCurrent() {
  if (!state.selected || state.busy) return;
  await refreshPersistenceStatus();
  const id = state.selected, resort = $("#resort").value, mode = $("#source").value;
  const cycleId = newCycleId();
  try {
    const response = await fetch("/api/predictions/" + encodeURIComponent(id) + "?mode=" + encodeURIComponent(mode) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (state.selected !== id) return;
    renderPrediction(payload);
    const alertsUpdated = await loadAlerts(resort, mode, cycleId);
    if (!alertsUpdated) throw new Error(state.alertError || "HTTP 503");
    setConnection(true, "Actualizado", $("#source-label").textContent);
  } catch (error) {
    if (error.message === "HTTP 503") $("#prediction").textContent = persistenceFailureText();
    setConnection(false, error.message === "HTTP 503" ? "Persistencia no disponible (503)" : "Sin conexión API");
  }
}
function configurePolling() {
  if (state.pollTimer) window.clearInterval(state.pollTimer);
  state.pollTimer = null;
  const seconds = Number($("#poll-interval").value);
  if (seconds > 0) state.pollTimer = window.setInterval(refreshCurrent, seconds * 1000);
}
function toggleTimeline() {
  const button = $("#play-timeline");
  if (state.playTimer) {
    window.clearInterval(state.playTimer); state.playTimer = null;
    button.textContent = "Reproducir"; button.setAttribute("aria-pressed", "false"); return;
  }
  button.textContent = "Pausar"; button.setAttribute("aria-pressed", "true");
  state.playTimer = window.setInterval(() => {
    const keys = horizonKeys();
    const next = (keys.indexOf(state.selectedHorizon) + 1) % keys.length;
    setHorizon(keys[next]);
  }, 1400);
}
async function selectPiste(id, cycleId = newCycleId()) {
  await refreshPersistenceStatus();
  state.selected = id;
  renderList();
  const piste = state.rows.find(row => row.id === id);
  if (!piste) return;
  $("#name").textContent = piste.name;
  $("#sector-label").textContent = piste.resort.toUpperCase() + " · " + piste.sector;
  $("#difficulty").textContent = piste.difficulty || "—";
  $("#prediction").textContent = "Calculando horizontes…";
  try {
    const response = await fetch("/api/predictions/" + encodeURIComponent(id) + "?mode=" + encodeURIComponent($("#source").value) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (state.selected !== id) return;
    renderPrediction(payload);
    setConnection(true, "Conectado", $("#source-label").textContent);
  } catch (error) {
    const unavailable = error.message === "HTTP 503";
    $("#prediction").textContent = unavailable
      ? persistenceFailureText()
      : "No se pudo obtener la predicción. Comprueba la conexión e inténtalo de nuevo.";
    setConnection(false, unavailable ? "Persistencia no disponible (503)" : "Sin respuesta API");
  }
}
async function load() {
  if (state.busy) return;
  await refreshPersistenceStatus();
  state.busy = true;
  $("#refresh").disabled = true;
  const resort = $("#resort").value;
  await refreshMap();
  const mode = $("#source").value;
  const cycleId = newCycleId();
  setConnection(false, "Conectando…", mode === "demo" ? "Modo sintético" : "Open-Meteo");

  try {
    let catalog;
    try {
      const response = await fetch("/api/pistes?resort=" + encodeURIComponent(resort), { cache: "no-store" });
      if (!response.ok) throw new Error("HTTP " + response.status);
      catalog = await response.json();
      if (!Array.isArray(catalog)) throw new Error("Respuesta de catálogo no válida");
    } catch (error) {
      state.rows = [];
      state.selected = null;
      state.currentPayload = null;
      state.alerts = [];
      state.alertSummary = null;
      renderSectors();
      renderList();
      $("#count").textContent = "—";
      $("#pistes").textContent = "No se pudo cargar el catálogo (" + error.message + "). Reintenta la carga.";
      $("#name").textContent = "—";
      $("#sector-label").textContent = "—";
      $("#difficulty").textContent = "—";
      $("#prediction").textContent = "No se ha solicitado ninguna predicción porque el catálogo no está disponible.";
      $("#alert-count").textContent = "—";
      $("#alerts").textContent = "Alertas no disponibles: no se pudo cargar el catálogo.";
      setConnection(false, "Catálogo no disponible");
      return;
    }

    state.rows = catalog;
    renderSectors();
    renderList();
    const selected = state.rows.some(p => p.id === state.selected) ? state.selected :
      (state.rows[0] && state.rows[0].id);
    if (selected) {
      await selectPiste(selected, cycleId);
    } else {
      state.selected = null;
      state.currentPayload = null;
      $("#name").textContent = "—";
      $("#sector-label").textContent = "—";
      $("#difficulty").textContent = "—";
      $("#prediction").textContent = "No hay pistas para esta estación.";
    }

    state.alertError = null;
    const alertsUpdated = await loadAlerts(resort, mode, cycleId);
    if (!alertsUpdated) {
      setConnection(false, state.alertError === "HTTP 503"
        ? "Persistencia no disponible (503)"
        : "Alertas no disponibles");
    }
  } finally {
    state.busy = false;
    $("#refresh").disabled = false;
  }
}
$("#refresh").addEventListener("click", load);
$("#resort").addEventListener("change", () => { state.selected = null; load(); });
$("#source").addEventListener("change", load);
$("#sector").addEventListener("change", renderList);
$("#filter").addEventListener("input", () => { renderList(); applyMapFilters(); });
$("#horizon").addEventListener("change", event => setHorizon(event.target.value));
$("#horizon-scrubber").addEventListener("input", event => setHorizon(horizonKeys()[Number(event.target.value)]));
$("#play-timeline").addEventListener("click", toggleTimeline);
$("#export-geojson").addEventListener("click", exportMapGeoJSON);
$("#export-png").addEventListener("click", exportMapPNG);
$("#map-layer-pistes").addEventListener("change", applyMapFilters);
$("#map-layer-sectors").addEventListener("change", applyMapFilters);
$("#map-provenance-filter").addEventListener("change", applyMapFilters);
$("#poll-interval").addEventListener("change", configurePolling);
window.addEventListener("beforeunload", () => { if (state.pollTimer) window.clearInterval(state.pollTimer); if (state.playTimer) window.clearInterval(state.playTimer); });
configurePolling();
document.querySelectorAll("[data-alert-filter]").forEach(button => {
  button.addEventListener("click", () => {
    state.alertFilter = button.dataset.alertFilter;
    document.querySelectorAll("[data-alert-filter]").forEach(chip => {
      const active = chip === button;
      chip.classList.toggle("active", active);
      chip.setAttribute("aria-pressed", String(active));
    });
    renderAlertRows();
  });
});
load();
