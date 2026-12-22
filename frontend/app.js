const $ = (selector) => document.querySelector(selector);
const API_TIMEOUT_MS = 10000;
async function fetchWithTimeout(input, options = {}) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  const clearTimer = () => window.clearTimeout(timer);
  try {
    const response = await fetch(input, { ...options, signal: controller.signal });
    // Keep the timeout active after headers arrive, until the caller consumes the body.
    // This covers response.json()/text() stalls in every API-backed widget.
    for (const method of ["json", "text", "arrayBuffer", "blob", "formData"]) {
      const original = response[method]?.bind(response);
      if (!original) continue;
      response[method] = (...args) => original(...args).finally(clearTimer);
    }
    return response;
  } catch (error) {
    clearTimer();
    if (error && error.name === "AbortError") {
      throw new Error("Timeout tras " + (API_TIMEOUT_MS / 1000) + " s");
    }
    throw error;
  }
}
const state = { pilotCommercialMode: false, rows: [], filteredRows: [], savedSector: null, selected: null, alerts: [], alertFilter: "all", alertSummary: null, officialAlertsPayload: null, officialAlertsBusy: false, officialAlertTimer: null, avalanchePayload: null, avalancheBusy: false, avalancheTimer: null, metNorwayPayload: null, metNorwayBusy: false, metNorwayPendingResort: null, metNorwayTimer: null, busy: false, currentPayload: null, selectedHorizon: "24h", pollTimer: null, playTimer: null, persistenceReady: null, persistenceState: "checking", persistenceDetail: null, schematicPredictions: {}, geoMap: null, geoLayer: null, geoFeatures: null, geoSourceError: null, trackLayer: null, sentinelFootprintLayer: null, satelliteCatalogueLayer: null, satelliteCataloguePayload: null, erhinWmsLayers: [], erhinWmsStatus: null, icearagonCurrentWmsLayer: null, icearagonHistoricalWmsLayers: [], icearagonWmsStatus: null, leafletLoading: false };
const horizonLabels = { "24h":"24 horas", "48h":"48 horas", "72h":"72 horas", "7d":"7 días", "14d":"14 días" };

function difficultyPresentation(value) {
  const labels = {
    green: ["Verde", "círculo"], blue: ["Azul", "rombo"],
    red: ["Roja", "triángulo"], black: ["Negra", "cuadrado"],
    itinerary: ["Itinerario", "línea"]
  };
  const symbols = { green: "●", blue: "◆", red: "▲", black: "■", itinerary: "➝" };
  const item = labels[value];
  if (!item) return "Dificultad no indicada";
  return symbols[value] + " " + item[0] + " · " + item[1];
}
async function loadBuildInfo() {
  const node = document.querySelector("#build-sha");
  if (!node) return;
  try {
    const response = await fetchWithTimeout("/api/health", { cache: "no-store" });
    if (!response.ok) throw new Error("health unavailable");
    const payload = await response.json();
    const sha = String(payload.build_sha || "");
    node.textContent = /^[0-9a-f]{40}$/i.test(sha)
      ? "Build SHA: " + sha.slice(0, 12)
      : "Build SHA: no verificado";
  } catch {
    node.textContent = "Build SHA: no verificado";
  }
}
async function loadBrand() {
  try {
    const response = await fetchWithTimeout("/api/brand", { cache: "no-store" });
    if (!response.ok) throw new Error("brand unavailable");
    const payload = await response.json();
    const name = String(payload.name || "").trim();
    if (!name) throw new Error("brand missing");
    const heading = document.querySelector("#brand-name");
    if (heading) heading.textContent = name;
    document.title = name;
    const appleTitle = document.querySelector('meta[name="apple-mobile-web-app-title"]');
    if (appleTitle) appleTitle.content = name;
  } catch {
    const heading = document.querySelector("#brand-name");
    if (heading) heading.textContent = "Marca no disponible";
  }
}
async function configureRuntimeMode() {
  const requestedMode = new URLSearchParams(window.location.search).get("mode");
  let health = {};
  try {
    const response = await fetchWithTimeout("/api/health", { cache: "no-store" });
    if (response.ok) health = await response.json();
  } catch {}
  // Fail closed: only an explicit false from the health endpoint enables public mode.
  state.pilotCommercialMode = health.pilot_commercial_mode !== false;
  const validModes = new Set(["demo", "open_meteo", "public"]);
  let runtimeMode = state.pilotCommercialMode
    ? "demo"
    : (validModes.has(requestedMode) ? requestedMode : (validModes.has(health.mode) ? health.mode : "demo"));
  const demoControls = document.querySelector("#geo-demo-controls");
  if (demoControls) demoControls.hidden = true;
  const demoStatus = document.querySelector("#geospatial-demo-status");
  if (demoStatus) demoStatus.hidden = true;
  for (const id of ["pilot-drawer","geospatial-processing","sentinel2-processing","sentinel1-processing"]) {
    const element = document.getElementById(id);
    if (element) element.hidden = true;
  }
  const demoOption = document.querySelector('#source option[value="demo"]');
  if (demoOption) { demoOption.hidden = false; demoOption.disabled = false; }
  const publicOption = document.querySelector('#source option[value="public"]');
  if (publicOption) {
    publicOption.hidden = state.pilotCommercialMode;
    publicOption.disabled = state.pilotCommercialMode;
  }
  const commercialOption = document.querySelector('#source option[value="open_meteo"]');
  if (commercialOption) commercialOption.disabled = true;
  $("#source").value = runtimeMode;
  $("#source").disabled = state.pilotCommercialMode;
  const refresh = document.querySelector("#refresh");
  if (refresh) refresh.disabled = state.pilotCommercialMode;
  const notice = document.querySelector("#commercial-mode-notice");
  if (notice) notice.hidden = !state.pilotCommercialMode;
  if (state.pilotCommercialMode) {
    $("#source-label").textContent = "Modo comercial · Open-Meteo excluido";
    $("#prediction").innerHTML = '<p class="model-warning">Motor horario heredado deshabilitado en el piloto comercial. Consulta la pestaña Fuentes públicas para observaciones AEMET, boletín diario regional y su procedencia. No se muestran predicciones sintéticas ni Open-Meteo.</p>';
  }
}
async function loadCommercialSourceStatus() {
  const option = document.querySelector('#source option[value="open_meteo"]');
  if (!option) return;
  if (state.pilotCommercialMode) {
    option.disabled = true;
    option.textContent = "Open-Meteo excluido del piloto comercial";
    return;
  }
  try {
    const response = await fetchWithTimeout("/api/metadata", { cache: "no-store" });
    if (!response.ok) throw new Error("metadata unavailable");
    const payload = await response.json();
    const enabled = payload.commercial_forecast_configured === true;
    option.disabled = !enabled;
    option.textContent = enabled
      ? "Open-Meteo comercial · plan configurado"
      : "Open-Meteo comercial · requiere plan y clave";
    if (!enabled && $("#source").value === "open_meteo") $("#source").value = "public";
  } catch {
    option.disabled = true;
    option.textContent = "Open-Meteo comercial · estado no verificado";
    if ($("#source").value === "open_meteo") $("#source").value = "public";
  }
}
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
    const response = await fetchWithTimeout("/ready", { cache: "no-store" });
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
  renderExecutiveSummary();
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
  if (meta.synthetic || meta.source === "synthetic_demo") return "Datos sintéticos de demostración; no son observaciones reales.";
  const source = meta.source === "open_meteo_public" ? "Open-Meteo público · previsión horaria" : (meta.source === "open_meteo" ? "Open-Meteo comercial · previsión horaria" : "Proveedor meteorológico no identificado");
  const freshness = meta.stale ? "caché desactualizada" : meta.served_from_cache ? "caché reciente" : "consulta al proveedor";
  return source + " · " + freshness + (meta.fetched_at ? " · " + formatLocalInstant(meta.fetched_at) : "");
}
function snowProvenance(payload) {
  const obs = payload.snow_observation;
  if (obs) return "Aramón · rango sectorial " + obs.depth_min_cm + "–" + obs.depth_max_cm +
    " cm · " + formatLocalInstant(obs.observed_at) + ". No es una medición individual de esta pista.";
  if (payload.snow_report_provenance?.stale) return "Parte de nieve desactualizado; no se usa en el cálculo. Estado inicial sintético.";
  return "Sin observación sectorial fresca utilizable; SWE inicial estimado, no medido.";
}
function renderSectors() {
  const current = state.savedSector || $("#sector").value;
  const sectors = [...new Set(state.rows.map(row => row.sector).filter(Boolean))].sort((a,b) => a.localeCompare(b,"es"));
  $("#sector").innerHTML = '<option value="">Todos los sectores</option>' +
    sectors.map(s => '<option value="' + escapeHTML(s) + '">' + escapeHTML(s) + '</option>').join("");
  $("#sector").value = sectors.includes(current) ? current : "";
  state.savedSector = null;
}
function renderVirtualPistes(resetScroll = false) {
  const container = $("#pistes");
  const rows = state.filteredRows || [];
  const itemHeight = 58;
  const windowSize = 32;
  const overscan = 6;
  if (resetScroll) container.scrollTop = 0;
  if (!rows.length) {
    container.innerHTML = '<p class="muted">No hay pistas para estos filtros.</p>';
    return;
  }
  const start = Math.max(0, Math.floor(container.scrollTop / itemHeight) - overscan);
  const end = Math.min(rows.length, start + windowSize);
  const top = start * itemHeight;
  const bottom = Math.max(0, (rows.length - end) * itemHeight);
  const cards = rows.slice(start, end).map(p =>
    '<button type="button" class="piste ' + (state.selected === p.id ? "active" : "") +
    '" data-id="' + escapeHTML(p.id) + '" aria-pressed="' + (state.selected === p.id) + '">' +
    '<strong>' + escapeHTML(p.name) + '</strong><small>' + escapeHTML(p.sector) + " · " +
    escapeHTML(difficultyPresentation(p.difficulty)) + '</small></button>'
  ).join("");
  container.innerHTML = '<div class="virtual-spacer" aria-hidden="true" style="height:' + top + 'px"></div>' +
    cards + '<div class="virtual-spacer" aria-hidden="true" style="height:' + bottom + 'px"></div>';
  container.querySelectorAll(".piste[data-id]").forEach(button => {
    button.addEventListener("click", () => selectPiste(button.dataset.id));
  });
}
function persistPreferences() {
  try {
    localStorage.setItem("nieve-ui-preferences", JSON.stringify({
      resort: $("#resort").value, sector: $("#sector").value,
      query: $("#filter").value, difficulty: $("#catalog-difficulty").value,
      alertState: $("#catalog-alert-state").value, horizon: $("#horizon").value
    }));
  } catch { /* Preferences remain usable when storage is unavailable. */ }
}
function restorePreferences() {
  try {
    const saved = JSON.parse(localStorage.getItem("nieve-ui-preferences") || "null");
    if (!saved) return;
    $("#resort").value = ["formigal", "panticosa"].includes(saved.resort) ? saved.resort : "formigal";
    if (typeof saved.query === "string") $("#filter").value = saved.query;
    if (typeof saved.sector === "string") state.savedSector = saved.sector;
    if (["","green","blue","red","black","itinerary"].includes(saved.difficulty)) $("#catalog-difficulty").value = saved.difficulty;
    if (["all","alerted","high"].includes(saved.alertState)) $("#catalog-alert-state").value = saved.alertState;
    if (horizonKeys().includes(saved.horizon)) state.selectedHorizon = saved.horizon;
  } catch { /* Ignore malformed local preferences. */ }
}

function renderList() {
  const query = $("#filter").value.trim().toLocaleLowerCase("es");
  const sector = $("#sector").value;
  const difficulty = $("#catalog-difficulty")?.value || "";
  const alertState = $("#catalog-alert-state")?.value || "all";
  const alertRows = new Map();
  for (const alert of state.alerts) {
    if (!alertRows.has(alert.piste_id)) alertRows.set(alert.piste_id, []);
    alertRows.get(alert.piste_id).push(alert);
  }
  const filtered = state.rows.filter(p => {
    const alerts = alertRows.get(p.id) || [];
    return (!sector || p.sector === sector) &&
      (!difficulty || p.difficulty === difficulty) &&
      (alertState === "all" || (alertState === "alerted" && alerts.length > 0) ||
       (alertState === "high" && alerts.some(item => item.severity === "high"))) &&
      (p.name + " " + p.sector).toLocaleLowerCase("es").includes(query);
  });
  $("#count").textContent = filtered.length + " / " + state.rows.length;
  state.filteredRows = filtered;
  renderVirtualPistes(true);
  renderExecutiveSummary();
}
function formatProbability(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number < 0 || number > 1) return "No disponible";
  return presentationBand(number);
}
function presentationBand(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "Sin categoría";
  if (number >= 0.80) return "Muy alta";
  if (number >= 0.65) return "Alta";
  if (number >= 0.35) return "Media";
  return "Baja";
}
function alertGroups(items) {
  const groups = new Map();
  for (const item of items) {
    const key = [item.sector || "Sector no identificado", item.type, item.horizon].join("|");
    if (!groups.has(key)) groups.set(key, { ...item, pistes: [], highCount: 0, values: [] });
    const group = groups.get(key);
    if (!group.pistes.some(p => p.piste_id === item.piste_id)) {
      group.pistes.push({ piste_id: item.piste_id, piste: item.piste, value: Number(item.value), priority_value: item.type === "LOW_PHYSICAL_CONTINUITY" ? 1 - Number(item.value) : Number(item.value) });
    }
    group.values.push(Number(item.value));
    if (item.severity === "high") group.highCount += 1;
  }
  return [...groups.values()].map(group => {
    group.pistes.sort((a,b) => b.priority_value - a.priority_value || a.piste.localeCompare(b.piste,"es"));
    group.pisteCount = group.pistes.length;
    group.comparable = group.values.length > 1 && Math.max(...group.values) - Math.min(...group.values) < 0.000001;
    const priorityValues = group.pistes.map(p => p.priority_value).filter(Number.isFinite);
    group.priorityValue = priorityValues.length ? Math.max(...priorityValues) : NaN;
    group.displayValue = group.type === "LOW_PHYSICAL_CONTINUITY"
      ? Math.min(...group.pistes.map(p => p.value))
      : Math.max(...group.pistes.map(p => p.value));
    group.priority = group.highCount ? "Alta" : presentationBand(group.priorityValue);
    return group;
  }).sort((a,b) => Number(b.highCount > 0) - Number(a.highCount > 0) ||
    Number(b.priorityValue) - Number(a.priorityValue) || a.sector.localeCompare(b.sector,"es"));
}
function alertGroupMarkup(group) {
  const type = group.type === "ROS_RISK" ? "Lluvia sobre nieve" : "Continuidad física baja";
  const horizon = horizonLabels[group.horizon] || group.horizon;
  const longTerm = group.horizon === "7d" || group.horizon === "14d";
  const title = type + " · " + group.sector + " · " + horizon + ": " + group.pisteCount + " pistas";
  const valueLabel = group.type === "LOW_PHYSICAL_CONTINUITY" ? "continuidad " : "ROS ";
  const names = group.pistes.map(p => '<li>' + escapeHTML(p.piste) +
    (group.comparable ? ' <small>Comparativa interna · mismo valor modelado; sin ordenación secundaria validada</small>' : '') + '</li>').join("");
  return '<details class="alert-row ' + (longTerm ? "long-term" : "short-term") + '">' +
    '<summary><span><strong>' + escapeHTML(title) + '</strong><small>' +
    (longTerm ? 'Tendencia · previsión de largo plazo con poca fiabilidad' : 'Alerta · ' + escapeHTML(group.priority)) +
    '</small></span><span class="alert-tag ' + (group.highCount ? "high" : "") + '">' +
    escapeHTML(group.priority) + ' · ' + valueLabel + formatProbability(group.displayValue) + '</span></summary>' +
    '<div class="alert-detail"><p>' + escapeHTML(type) + ' · ' + escapeHTML(group.pisteCount) + ' pistas del sector.</p><ul>' + names + '</ul></div></details>';
}
function renderAlertRows() {
  const filtered = state.alerts.filter(item => state.alertFilter === "all" || item.type === state.alertFilter);
  const grouped = alertGroups(filtered);
  const totalRecords = state.alertSummary?.total_alert_records ?? state.alerts.length;
  const affected = new Set(filtered.map(item => item.piste_id)).size;
  const highRecords = filtered.filter(item => item.severity === "high").length;
  const highLabel = highRecords === 1 ? "1 prioridad alta" : highRecords + " prioridades altas";
  $("#alert-count").textContent = grouped.length + " eventos · " + affected + " pistas · " + highLabel;
  const markup = grouped.map(alertGroupMarkup).join("");
  $("#alerts").innerHTML = markup || '<p class="muted">No hay alertas para este filtro y estación.</p>';
  const today = grouped.filter(group => !["7d","14d"].includes(group.horizon)).slice(0,5);
  $("#today-events").innerHTML = today.map(alertGroupMarkup).join("") ||
    '<p class="muted">No hay eventos de alerta en los horizontes de 24–72 h.</p>';
  $("#today-summary").textContent = grouped.length
    ? "Hay " + grouped.length + " eventos agrupados que afectan a " + affected + " pistas. " +
      highRecords + " registros tienen prioridad alta. Los horizontes de 7 y 14 días se muestran como tendencia."
    : "No se han generado eventos de alerta para este filtro.";
}
const CAP_SEVERITY_ORDER = { Extreme: 4, Severe: 3, Moderate: 2, Minor: 1 };
const CAP_LABELS = {
  severity: { Extreme: "Extrema", Severe: "Severa", Moderate: "Moderada", Minor: "Menor" },
  urgency: { Immediate: "Inmediata", Expected: "Prevista", Future: "Futura", Past: "Pasada" },
  certainty: { Observed: "Observada", Likely: "Probable", Possible: "Posible", Unlikely: "Improbable" }
};
function formatCapInstant(value) {
  if (!value) return "No indicada";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toLocaleString("es-ES", {
    dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Madrid"
  });
}
function officialAemetLink(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && ["www.aemet.es", "aemet.es"].includes(url.hostname) ? url.href : null;
  } catch {
    return null;
  }
}
function officialAlertMarkup(item, stale = false) {
  const severity = CAP_LABELS.severity[item.severity] || "No indicada";
  const urgency = CAP_LABELS.urgency[item.urgency] || "No indicada";
  const certainty = CAP_LABELS.certainty[item.certainty] || "No indicada";
  const areas = Array.isArray(item.areas) ? item.areas.join(" · ") : "Ámbito no detallado";
  const link = officialAemetLink(item.url);
  const title = item.headline || item.event || "Aviso meteorológico AEMET";
  return '<article class="official-alert-card' + (stale ? ' is-stale' : '') + '">' +
    '<div class="official-alert-card-head"><strong>' + escapeHTML(title) + '</strong>' +
    '<span class="official-alert-severity">' + escapeHTML(severity) + (stale ? ' · NO VERIFICADO' : '') + '</span></div>' +
    '<dl><div><dt>Urgencia</dt><dd>' + escapeHTML(urgency) + '</dd></div>' +
    '<div><dt>Certeza</dt><dd>' + escapeHTML(certainty) + '</dd></div>' +
    '<div><dt>Inicio efectivo</dt><dd>' + escapeHTML(formatCapInstant(item.effective || item.onset)) + '</dd></div>' +
    '<div><dt>Caducidad publicada</dt><dd>' + escapeHTML(formatCapInstant(item.expires)) + '</dd></div></dl>' +
    '<p><strong>Ámbito publicado:</strong> ' + escapeHTML(areas) + '</p>' +
    (item.description ? '<p>' + escapeHTML(item.description) + '</p>' : '') +
    (item.instruction ? '<p><strong>Instrucción AEMET:</strong> ' + escapeHTML(item.instruction) + '</p>' : '') +
    (link ? '<a href="' + escapeHTML(link) + '" target="_blank" rel="noopener noreferrer">Abrir mensaje oficial AEMET</a>' : '') +
    '</article>';
}
const AVALANCHE_LEVEL_LABELS = {
  "1": "Débil", "2": "Limitado", "3": "Notable", "4": "Fuerte", "5": "Muy fuerte"
};
function avalancheDangerLabel(raw) {
  const value = String(raw ?? "").trim();
  return AVALANCHE_LEVEL_LABELS[value]
    ? "Nivel " + value + " · " + AVALANCHE_LEVEL_LABELS[value]
    : "Nivel publicado: " + (value || "No indicado");
}
function officialAvalancheLink(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "aludes.aragon.es" && url.pathname === "/" && !url.search && !url.hash ? url.href : null;
  } catch {
    return null;
  }
}
function officialAvalancheBulletinMarkup(bulletin, index, stale = false, sourceUrl = "") {
  const validity = bulletin.validity || {};
  const ratings = Array.isArray(bulletin.danger_ratings) ? bulletin.danger_ratings : [];
  const problems = Array.isArray(bulletin.avalanche_problems) ? bulletin.avalanche_problems : [];
  const ratingMarkup = ratings.length ? '<ul>' + ratings.map(rating => {
    const elevation = Array.isArray(rating.elevation_refs) ? rating.elevation_refs.join(", ") : "";
    const aspects = Array.isArray(rating.aspect_refs) ? rating.aspect_refs.join(", ") : "";
    return '<li><strong>' + escapeHTML(avalancheDangerLabel(rating.danger_level)) + '</strong>' +
      '<small>Referencias originales · altitud: ' + escapeHTML(elevation || "no indicada") +
      ' · orientación: ' + escapeHTML(aspects || "no indicada") + '</small></li>';
  }).join("") + '</ul>' : '<p class="muted">Sin grados de peligro extraídos de este registro.</p>';
  const problemMarkup = problems.length ? '<ul>' + problems.map(problem =>
    '<li>' + escapeHTML(problem.problem_type || "Problema no especificado") +
    ' · tamaño publicado: ' + escapeHTML(problem.size || "no indicado") +
    ' · refs. altitud: ' + escapeHTML((problem.elevation_refs || []).join(", ") || "no indicada") +
    ' · refs. orientación: ' + escapeHTML((problem.aspect_refs || []).join(", ") || "no indicada") + '</li>'
  ).join("") + '</ul>' : '<p class="muted">Problemas típicos no disponibles en el registro parseado.</p>';
  const link = officialAvalancheLink(sourceUrl);
  return '<article class="official-alert-card' + (stale ? ' is-stale' : '') + '">' +
    '<div class="official-alert-card-head"><strong>Registro regional ' + (index + 1) + '</strong>' +
    '<span class="official-alert-severity">' + (stale ? 'NO VERIFICADO' : 'BOLETÍN OFICIAL') + '</span></div>' +
    '<p><strong>Validez publicada:</strong> ' + escapeHTML(formatCapInstant(validity.start)) +
    ' – ' + escapeHTML(formatCapInstant(validity.end)) + '</p>' +
    '<strong>Grados de peligro publicados</strong>' + ratingMarkup +
    '<strong>Problemas típicos publicados</strong>' + problemMarkup +
    (link ? '<a href="' + escapeHTML(link) + '" target="_blank" rel="noopener noreferrer">Abrir portal oficial Aludes Aragón</a>' : '') +
    '</article>';
}
function renderOfficialAvalancheBulletin(payload, stale = false, errorMessage = "") {
  const status = $("#official-avalanche-status");
  const list = $("#official-avalanche-list");
  const updated = $("#official-avalanche-updated");
  if (!status || !list || !updated) return;
  const bulletins = Array.isArray(payload?.bulletins) ? payload.bulletins : [];
  const fetchedAt = payload?.fetched_at ? formatCapInstant(payload.fetched_at) : "No disponible";
  if (stale) {
    status.textContent = "Consulta fallida: el boletín actual no está verificado. " +
      (bulletins.length ? "Se conserva la última respuesta solo como referencia NO VERIFICADA. " : "") +
      (errorMessage ? "(" + errorMessage + ")" : "");
    list.innerHTML = bulletins.length
      ? bulletins.map((item, index) => officialAvalancheBulletinMarkup(item, index, true, payload.source_homepage)).join("")
      : '<p class="muted">No hay una respuesta anterior utilizable. Peligro no disponible; no equivale a nivel 1.</p>';
  } else if (payload?.status === "DISABLED") {
    status.textContent = "Fuente deshabilitada en modo comercial hasta obtener autorización escrita del titular. El peligro es DESCONOCIDO; no se interpreta como nivel 1 ni como ausencia de aludes.";
    list.innerHTML = '<p class="muted">No se muestran datos del boletín. Consulta la fuente oficial directamente.</p><a href="https://aludes.aragon.es/" target="_blank" rel="noopener noreferrer">Abrir portal oficial Aludes Aragón</a>';
  } else if (payload?.status === "AVAILABLE" && bulletins.length) {
    status.textContent = "Boletín oficial recibido · " + bulletins.length +
      " registro(s) regional(es). Los niveles se muestran como categorías oficiales y no se extrapolan a pistas.";
    list.innerHTML = bulletins.map((item, index) =>
      officialAvalancheBulletinMarkup(item, index, false, payload.source_homepage)).join("");
  } else {
    status.textContent = "Boletín no disponible o sin contenido semántico utilizable. El peligro es DESCONOCIDO; no se interpreta como nivel 1 ni como ausencia de aludes.";
    list.innerHTML = '<p class="muted">No hay grados de peligro verificables en la respuesta recibida.</p>';
  }
  updated.innerHTML = 'Última consulta: ' + escapeHTML(fetchedAt) +
    ' · consulta automática cada 30 min · <a href="https://www.aemet.es/es/conocermas/montana/detalles/escala_peligro_aludes" target="_blank" rel="noopener noreferrer">Escala europea de peligro de aludes · AEMET</a>';
}
async function loadOfficialAvalancheBulletin() {
  if (state.avalancheBusy) return;
  state.avalancheBusy = true;
  const button = $("#official-avalanche-refresh");
  if (button) button.disabled = true;
  try {
    const response = await fetchWithTimeout("/api/v1/avalanche/aragon", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (!payload || !["AVAILABLE", "NO_USABLE_BULLETIN_CONTENT", "UNAVAILABLE", "DISABLED"].includes(payload.status)) {
      throw new Error("respuesta del boletín no válida");
    }
    state.avalanchePayload = payload;
    renderOfficialAvalancheBulletin(payload);
  } catch (error) {
    renderOfficialAvalancheBulletin(state.avalanchePayload, true, error.message);
  } finally {
    state.avalancheBusy = false;
    if (button) button.disabled = false;
  }
}
function renderMetNorwayForecast(payload, stale = false, errorMessage = "") {
  const status = $("#met-norway-status");
  const list = $("#met-norway-list");
  const updated = $("#met-norway-updated");
  if (!status || !list || !updated) return;
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  const metadata = payload?.metadata || {};
  const resortLabel = payload?.resort === "panticosa" ? "Panticosa" : "Formigal";
  const sourceUpdated = metadata.source_updated_at ? formatCapInstant(metadata.source_updated_at) : "No verificable";
  const retrieved = metadata.retrieved_at ? formatCapInstant(metadata.retrieved_at) : "No disponible";
  const formatMetric = (value, suffix, digits = 1) =>
    Number.isFinite(value) ? Number(value).toFixed(digits) + suffix : "No disponible";

  if (stale) {
    status.textContent = "Consulta fallida: el estado actual de MET Norway no está verificado. " +
      (rows.length ? "La última respuesta se conserva solo como referencia NO VERIFICADA. " : "") +
      (errorMessage ? "(" + errorMessage + ")" : "");
  } else if (payload?.status === "AVAILABLE" && rows.length) {
    status.textContent = "Previsión disponible para " + resortLabel +
      " · " + rows.length + " pasos temporales originales · horizonte " +
      formatMetric(metadata.horizon_hours, " h", 0) + ".";
  } else if (payload?.status === "DEGRADED" && rows.length) {
    status.textContent = "Previsión degradada para " + resortLabel +
      ". Comprueba la antigüedad de la fuente antes de utilizarla.";
  } else {
    status.textContent = "Fuente no disponible. No se muestran valores sustitutos ni se interpreta la ausencia de datos como ausencia de riesgo.";
  }

  if (!rows.length) {
    list.innerHTML = '<p class="muted">No hay pasos de previsión verificables para esta estación.</p>';
  } else {
    const startMs = Date.parse(rows[0].time);
    const targets = [0, 6, 12, 24, 48, 72, 120, 168];
    const sample = [];
    if (Number.isFinite(startMs)) {
      for (const target of targets) {
        const targetMs = startMs + target * 3600000;
        const nearest = rows.reduce((best, row) =>
          Math.abs(Date.parse(row.time) - targetMs) < Math.abs(Date.parse(best.time) - targetMs) ? row : best
        , rows[0]);
        if (nearest && !sample.some(item => item.time === nearest.time)) sample.push(nearest);
      }
    } else {
      sample.push(...rows.slice(0, 8));
    }
    list.innerHTML = sample.map(row => {
      const wind = formatMetric(row.wind_kmh, " km/h");
      const gust = formatMetric(row.wind_gust_kmh, " km/h");
      const precip = Number.isFinite(row.precipitation_mm)
        ? Number(row.precipitation_mm).toFixed(1) + " mm / " +
          (Number.isFinite(row.precipitation_period_hours) ? row.precipitation_period_hours + " h" : "intervalo no indicado")
        : "No disponible";
      const probability = formatMetric(row.precipitation_probability_pct, "%", 0);
      return '<article class="official-alert-card' + (stale ? ' is-stale' : '') + '">' +
        '<div class="official-alert-card-head"><strong>' + escapeHTML(formatCapInstant(row.time)) + '</strong>' +
        '<span class="official-alert-severity">' + escapeHTML(row.symbol_code || "Sin símbolo") + '</span></div>' +
        '<dl><div><dt>Temperatura</dt><dd>' + escapeHTML(formatMetric(row.temperature_c, " °C")) + '</dd></div>' +
        '<div><dt>Viento / racha</dt><dd>' + escapeHTML(wind + " / " + gust) + '</dd></div>' +
        '<div><dt>Precipitación del intervalo</dt><dd>' + escapeHTML(precip) + '</dd></div>' +
        '<div><dt>Probabilidad de precipitación</dt><dd>' + escapeHTML(probability) + '</dd></div></dl>' +
        '</article>';
    }).join("");
  }
  const grid = metadata.provider_grid_point || null;
  const gridPointText = grid && Number.isFinite(grid.latitude) && Number.isFinite(grid.longitude)
    ? Number(grid.latitude).toFixed(4) + ", " + Number(grid.longitude).toFixed(4) +
      " · cota de celda: " + formatMetric(grid.altitude_m, " m", 0) + " (no cota de pista)"
    : "celda de rejilla no verificable";
  updated.textContent = "MET Norway · " + (metadata.attribution || "atribución pendiente") +
    " · actualización del proveedor: " + sourceUpdated +
    " · última consulta: " + retrieved +
    " · edad de la fuente: " + formatMetric(metadata.source_age_seconds, " s", 0) +
    " · " + gridPointText +
    " · consulta automática y caché mínima: 3 h (proceso único) · precipitación por intervalo, no nieve acumulada.";
}
async function loadMetNorwayForecast() {
  const resort = $("#resort")?.value || "formigal";
  if (state.metNorwayBusy) {
    state.metNorwayPendingResort = resort;
    return;
  }
  if (state.metNorwayPayload && state.metNorwayPayload.resort !== resort) {
    state.metNorwayPayload = null;
  }
  state.metNorwayBusy = true;
  const button = $("#met-norway-refresh");
  if (button) button.disabled = true;
  try {
    const response = await fetchWithTimeout(
      "/api/v1/weather/met-norway?resort=" + encodeURIComponent(resort),
      { cache: "no-store" },
    );
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (!payload || payload.resort !== resort ||
        !["AVAILABLE", "DEGRADED", "UNAVAILABLE"].includes(payload.status)) {
      throw new Error("respuesta MET Norway no válida");
    }
    state.metNorwayPayload = payload;
    renderMetNorwayForecast(payload);
  } catch (error) {
    renderMetNorwayForecast(state.metNorwayPayload, true, error.message);
  } finally {
    state.metNorwayBusy = false;
    if (button) button.disabled = false;
    const pendingResort = state.metNorwayPendingResort;
    state.metNorwayPendingResort = null;
    if (pendingResort && pendingResort !== resort) {
      await loadMetNorwayForecast();
    }
  }
}
function renderOfficialAemetAlerts(payload, stale = false, errorMessage = "") {
  const status = $("#official-alert-status");
  const list = $("#official-alert-list");
  const updated = $("#official-alert-updated");
  if (!status || !list || !updated) return;
  const items = Array.isArray(payload?.alerts) ? [...payload.alerts] : [];
  items.sort((a, b) => (CAP_SEVERITY_ORDER[b.severity] || 0) - (CAP_SEVERITY_ORDER[a.severity] || 0) ||
    String(a.expires || "").localeCompare(String(b.expires || "")));
  const fetchedAt = payload?.fetched_at ? formatCapInstant(payload.fetched_at) : "No disponible";
  if (stale) {
    status.textContent = "Consulta fallida: el estado actual de AEMET es desconocido. " +
      (items.length ? "Se conserva la última respuesta solo como referencia NO VERIFICADA; no se afirma que siga vigente. " : "") +
      (errorMessage ? "(" + errorMessage + ")" : "");
    list.innerHTML = items.length
      ? items.map(item => officialAlertMarkup(item, true)).join("")
      : '<p class="muted">No hay una respuesta anterior utilizable. No interpretes este estado como ausencia de avisos.</p>';
  } else if (payload?.status === "AVAILABLE") {
    const count = Number.isInteger(payload.active_count) ? payload.active_count : items.length;
    status.textContent = "Feed oficial consultado correctamente · " + count + " aviso(s) CAP activo(s) en el ámbito publicado." +
      " La ausencia de avisos publicados no demuestra ausencia de riesgo." +
      (payload.served_from_cache ? " Respuesta servida desde caché del servidor." : "");
    list.innerHTML = items.length
      ? items.map(item => officialAlertMarkup(item)).join("")
      : '<p class="muted">AEMET no publica avisos CAP activos para el ámbito consultado en esta respuesta.</p>';
  } else if (payload?.status === "DEGRADED") {
    status.textContent = "Feed degradado: respuesta parcial; no se puede confirmar que el listado esté completo." +
      (payload.served_from_cache ? " Respuesta de caché." : "");
    list.innerHTML = items.length
      ? items.map(item => officialAlertMarkup(item)).join("")
      : '<p class="muted">No hay avisos utilizables en la respuesta parcial; estado no confirmado.</p>';
  } else {
    status.textContent = "Feed oficial no disponible. El estado de avisos es DESCONOCIDO; no equivale a cero avisos ni a ausencia de riesgo.";
    list.innerHTML = '<p class="muted">No se han podido verificar los avisos meteorológicos oficiales.</p>';
  }
  updated.textContent = "Última consulta: " + fetchedAt + " · consulta automática cada minuto · caché del servidor de hasta 120 s · ámbito regional, no por pista.";
}
async function loadOfficialAemetAlerts() {
  if (state.officialAlertsBusy) return;
  state.officialAlertsBusy = true;
  const button = $("#official-alerts-refresh");
  if (button) button.disabled = true;
  try {
    const response = await fetchWithTimeout("/api/v1/alerts/official", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (!payload || !["AVAILABLE", "DEGRADED", "UNAVAILABLE"].includes(payload.status)) {
      throw new Error("respuesta AEMET no válida");
    }
    state.officialAlertsPayload = payload;
    renderOfficialAemetAlerts(payload);
  } catch (error) {
    renderOfficialAemetAlerts(state.officialAlertsPayload, true, error.message);
  } finally {
    state.officialAlertsBusy = false;
    if (button) button.disabled = false;
  }
}
async function loadCaptureComparison() {
  const output = document.querySelector("#capture-change");
  if (!output) return;
  try {
    const response = await fetchWithTimeout("/api/captures/comparison?resort=" + encodeURIComponent($("#resort").value), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const comparison = await response.json();
    if (comparison.status !== "available") {
      output.textContent = "Comparación no disponible: " +
        (comparison.status === "insufficient_history" ? "se necesitan dos capturas persistidas." : "no hay conexión de lectura disponible.");
      return;
    }
    const deltas = comparison.deltas || {};
    const formatDelta = (key, unit) => deltas[key] == null ? "sin comparación" :
      (deltas[key] > 0 ? "+" : "") + Number(deltas[key]).toFixed(1) + " " + unit;
    const current = comparison.current || {};
    output.textContent = "Desde la captura anterior (" + formatLocalInstant(current.ingested_at) + "): temperatura media " +
      formatDelta("temperature_mean_c", "°C"); 
    output.textContent += "; lluvia acumulada " + formatDelta("rain_total_mm", "mm") +
      "; precipitación total " + formatDelta("precipitation_total_mm", "mm") +
      "; nieve " + formatDelta("snowfall_total_cm", "cm") + ". Fuente actual: " +
      escapeHTML(current.source || "no identificada") + " (" + escapeHTML(current.provenance_status || "procedencia desconocida") + ")." +
      (current.synthetic ? " Captura sintética." : "") + (current.stale ? " Captura desactualizada." : "");
  } catch {
    output.textContent = "Comparación no disponible; no se ha consultado ni modificado ninguna captura de producción desde la interfaz de prueba.";
  }
}
async function loadAlerts(resort, mode, cycleId = newCycleId()) {
  $("#alerts").textContent = "Calculando alertas…";
  try {
    const response = await fetchWithTimeout("/api/alerts?resort=" + encodeURIComponent(resort) + "&mode=" + encodeURIComponent(mode) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    state.alerts = Array.isArray(payload.items) ? payload.items : [];
    state.alertSummary = { total_alert_records: payload.total_alert_records ?? payload.count ?? state.alerts.length };
    state.schematicPredictions = Object.fromEntries((payload.piste_predictions || []).map(item => [item.piste_id, item]));
    renderAlertRows();
    renderList();
    renderMap(state.currentPayload);
    return true;
  } catch (error) {
    state.alertError = error.message;
    state.alerts = [];
    state.alertSummary = null;
    state.schematicPredictions = {};
    $("#alert-count").textContent = "—";
    $("#alerts").textContent = error.message === "HTTP 503"
      ? persistenceFailureText() + " Las alertas no se han actualizado."
      : "No se pudieron cargar las alertas (" + error.message + ").";
    renderMap(state.currentPayload);
    renderList();
    return false;
  }
}
function renderGeospatial(meta) {
  if (!meta) return '<div class="geo-meta">Cartografía y cotas individuales: no verificadas.</div>';
  const bits = [];
  if (meta.cota_max_m != null && meta.cota_min_m != null) bits.push("Cotas " + meta.cota_min_m + "–" + meta.cota_max_m + " m");
  if (meta.length_m != null) bits.push("Longitud " + Number(meta.length_m).toLocaleString("es-ES",{maximumFractionDigits:0}) + " m");
  if (meta.geometry_geojson && meta.geometry_is_valid) bits.push("Trazado GPS validado");
  else bits.push("GPS no disponible");
  if (!bits.length) bits.push("Cotas y longitud no verificadas");
  return '<div class="geo-meta">' + bits.map(escapeHTML).join(" · ") + '</div>';
}
function horizonKeys() { return ["24h", "48h", "72h", "7d", "14d"]; }
function selectedHorizonValue(payload = state.currentPayload) {
  return payload?.result?.horizons?.[state.selectedHorizon] || null;
}
function formatLocalInstant(value) {
  if (!value) return "no disponible";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "no disponible";
  return new Intl.DateTimeFormat("es-ES", {
    timeZone:"Europe/Madrid", dateStyle:"medium", timeStyle:"short"
  }).format(date);
}
function relativeInstant(value) {
  if (!value) return "";
  const timestamp = new Date(value).getTime();
  if (!Number.isFinite(timestamp)) return "";
  const minutes = Math.round((Date.now() - timestamp) / 60000);
  if (minutes < 0) return "en " + Math.abs(minutes) + " min";
  if (minutes < 60) return "hace " + minutes + " min";
  const hours = Math.round(minutes / 60);
  if (hours < 24) return "hace " + hours + " h";
  return "hace " + Math.round(hours / 24) + " días";
}
async function loadSnapshotStatus(resort) {
  const node = document.querySelector("#snapshot-meta");
  if (!node) return;
  node.textContent = "Consultando snapshot persistido…";
  try {
    const response = await fetchWithTimeout("/api/snapshot?resort=" + encodeURIComponent(resort), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const snapshot = await response.json();
    if (snapshot.status === "SUCCESS") {
      node.innerHTML =
        '<div><strong>Estado:</strong> SUCCESS · snapshot persistido</div>' +
        '<div><strong>Estación:</strong> ' + escapeHTML(snapshot.station) + '</div>' +
        '<div><strong>Generado:</strong> ' + escapeHTML(snapshot.generated_at || "no disponible") + '</div>' +
        '<div><strong>Origen:</strong> ' + escapeHTML(snapshot.source || "no identificado") + '</div>' +
        '<div><strong>SHA-256:</strong> ' + escapeHTML(snapshot.snapshot_sha256 || "no disponible") + '</div>' +
        '<div><strong>Horizontes:</strong> ' + escapeHTML((snapshot.horizons || []).join(", ") || "no declarados") + '</div>' +
        (snapshot.synthetic ? '<p class="model-warning">La captura está marcada como sintética; no se presenta como dato real.</p>' : '') +
        (snapshot.stale ? '<p class="model-warning">La captura está desactualizada.</p>' : '');
    } else {
      node.textContent = (snapshot.status || "EMPTY") + " · " +
        (snapshot.reason || "Sin snapshot meteorológico persistido para este periodo.");
    }
  } catch (error) {
    node.textContent = "ERROR · Snapshot no disponible: " + error.message;
  }
}
function renderSnapshotMeta(payload) {
  const meta = payload.weather_provenance || {};
  const observed = payload.snow_observation ? "VERIFICADO · observación sectorial disponible" : "AUSENTE / NO VERIFICADO · sin observación sectorial utilizable";
  const provenanceStatus = meta.provenance_status || "desconocida";
  const updated = meta.ingested_at || meta.fetched_at || "no disponible";
  const firstForecast = meta.hourly_summary?.start_time || meta.start_time || null;
  const localLabel = formatLocalInstant(firstForecast);
  const relative = relativeInstant(firstForecast);
  const firstNode = document.querySelector("#forecast-first-instant");
  if (firstNode) firstNode.textContent = firstForecast
    ? "Primer instante del pronóstico: " + localLabel + (relative ? " · " + relative : "") +
      ". La hora de emisión del modelo no está disponible en los metadatos."
    : "Primer instante del pronóstico: no disponible. La hora de emisión del modelo tampoco está disponible.";
  $("#snapshot-meta").innerHTML =
    '<div><strong>Última captura registrada (ISO/UTC):</strong> ' + escapeHTML(updated) + '</div>' +
    '<div><strong>Primer instante del pronóstico (ISO/UTC):</strong> ' + escapeHTML(firstForecast || "no disponible") + '</div>' +
    '<div><strong>Hora de captura (ISO/UTC):</strong> ' + escapeHTML(meta.snapshot_at || "no disponible") + '</div>' +
    '<div><strong>snapshot_id:</strong> ' + escapeHTML(meta.snapshot_id || "no disponible") + '</div>' +
    '<div><strong>capture_id:</strong> ' + escapeHTML(meta.capture_id || "no disponible") + '</div>' +
    '<div><strong>Versión del modelo:</strong> ' + escapeHTML(payload.model_version || payload.result?.model_version || "no disponible") + '</div>' +
    '<div><strong>snapshot_sha256:</strong> ' + escapeHTML(meta.snapshot_sha256 || "no disponible") + '</div>' +
    '<div><strong>Procedencia:</strong> <span class="provenance-pill provenance-' + escapeHTML(provenanceStatus) + '">' + escapeHTML(provenanceStatus) + '</span></div>' +
    '<div><strong>Evidencia de nieve:</strong> ' + escapeHTML(observed) + '</div>';
}
function flattenCoordinates(value, out = []) {
  if (!Array.isArray(value)) return out;
  if (value.length >= 2 && Number.isFinite(Number(value[0])) && Number.isFinite(Number(value[1]))) out.push([Number(value[0]), Number(value[1])]);
  else value.forEach(child => flattenCoordinates(child, out));
  return out;
}

function renderExecutiveSummary() {
  const catalog = $("#summary-catalog"), alerts = $("#summary-alerts");
  const selection = $("#summary-selection"), horizon = $("#summary-horizon");
  const status = $("#summary-status");
  if (catalog) catalog.textContent = state.rows.length ? state.rows.length + (state.rows.length === 1 ? " pista" : " pistas") : "—";
  if (alerts) {
    const high = state.alerts.filter(item => item.severity === "high").length;
    alerts.textContent = state.alerts.length ? (high === 1 ? "1 alta" : high + " altas") : (state.alerts.length === 0 && state.alertSummary ? "0" : "—");
  }
  if (selection) selection.textContent = state.rows.find(row => row.id === state.selected)?.name || "—";
  if (horizon) horizon.textContent = horizonLabels[state.selectedHorizon] || state.selectedHorizon;
  if (status) status.textContent = state.persistenceReady === true ? "Persistencia lista" :
    (state.persistenceReady === false ? "Revisar persistencia" : "Consultando");
}
function continuityTone(value) {
  if (!Number.isFinite(value)) return "unknown";
  return value <= 0.35 ? "low" : value < 0.65 ? "mid" : "good";
}

async function loadIngestionHealth() {
  const grid = $("#ingestion-source-grid");
  const badge = $("#ingestion-scheduler-state");
  try {
    const response = await fetchWithTimeout("/api/ingestion/status", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    badge.textContent = payload.scheduler_enabled ? "Planificador habilitado" : "Planificador deshabilitado";
    const labels = {
      open_meteo_formigal: "Open-Meteo · Formigal",
      open_meteo_panticosa: "Open-Meteo · Panticosa",
      aemet_bpa: "AEMET · BPA Pirineo aragonés",
      aemet_stations: "AEMET · estaciones convencionales",
      saih_ebro: "SAIH Ebro",
      cnig_mdt: "CNIG · MDT02 / MDT05",
      "sentinel-2-l2a": "Copernicus · Sentinel-2 L2A",
      "sentinel-1-grd": "Copernicus · Sentinel-1 GRD"
    };
    const entries = Object.entries(payload.sources || {});
    const cards = entries.map(([key, source]) => {
      const status = source.status || "PENDING";
      const age = source.staleness_seconds == null ? "Edad no disponible" :
        "Antigüedad: " + Math.floor(source.staleness_seconds / 3600) + " h";
      const id = source.product_id || (source.detail && source.detail.match(/snapshot_id=([a-f0-9]+)/)?.[1]) || "—";
      const last = source.last_success_at || source.fetched_at || "Sin sincronización confirmada";
      return '<article class="ingestion-source-card"><div class="ingestion-source-head"><strong>' +
        (labels[key] || key) + '</strong><span class="source-state state-' + status.toLowerCase() + '">' +
        status + '</span></div><p>' + age + '</p><p>Última consulta correcta: ' + last + '</p><p>ID: <code>' + id + '</code></p>' +
        (source.detail ? '<small>' + source.detail + '</small>' : '') +
        (source.error_type ? '<small>Error: ' + source.error_type + '</small>' : '') + '</article>';
    });
    if (!payload.aemet_api_key_configured && !payload.sources.aemet_bpa) {
      cards.push('<article class="ingestion-source-card"><strong>AEMET OpenData</strong><span class="source-state state-unconfigured">UNCONFIGURED</span><p>UNCONFIGURED_API_KEY</p></article>');
    }
    if (!payload.saih_feed_configured && !payload.sources.saih_ebro) {
      cards.push('<article class="ingestion-source-card"><strong>SAIH Ebro</strong><span class="source-state state-unconfigured">UNCONFIGURED</span><p>Feed oficial sin endpoint verificado configurado.</p></article>');
    }
    grid.innerHTML = cards.join("") || "<p>El planificador aún no ha completado un ciclo.</p>";
    $("#ingestion-status-updated").textContent = new Date().toISOString();
  } catch (error) {
    badge.textContent = "Estado no disponible";
    grid.textContent = "No se pudo consultar la salud de conectores (" + error.message + ").";
  }
}

function initGeographicMap() {
  const target = $("#geo-map");
  if (!target) return;
  if (!window.L) {
    if (state.leafletLoading) return;
    state.leafletLoading = true;
    const sources = [
      "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js",
      "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
    ];
    const loadSource = index => {
      if (index >= sources.length) {
        state.leafletLoading = false;
        target.textContent = "Librería cartográfica no disponible; no se dibujan geometrías.";
        return;
      }
      const script = document.createElement("script");
      script.src = sources[index];
      script.integrity = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";
      script.crossOrigin = "anonymous";
      script.onload = () => {
        if (window.L) {
          state.leafletLoading = false;
          initGeographicMap();
        } else {
          loadSource(index + 1);
        }
      };
      script.onerror = () => loadSource(index + 1);
      document.head.appendChild(script);
    };
    target.textContent = "Cargando librería cartográfica…";
    loadSource(0);
    return;
  }
  state.geoMap = L.map(target, { scrollWheelZoom: true }).setView([42.77, -0.36], 11);
  state.baseMapLayer = L.tileLayer.wms("https://www.ign.es/wms-inspire/pnoa-ma", {
    layers: "OI.OrthoimageCoverage", format: "image/jpeg", transparent: false,
    version: "1.3.0", attribution: '&copy; <a href="https://www.ign.es/">IGN</a> / <a href="https://pnoa.ign.es/">PNOA</a> · pistas: <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors (ODbL)</a>'
  }).addTo(state.geoMap);
  renderGeographicLayer();
  syncGeoLayerControl();
  if (state.satelliteCataloguePayload) renderSatelliteCatalogueFootprints(state.satelliteCataloguePayload);
  loadMitecoErhinWmsLayers();
  loadIcearagonWmsLayers();
}
function geoFeatureStyle(feature) {
  const id = feature?.properties?.catalog_piste_id;
  const prediction = id ? state.schematicPredictions[id] : null;
  const horizon = prediction?.horizons?.[state.selectedHorizon];
  const value = horizon?.physical_continuity_probability;
  const p = value == null ? null : Number(value);
  const color = !Number.isFinite(p) ? "#8b9aa5" : p <= 0.35 ? "#c94d49" : p < 0.65 ? "#d39a28" : "#229b63";
  return { color, weight: 4, opacity: 0.9 };
}
function syncGeoLayerControl() {
  if (!state.geoMap || !window.L) return;
  if (state.geoLayerControl) state.geoMap.removeControl(state.geoLayerControl);
  const baseLayers = state.baseMapLayer ? { "IGN PNOA": state.baseMapLayer } : {};
  if (state.icearagonCurrentWmsLayer) baseLayers["ICEARAGON · ortofoto actual"] = state.icearagonCurrentWmsLayer;
  const overlays = {};
  if (state.geoLayer) overlays["OSM comunitario · no certificado"] = state.geoLayer;
  if (state.trackLayer) overlays["Track GNSS · cliente"] = state.trackLayer;
  if (state.sentinelFootprintLayer) overlays["Huella Sentinel-2 · cliente"] = state.sentinelFootprintLayer;
  if (state.demoFixtureTrackLayer) overlays["Track GNSS · FIXTURE"] = state.demoFixtureTrackLayer;
  if (state.demoFixtureSentinelLayer) overlays["Huella Sentinel-2 · FIXTURE"] = state.demoFixtureSentinelLayer;
  if (state.satelliteCatalogueLayer) overlays["Huella catálogo Sentinel · metadatos"] = state.satelliteCatalogueLayer;
  for (const item of state.erhinWmsLayers || []) overlays[item.label] = item.layer;
  for (const item of state.icearagonHistoricalWmsLayers || []) overlays[item.label] = item.layer;
  state.geoLayerControl = L.control.layers(baseLayers, overlays, { collapsed: false, position: "topright" }).addTo(state.geoMap);
}

async function loadIcearagonWmsLayers() {
  if (!state.geoMap || !window.L || state.icearagonWmsStatus === "LOADING" || state.icearagonWmsStatus === "AVAILABLE") return;
  state.icearagonWmsStatus = "LOADING";
  try {
    const response = await fetchWithTimeout("/api/v1/geospatial/icearagon/services", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    const services = payload.services || {};
    const current = services.wms_orthophoto_current || {};
    const historical = services.wms_orthophoto_historical || {};
    const attribution = '© <a href="https://icearagon.aragon.es/">Gobierno de Aragón / IGEAR</a>';
    if (current.status === "AVAILABLE" && current.layers?.length) {
      const preferred = current.layers.find(item => item.name && /ortofoto|foto|imagen/i.test(item.name + " " + item.title)) || current.layers.find(item => item.name);
      if (preferred) {
        state.icearagonCurrentWmsLayer = L.tileLayer.wms(current.url, {
          layers: preferred.name, version: "1.3.0", format: "image/jpeg",
          transparent: false, attribution
        });
      }
    }
    state.icearagonHistoricalWmsLayers = [];
    if (historical.status === "AVAILABLE" && historical.layers?.length) {
      for (const item of historical.layers.filter(layer => layer.name).slice(0, 20)) {
        const label = "ICEARAGON · histórico · " + (item.title || item.name);
        state.icearagonHistoricalWmsLayers.push({
          label,
          layer: L.tileLayer.wms(historical.url, {
            layers: item.name, version: "1.3.0", format: "image/jpeg",
            transparent: false, attribution
          })
        });
      }
    }
    state.icearagonWmsStatus = state.icearagonCurrentWmsLayer || state.icearagonHistoricalWmsLayers.length
      ? "AVAILABLE" : "UNAVAILABLE";
    syncGeoLayerControl();
    const status = $("#geo-source-status");
    if (status) status.textContent += " · ICEARAGON WMS: " +
      (state.icearagonCurrentWmsLayer ? "ortofoto actual" : "sin capa actual") +
      " · series históricas disponibles: " + state.icearagonHistoricalWmsLayers.length + ".";
  } catch (error) {
    state.icearagonWmsStatus = "UNAVAILABLE";
    const status = $("#geo-source-status");
    if (status) status.textContent += " · ICEARAGON WMS no disponible (" + error.message + ").";
  }
}

async function loadMitecoErhinWmsLayers() {
  if (!state.geoMap || !window.L || state.erhinWmsStatus === "LOADING" || state.erhinWmsStatus === "AVAILABLE") return;
  state.erhinWmsStatus = "LOADING";
  try {
    const response = await fetchWithTimeout("/api/v1/geospatial/erhin/layers", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    const labels = {
      snow_stakes: "MITECO ERHIN · pértigas",
      telenivometers: "MITECO ERHIN · telenivómetros",
      snow_subbasins: "MITECO ERHIN · subcuencas nivales"
    };
    const discovered = [];
    for (const service of payload.services || []) {
      if (service.status !== "AVAILABLE" || !service.layers?.length) continue;
      const preferred = service.layers.find(layer => /pertiga|telenivomet|subcuenca/i.test(layer.name + " " + layer.title)) || service.layers[0];
      const layer = L.tileLayer.wms(service.url, {
        layers: preferred.name,
        version: "1.3.0",
        format: "image/png",
        transparent: true,
        attribution: '© <a href="https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html">MITECO / ERHIN</a>'
      });
      discovered.push({ label: labels[service.service_id] || service.title, layer, sourceLayer: preferred.name });
    }
    state.erhinWmsLayers = discovered;
    state.erhinWmsStatus = discovered.length ? "AVAILABLE" : "UNAVAILABLE";
    syncGeoLayerControl();
    const status = $("#geo-source-status");
    if (status) status.textContent += " · MITECO ERHIN WMS: " + discovered.length + " capas disponibles en el control de capas; inventario cartográfico 2022, no medición en tiempo real.";
  } catch (error) {
    state.erhinWmsStatus = "UNAVAILABLE";
    const status = $("#geo-source-status");
    if (status) status.textContent += " · MITECO ERHIN WMS no disponible (" + error.message + ").";
  }
}


function renderGeographicLayer() {
  const evidence = $("#map-evidence");
  if (evidence) evidence.textContent = state.geoFeatures?.features?.length
    ? "OSM · geometría comunitaria no verificada"
    : "GPS AUSENTE / NO VERIFICADO";
  if (!state.geoMap || !window.L) return;
  if (state.geoLayer) state.geoMap.removeLayer(state.geoLayer);
  state.geoLayer = null;
  if (state.geoFeatures?.features?.length) state.geoLayer = L.geoJSON(state.geoFeatures, {
    style: geoFeatureStyle,
    onEachFeature: (feature, layer) => {
      const props = feature.properties || {};
      const id = props.catalog_piste_id;
      const prediction = id ? state.schematicPredictions[id] : null;
      const value = prediction?.horizons?.[state.selectedHorizon]?.physical_continuity_probability;
      const probability = value == null || !Number.isFinite(Number(value)) ? "No disponible" : formatProbability(Number(value));
      const title = escapeHTML(props.name || "Pista OSM");
      const match = id ? "Coincidencia exacta de nombre con catálogo: " + escapeHTML(id) : "Sin correspondencia inequívoca con pista del catálogo";
      layer.bindPopup('<div class="geo-popup"><strong>' + title + '</strong>' +
        '<div>Geometría: OpenStreetMap (comunidad)</div><div>Probabilidad modelada (' + escapeHTML(state.selectedHorizon) + '): ' +
        escapeHTML(probability) + '</div><div>' + match + '</div><div>Estado: no certificada por operador ni levantamiento GNSS</div></div>');
      if (id) layer.on("click", () => selectPiste(id));
    }
  }).addTo(state.geoMap);
  if (state.geoLayer) {
    const bounds = state.geoLayer.getBounds();
    if (bounds.isValid()) state.geoMap.fitBounds(bounds.pad(0.08), { maxZoom: 14 });
  }
  syncGeoLayerControl();
}

function renderSatelliteCatalogueFootprints(payload) {
  if (!state.geoMap || !window.L) return;
  if (state.satelliteCatalogueLayer) state.geoMap.removeLayer(state.satelliteCatalogueLayer);
  const items = [...(payload?.sentinel1_grd?.items || []), ...(payload?.sentinel2_l2a?.items || [])]
    .filter(item => item.geometry);
  if (!items.length) { syncGeoLayerControl(); return; }
  const collection = {
    type: "FeatureCollection",
    features: items.map(item => ({
      type: "Feature", id: item.id, geometry: item.geometry,
      properties: { product_id: item.id, collection: item.collection, datetime: item.datetime,
        cloud_cover_percent: item.cloud_cover_percent, pixel_processing: "NOT_PERFORMED" }
    }))
  };
  state.satelliteCatalogueLayer = L.geoJSON(collection, {
    style: { color: "#77a9d8", weight: 1.5, dashArray: "3 5", fillOpacity: 0.015 },
    onEachFeature: (feature, layer) => layer.bindPopup(
      '<div class="geo-popup"><strong>Footprint catálogo Copernicus</strong>' +
      '<div>' + escapeHTML(feature.properties.collection || "Sentinel") + '</div>' +
      '<div>' + escapeHTML(feature.properties.product_id) + '</div>' +
      '<div>Adquisición: ' + escapeHTML(feature.properties.datetime || "—") + '</div>' +
      '<div>Píxeles no descargados/procesados.</div></div>'
    )
  }).addTo(state.geoMap);
  syncGeoLayerControl();
}

async function loadGeographicSources(resort) {
  const status = $("#geo-source-status"), satellite = $("#satellite-status");
  if (status) status.textContent = "Consultando geometrías comunitarias OpenStreetMap…";
  if (satellite) satellite.textContent = "Consultando catálogo Copernicus Sentinel-1/2…";
  try {
    const response = await fetchWithTimeout("/api/geospatial/pistes?resort=" + encodeURIComponent(resort), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    state.geoFeatures = await response.json();
    state.geoSourceError = null;
    $("#map-evidence").textContent = state.geoFeatures.features.length ? "OSM · geometría comunitaria" : "GPS AUSENTE / NO VERIFICADO";
    if (status) status.textContent = "OpenStreetMap · " + state.geoFeatures.features.length +
      " geometrías encontradas · ODbL · cartografía comunitaria, no certificada por la estación. Consulta: " +
      (state.geoFeatures.retrieved_at || "sin fecha");
    renderGeographicLayer();
  } catch (error) {
    state.geoFeatures = null;
    state.geoSourceError = error.message;
    if (status) status.textContent = "OpenStreetMap no disponible (" + error.message + "). No se muestran trazados inventados.";
    if (state.geoLayer && state.geoMap) { state.geoMap.removeLayer(state.geoLayer); state.geoLayer = null; }
  }
  try {
    const response = await fetchWithTimeout("/api/geospatial/satellite/catalogue?resort=" + encodeURIComponent(resort), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    state.satelliteCataloguePayload = payload;
    const s1 = payload.sentinel1_grd || {}, s2 = payload.sentinel2_l2a || {};
    renderSatelliteCatalogueFootprints(payload);
    const latest = [...(s1.items || []), ...(s2.items || [])].map(item => item.datetime).filter(Boolean).sort().reverse()[0];
    if (satellite) satellite.textContent = "Copernicus STAC · Sentinel-1 GRD: " + (s1.count ?? 0) +
      " productos; Sentinel-2 L2A: " + (s2.count ?? 0) + ". Última adquisición catalogada: " +
      (latest || "no disponible") + ". Solo metadatos: píxeles, máscaras y nieve NO procesados.";
  } catch (error) {
    if (satellite) satellite.textContent = "Catálogo Sentinel no disponible (" + error.message + "). Sin capa satelital procesada.";
  }
}


function addUploadedTrackLayer(feature, fixture = false) {
  if (!state.geoMap || !window.L || !feature) return;
  if (state.trackLayer) state.geoMap.removeLayer(state.trackLayer);
  state.trackLayer = L.geoJSON(feature, {
    style: { color: fixture ? "#e28b36" : "#21b6d7", weight: 5, opacity: 0.95, dashArray: fixture ? "5 5" : null },
    onEachFeature: (item, layer) => layer.bindPopup(
      fixture
        ? '<div class="geo-popup"><strong>FIXTURE · track GNSS sintético</strong><div>Geometría ficticia para demostración visual.</div><div>No procede de una estación ni de una medición de campo.</div></div>'
        : '<div class="geo-popup"><strong>Track GNSS aportado por cliente</strong><div>Esquema de coordenadas y tiempos conforme al contrato</div><div>Fuente y precisión declaradas por el cliente</div><div>No es levantamiento topográfico independiente</div></div>'
    )
  }).addTo(state.geoMap);
  const bounds = state.trackLayer.getBounds();
  if (bounds.isValid()) state.geoMap.fitBounds(bounds.pad(0.1), { maxZoom: 15 });
  syncGeoLayerControl();
}
function addSentinelFootprint(geometry, productId, snowFraction, fixture = false) {
  if (!state.geoMap || !window.L || !geometry) return;
  if (state.sentinelFootprintLayer) state.geoMap.removeLayer(state.sentinelFootprintLayer);
  state.sentinelFootprintLayer = L.geoJSON({
    type: "Feature",
    geometry,
    properties: { product_id: productId, snow_fraction: snowFraction, provenance: fixture ? "FIXTURE" : "CLIENT_PRODUCT" }
  }, {
    style: { color: fixture ? "#e28b36" : "#b28ae6", weight: 2, dashArray: "7 5", fillOpacity: 0.06 },
    onEachFeature: (feature, layer) => layer.bindPopup(
      '<div class="geo-popup"><strong>' + (fixture ? "FIXTURE · huella ráster Sentinel-2" : "Huella georreferenciada Sentinel-2") + '</strong>' +
      '<div>Producto: ' + escapeHTML(productId) + '</div>' +
      (fixture ? '<div>Polígono sintético; no es una escena Copernicus ni contiene píxeles reales.</div>' :
      '<div>Fracción de clase SCL 11 entre píxeles válidos: ' +
      escapeHTML(snowFraction == null ? "No disponible" : (Number(snowFraction) * 100).toFixed(1) + "%") +
      '</div><div>Huella del ráster; no es una capa de profundidad de nieve.</div>') + '</div>'
    )
  }).addTo(state.geoMap);
  const bounds = state.sentinelFootprintLayer.getBounds();
  if (bounds.isValid()) state.geoMap.fitBounds(bounds.pad(0.08), { maxZoom: 13 });
  syncGeoLayerControl();
}
function loadGeospatialDemoFixture() {
  const output = $("#geospatial-demo-status");
  if (!state.geoMap || !window.L) {
    output.textContent = "FIXTURE no cargado: Leaflet no está disponible.";
    return;
  }
  const track = {
    type: "Feature",
    geometry: { type: "LineString", coordinates: [[-0.385,42.755,1780],[-0.378,42.760,1794],[-0.369,42.766,1812],[-0.360,42.772,1821]] },
    properties: { provenance: "FIXTURE", field_verified: false }
  };
  const rasterFootprint = {
    type: "Polygon",
    coordinates: [[[-0.405,42.748],[-0.345,42.748],[-0.345,42.790],[-0.405,42.790],[-0.405,42.748]]]
  };
  if (state.demoFixtureTrackLayer) state.geoMap.removeLayer(state.demoFixtureTrackLayer);
  if (state.demoFixtureSentinelLayer) state.geoMap.removeLayer(state.demoFixtureSentinelLayer);
  state.demoFixtureTrackLayer = L.geoJSON(track, {
    style: { color: "#e28b36", weight: 5, opacity: 0.95, dashArray: "5 5" },
    onEachFeature: (item, layer) => layer.bindPopup(
      '<div class="geo-popup"><strong>FIXTURE · track GNSS sintético</strong><div>Geometría ficticia para demostración visual.</div><div>No procede de una estación ni de una medición de campo.</div></div>'
    )
  }).addTo(state.geoMap);
  state.demoFixtureSentinelLayer = L.geoJSON({
    type: "Feature", geometry: rasterFootprint,
    properties: { provenance: "FIXTURE", product_id: "FIXTURE-S2-L2A-NO-REAL-PRODUCT" }
  }, {
    style: { color: "#e28b36", weight: 2, dashArray: "7 5", fillOpacity: 0.06 },
    onEachFeature: (item, layer) => layer.bindPopup(
      '<div class="geo-popup"><strong>FIXTURE · huella ráster Sentinel-2</strong><div>Polígono sintético; no es una escena Copernicus ni contiene píxeles reales.</div></div>'
    )
  }).addTo(state.geoMap);
  const bounds = state.demoFixtureTrackLayer.getBounds().extend(state.demoFixtureSentinelLayer.getBounds());
  if (bounds.isValid()) state.geoMap.fitBounds(bounds.pad(0.08), { maxZoom: 13 });
  syncGeoLayerControl();
  output.textContent = "FIXTURE / DEMO NO VERIFICADO EN CAMPO · track GNSS y huella ráster sintéticos superpuestos. DEM: solo huella ilustrativa; no hay GeoTIFF, píxeles, elevaciones ni pendiente calculados. Sentinel-2: polígono ilustrativo; no hay escena ni NDSI/SCL procesados. No se ha llamado a la API, no se ha guardado ni persistido ningún dato.";
}
function clearGeospatialDemoFixture() {
  if (state.demoFixtureTrackLayer && state.geoMap) state.geoMap.removeLayer(state.demoFixtureTrackLayer);
  if (state.demoFixtureSentinelLayer && state.geoMap) state.geoMap.removeLayer(state.demoFixtureSentinelLayer);
  state.demoFixtureTrackLayer = null;
  state.demoFixtureSentinelLayer = null;
  syncGeoLayerControl();
  $("#geospatial-demo-status").textContent = "Fixture retirada. Las capas aportadas por cliente no se modifican; no hay cambios de persistencia.";
}
async function analyseTrackDem() {
  const track = $("#track-file").files[0], dem = $("#dem-file").files[0], output = $("#track-result");
  if (!track) { output.textContent = "Selecciona un track GNSS real."; return; }
  if (track.size > 5 * 1024 * 1024 || (dem && dem.size > 100 * 1024 * 1024)) {
    output.textContent = "Límite excedido: track 5 MB; DEM 100 MB."; return;
  }
  let metadata, demMetadata;
  try {
    metadata = JSON.parse($("#track-metadata").value);
    demMetadata = JSON.parse($("#dem-metadata").value);
  } catch {
    output.textContent = "Los metadatos GNSS/DEM deben ser JSON válido."; return;
  }
  const button = $("#track-analyse");
  button.disabled = true; output.textContent = "Validando y muestreando archivos en memoria…";
  try {
    const form = new FormData();
    form.append("track_file", track);
    form.append("metadata_json", JSON.stringify(metadata));
    if (dem) {
      form.append("dem_file", dem);
      form.append("dem_metadata_json", JSON.stringify(demMetadata));
    }
    const response = await fetchWithTimeout("/api/geospatial/track/analyse", { method: "POST", body: form });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || ("HTTP " + response.status));
    const metrics = result.track || {}, raster = result.dem || {};
    const demLine = dem
      ? "DEM: " + raster.status + " · muestras válidas " + raster.sample_count + " · CRS " + (raster.crs || "—") +
        " · elevación " + (raster.elevation_min_m ?? "—") + "–" + (raster.elevation_max_m ?? "—") + " m"
      : "DEM: AUSENTE / NO VERIFICADO";
    output.textContent = "GNSS · esquema de posiciones conforme al contrato · fuente no autenticada · " + metrics.point_count + " puntos · longitud " +
      metrics.horizontal_length_m + " m · desnivel GNSS +" + metrics.cumulative_ascent_gnss_m +
      "/−" + metrics.cumulative_descent_gnss_m + " m. " + demLine +
      ". Pendiente DEM: " + JSON.stringify(raster.terrain_slope_degrees_per_track_point || []) +
      ". Orientación DEM: " + JSON.stringify(raster.terrain_aspect_degrees_clockwise_from_grid_north_per_track_point || []) +
      ". No persistido; calibración no realizada.";
    addUploadedTrackLayer(result.track_geojson);
  } catch (error) {
    output.textContent = "Análisis GNSS/DEM rechazado o no disponible: " + error.message;
  } finally { button.disabled = false; }
}
async function processSentinel2() {
  const b03 = $("#s2-b03").files[0], b11 = $("#s2-b11").files[0], scl = $("#s2-scl").files[0];
  const output = $("#s2-result"), button = $("#s2-process");
  if (!b03 || !b11 || !scl) { output.textContent = "Se requieren B03, B11 y SCL del mismo producto."; return; }
  if ([b03,b11,scl].some(file => file.size > 50 * 1024 * 1024)) {
    output.textContent = "Cada banda tiene un límite de 50 MB."; return;
  }
  let metadata;
  try { metadata = JSON.parse($("#s2-metadata").value); }
  catch { output.textContent = "Los metadatos del producto deben ser JSON válido."; return; }
  button.disabled = true; output.textContent = "Aplicando máscaras NoData/SCL y calculando NDSI…";
  try {
    const form = new FormData();
    form.append("green_band", b03); form.append("swir_band", b11); form.append("scl_band", scl);
    form.append("metadata_json", JSON.stringify(metadata));
    const response = await fetchWithTimeout("/api/geospatial/sentinel2/analyse", { method: "POST", body: form });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || ("HTTP " + response.status));
    output.textContent = "Sentinel-2 L2A procesado · " + result.pixel_count + " píxeles · válidos " +
      (Number(result.valid_pixel_fraction) * 100).toFixed(1) + "% · máscara nube/sombra " +
      (Number(result.cloud_shadow_masked_fraction) * 100).toFixed(1) + "% · SCL 11 entre válidos " +
      (result.scl_snow_ice_fraction_of_valid_pixels == null ? "—" :
        (Number(result.scl_snow_ice_fraction_of_valid_pixels) * 100).toFixed(1) + "%") +
      " · NDSI mediano " + (result.ndsi_valid_pixel_median ?? "—") +
      ". Píxeles procesados en memoria; no persistidos. SCL 11 no equivale a espesor ni calibración de campo.";
    addSentinelFootprint(result.footprint_geojson, result.product_id, result.scl_snow_ice_fraction_of_valid_pixels);
  } catch (error) {
    output.textContent = "Procesamiento Sentinel-2 rechazado o no disponible: " + error.message;
  } finally { button.disabled = false; }
}


async function processSentinel1() {
  const vv = $("#s1-vv").files[0], vh = $("#s1-vh").files[0];
  const output = $("#s1-result"), button = $("#s1-process");
  if (!vv) { output.textContent = "Selecciona un ráster VV RTC real."; return; }
  if ([vv,vh].filter(Boolean).some(file => file.size > 50 * 1024 * 1024)) {
    output.textContent = "Cada ráster tiene un límite de 50 MB."; return;
  }
  let metadata;
  try { metadata = JSON.parse($("#s1-metadata").value); }
  catch { output.textContent = "Los metadatos Sentinel-1 deben ser JSON válido."; return; }
  button.disabled = true; output.textContent = "Validando RTC y resumiendo backscatter gamma0…";
  try {
    const form = new FormData();
    form.append("vv_band", vv);
    if (vh) form.append("vh_band", vh);
    form.append("metadata_json", JSON.stringify(metadata));
    const response = await fetchWithTimeout("/api/geospatial/sentinel1/analyse", { method: "POST", body: form });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || ("HTTP " + response.status));
    const vvStats = result.vv || {}, vhStats = result.vh;
    output.textContent = "Sentinel-1 RTC · " + result.product_id + " · órbita " + result.orbit_direction +
      " · incidencia " + result.incidence_angle_deg + "° · VV mediana " + vvStats.median_db + " dB" +
      (vhStats ? " · VH mediana " + vhStats.median_db + " dB" : " · VH no aportado") +
      ". Backscatter resumido en memoria. Inferencia de estado de nieve: NO REALIZADA. No persistido.";
    addSentinelFootprint(result.footprint_geojson, result.product_id, null);
  } catch (error) {
    output.textContent = "Procesamiento Sentinel-1 rechazado o no disponible: " + error.message;
  } finally { button.disabled = false; }
}

function renderMap(payload) {
  $("#map-evidence").textContent = "GPS AUSENTE / NO VERIFICADO";
  const groups = new Map();
  for (const piste of state.rows) {
    if (!groups.has(piste.sector)) groups.set(piste.sector, []);
    groups.get(piste.sector).push(piste);
  }
  if (!state.rows.length) {
    $("#piste-map").innerHTML = '<p class="empty">Catálogo no disponible. No se dibujan geometrías GPS.</p>';
    return;
  }
  const nodes = [...groups.entries()].map(([sector, pistes]) => {
    const cards = pistes.map(piste => {
      const prediction = state.schematicPredictions[piste.id] ||
        (piste.id === state.selected && payload?.result ? { horizons: payload.result.horizons } : null);
      const horizon = prediction?.horizons?.[state.selectedHorizon];
      const raw = horizon?.physical_continuity_probability;
      const probability = raw == null || !Number.isFinite(Number(raw)) ? null : Number(raw);
      const tone = continuityTone(probability);
      const label = probability == null ? "Sin valor" : formatProbability(probability);
      return '<button type="button" class="schematic-node continuity-' + tone +
        (state.selected === piste.id ? ' selected' : '') + '" data-schematic-id="' + escapeHTML(piste.id) +
        '" aria-pressed="' + (state.selected === piste.id) + '">' +
        '<strong>' + escapeHTML(piste.name) + '</strong><small>' + label + '</small></button>';
    }).join("");
    return '<details class="sector-board" open><summary class="sector-board-heading"><h3>' + escapeHTML(sector) +
      '</h3><span>' + pistes.length + ' pistas</span></summary><div class="sector-nodes">' + cards + '</div></details>';
  }).join("");
  $("#piste-map").innerHTML = '<div class="schematic-board" aria-label="Nodos de catálogo agrupados por sector">' + nodes + '</div>';
  document.querySelectorAll("[data-schematic-id]").forEach(button => {
    button.addEventListener("click", () => selectPiste(button.dataset.schematicId));
  });
  renderGeographicLayer();
}

function renderPrediction(payload) {
  state.currentPayload = payload;
  const data = payload.result || {};
  const horizons = data.horizons || {};
  if (!horizons[state.selectedHorizon]) state.selectedHorizon = horizonKeys().find(key => horizons[key]) || "24h";
  const entries = Object.entries(horizons);
  const initialState = payload.initial_state || {
    kind: payload.snow_initial_state?.synthetic === false ? "anchored" : "synthetic",
    anchor_source: payload.snow_initial_state?.source || null,
    anchor_date: payload.snow_initial_state?.observed_at || null
  };
  const syntheticStart = initialState.kind !== "anchored";
  const initialDepthP50 = Number(data.initial_snow_depth_cm?.p50);
  const anchorText = initialState.kind === "anchored"
    ? "Anclaje sectorial: " + (initialState.anchor_source || "fuente no identificada") +
      " · " + formatLocalInstant(initialState.anchor_date) +
      ". No es una medición individual de pista; el SWE se deriva con un prior de densidad."
    : "Sin observaciones que fijen el manto de partida: no se muestran valores absolutos";
  const cards = entries.map(([key, value]) => {
    const continuityValue = Number(value.physical_continuity_probability);
    const continuity = Number.isFinite(continuityValue) ? continuityValue : null;
    const ros = Number(value.ros_risk_probability);
    const swe = value.swe_mm || {}, depth = value.snow_depth_cm || {}, drain = value.liquid_water_drainage_mm || {};
    const range = (metric, digits, unit) => metric && Number.isFinite(Number(metric.p10)) && Number.isFinite(Number(metric.p90))
      ? Number(metric.p10).toFixed(digits) + "–" + Number(metric.p90).toFixed(digits) + " " + unit : "No disponible";
    const drainage = drain.p50 != null && Number.isFinite(Number(drain.p50))
      ? Number(drain.p50).toFixed(1) + " mm" : "No disponible";
    const deltaDepth = Number.isFinite(initialDepthP50) && Number.isFinite(Number(depth.p50))
      ? ((Number(depth.p50) - initialDepthP50) > 0 ? "+" : "") + (Number(depth.p50) - initialDepthP50).toFixed(1) + " cm"
      : "No disponible";
    const continuityLabel = continuity == null ? "Sin indicador" :
      continuity <= 0.35 ? "Continuidad modelada baja" :
      continuity < 0.65 ? "Continuidad modelada intermedia" : "Continuidad modelada alta";
    const rosLabel = !Number.isFinite(ros) ? "No disponible" :
      ros >= 0.30 ? "Umbral de cribado alcanzado" : "Por debajo del umbral de cribado";
    const tone = continuity == null ? "unknown" : continuity <= 0.35 ? "low" : continuity < 0.65 ? "mid" : "good";
    const magnitudeRows = syntheticStart
      ? '<div class="metric-line"><span>Δ espesor P50 respecto al inicio</span><b>' + escapeHTML(deltaDepth) + '</b></div>' +
        '<div class="metric-line"><span>Δ agua drenada acumulada desde el inicio</span><b>' + escapeHTML(drainage === "No disponible" ? drainage : "+" + drainage) + '</b></div>'
      : '<div class="metric-line"><span>SWE · dispersión P10–P90</span><b>' + escapeHTML(range(swe,0,"mm")) + '</b></div>' +
        '<div class="metric-line"><span>Espesor · dispersión P10–P90</span><b>' + escapeHTML(range(depth,1,"cm")) + '</b></div>' +
        '<div class="metric-line"><span>Agua drenada acumulada P50</span><b>' + escapeHTML(drainage) + '</b></div>';
    const longTerm = key === "7d" || key === "14d";
    return '<article class="horizon ' + (key === state.selectedHorizon ? "selected" : "") + (longTerm ? " long-term" : "") + '"><small>' + escapeHTML(horizonLabels[key] || key) + (longTerm ? ' · Tendencia' : ' · Alerta') + '</small>' +
      '<div class="continuity"><b>' + escapeHTML(continuityLabel) + '</b><span>Estado físico modelado</span></div>' +
      '<div class="bar probability-' + tone + '" role="meter" aria-label="Estado de continuidad física modelada" aria-valuemin="0" aria-valuemax="100" ' + (continuity == null ? 'aria-valuetext="Sin valor"' : 'aria-valuenow="' + (continuity >= 0.95 ? 95 : Math.min(94, Math.round(continuity * 100))) + '" aria-valuetext="' + formatProbability(continuity) + '"') + '><i style="width:' + (continuity == null ? 0 : Math.max(0,Math.min(100,continuity * 100))) + '%"></i></div>' +
      (longTerm ? '<p class="long-term-note">previsión de largo plazo con poca fiabilidad</p>' : "") +
      magnitudeRows +
      '<div class="metric-line"><span>Indicador ROS modelado</span><b>' + escapeHTML(rosLabel) + '</b></div>' +
      '<p class="uncertainty">Dispersión de simulaciones · incertidumbre: ' + escapeHTML(value.uncertainty || "no informada") + ' · ' + escapeHTML(value.ensemble_members ?? "—") + ' miembros</p></article>';
  }).join("");
  const modeText = payload.mode === "demo" ? "Modo demo" : (payload.mode === "public" ? "Modo público" : "Modo meteorológico comercial");
  const meta = payload.weather_provenance || {};
  $("#source-label").textContent = meta.synthetic ? "Fuente sintética" : (meta.source === "open_meteo_public" ? "Open-Meteo público" : (meta.source === "open_meteo" ? "Open-Meteo comercial" : "Fuente no identificada"));
  $("#horizon").value = state.selectedHorizon;
  $("#horizon-scrubber").value = String(horizonKeys().indexOf(state.selectedHorizon));
  $("#horizon-label").textContent = horizonLabels[state.selectedHorizon] || state.selectedHorizon;
  $("#prediction").innerHTML =
    '<p class="model-meta">' + escapeHTML(data.model_version || payload.model_version || "Modelo") + " · " + modeText + ' · confianza baja / no validada</p>' +
    '<div class="data-status"><p><strong>Meteorología:</strong> ' + escapeHTML(provenance(meta)) + '</p><p><strong>Manto:</strong> ' + escapeHTML(snowProvenance(payload)) + '</p><p><strong>Estado inicial:</strong> ' + escapeHTML(anchorText) + '</p></div>' +
    renderGeospatial(payload.piste_geospatial) +
    '<div class="horizons">' + (cards || '<p class="muted">Horizontes no disponibles.</p>') + '</div>' +
    '<p class="model-warning">Los cuantiles P10–P90 son dispersión del ensemble, no intervalos calibrados. La continuidad y el riesgo ROS son probabilidades modeladas experimentales; la apertura operativa es desconocida.</p>';
  const factors = payload.explanatory_factors || {};
  const factor = factors.horizons?.[state.selectedHorizon] || {};
  const factorSource = factors.source || "Fuente no identificada";
  const factorTime = formatLocalInstant(factor.valid_time_start || factors.fetched_at);
  const downscaling = factors.downscaling || {};
  const cellAltitudeText = Number.isFinite(Number(factors.weather_cell_altitude_m))
    ? "Altitud de celda meteorológica Open-Meteo: " + Number(factors.weather_cell_altitude_m).toFixed(0) + " m s.n.m."
    : "Altitud de celda meteorológica: no disponible.";
  const freezingMin = factor.freezing_level_height_m_min;
  const freezingMax = factor.freezing_level_height_m_max;
  const freezingLevelText = Number.isFinite(Number(freezingMin)) && Number.isFinite(Number(freezingMax))
    ? Number(freezingMin).toFixed(0) + "–" + Number(freezingMax).toFixed(0) + " m s.n.m. en el horizonte; comparación con la pista pendiente de cota verificada."
    : "No disponible en este horizonte.";
  const downscalingText = downscaling.status === "BLOCKED_UNVERIFIED_PISTE_ELEVATION"
    ? cellAltitudeText + " No calculable: la cota individual de la pista no está verificada."
    : downscaling.status === "BLOCKED_MISSING_REFERENCE_OR_CELL_ALTITUDE"
      ? cellAltitudeText + " No calculable: falta la temperatura de referencia o la altitud de celda."
    : downscaling.status === "BLOCKED_MISSING_PISTE_ELEVATION"
      ? cellAltitudeText + " No calculable: falta la cota de pista."
      : downscaling.status === "EXPLANATORY_ONLY_NOT_ENGINE_FORCING"
        ? "Estimación explicativa; no alimenta las probabilidades del motor."
        : "No disponible.";
  const why = document.querySelector("#why-factors");
  if (why) why.innerHTML =
    '<p><strong>Lluvia prevista:</strong> ' + (factor.rain_total_mm == null ? "No disponible" : Number(factor.rain_total_mm).toFixed(1) + " mm") + '</p>' +
    '<p><strong>Horas con T &gt; 0 °C:</strong> ' + (factor.hours_temperature_above_zero == null ? "No disponible" : factor.hours_temperature_above_zero) + '</p>' +
    '<p><strong>Tendencia de temperatura:</strong> ' + (factor.temperature_trend_c == null ? "No disponible" : (factor.temperature_trend_c > 0 ? "+" : "") + Number(factor.temperature_trend_c).toFixed(1) + " °C") + '</p>' +
    '<p><strong>Cota de 0 °C frente a altitud de pista:</strong> ' + escapeHTML(freezingLevelText) + '</p>' +
    '<p><strong>Ajuste altitudinal explicativo:</strong> ' + escapeHTML(downscalingText) + '</p>' +
    '<small>Fuente: ' + escapeHTML(factorSource) + ' · hora inicial: ' + escapeHTML(factorTime) + '</small>';
  renderSnapshotMeta(payload);
  renderMap(payload);
  renderExecutiveSummary();
}
function setHorizon(key) {
  if (!horizonKeys().includes(key)) return;
  state.selectedHorizon = key;
  $("#horizon").value = key;
  $("#horizon-scrubber").value = String(horizonKeys().indexOf(key));
  $("#horizon-label").textContent = horizonLabels[key];
  renderExecutiveSummary();
  renderGeographicLayer();
  if (state.currentPayload) {
    document.querySelectorAll(".horizon").forEach((card, index) => card.classList.toggle("selected", horizonKeys()[index] === key));
    renderMap(state.currentPayload);
  }
}
async function refreshCurrent() {
  if (state.pilotCommercialMode || !state.selected || state.busy) return;
  await refreshPersistenceStatus();
  const id = state.selected, resort = $("#resort").value, mode = $("#source").value;
  const cycleId = newCycleId();
  try {
    const response = await fetchWithTimeout("/api/predictions/" + encodeURIComponent(id) + "?mode=" + encodeURIComponent(mode) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (state.selected !== id) return;
    renderPrediction(payload);
    const alertsUpdated = await loadAlerts(resort, mode, cycleId);
    await loadCaptureComparison();
    if (!alertsUpdated) throw new Error(state.alertError || "HTTP 503");
    setConnection(true, "Actualizado", $("#source-label").textContent);
  } catch (error) {
    if (error.message === "HTTP 503") $("#prediction").textContent = persistenceFailureText();
    setConnection(false, error.message === "HTTP 503" ? "Persistencia no disponible (503)" : "Sin conexión API");
  }
}
async function validatePilotFile() {
  const button = $("#pilot-validate"), file = $("#pilot-file").files[0];
  const output = $("#pilot-result");
  if (!file) { output.textContent = "Selecciona un fichero antes de validar."; return; }
  if (file.size > 5 * 1024 * 1024) { output.textContent = "El fichero supera el límite de 5 MB."; return; }
  let metadata = null;
  const metadataText = $("#pilot-metadata").value.trim();
  if (metadataText) {
    try { metadata = JSON.parse(metadataText); }
    catch { output.textContent = "Los metadatos complementarios no contienen JSON válido."; return; }
  }
  button.disabled = true;
  output.textContent = "Validando estructura y metadatos…";
  try {
    const response = await fetchWithTimeout("/api/phase5/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: $("#pilot-kind").value, filename: file.name, content: await file.text(), metadata })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || ("HTTP " + response.status));
    const errors = (result.errors || []).slice(0, 8).map(item =>
      '<li>Registro ' + escapeHTML(item.record) + ': ' +
      escapeHTML((item.errors || []).map(error => [error.field, error.message].filter(Boolean).join(" — ")).join("; ")) + '</li>'
    ).join("");
    output.innerHTML = '<strong>' + escapeHTML(result.status.toUpperCase()) + '</strong> · ' +
      escapeHTML(result.accepted) + ' aceptados · ' + escapeHTML(result.rejected) + ' rechazados · ' +
      escapeHTML(result.record_count) + ' registros' +
      (errors ? '<ul>' + errors + '</ul>' : '') +
      '<p>' + escapeHTML(result.notice || "Validación completada.") + '</p>';
  } catch (error) {
    output.textContent = "No se pudo validar el fichero: " + error.message;
  } finally {
    button.disabled = false;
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
  $("#difficulty").textContent = difficultyPresentation(piste.difficulty);
  if (piste.resort === "panticosa") {
    $("#prediction").textContent = "Panticosa sin cobertura meteorológica configurada. No se genera predicción ni se usan datos sintéticos.";
    setConnection(false, "Cobertura meteorológica no configurada", "Panticosa");
    return;
  }
  if (state.pilotCommercialMode) {
    $("#prediction").innerHTML = '<p class="model-warning">Motor horario heredado deshabilitado en el piloto comercial. Consulta la pestaña Fuentes públicas para observaciones AEMET, boletín diario regional y su procedencia. No se muestran predicciones sintéticas ni Open-Meteo.</p>';
    setConnection(true, "Modo comercial · solo lectura", "Open-Meteo excluido");
    return;
  }
  $("#prediction").textContent = "Calculando horizontes…";
  try {
    const response = await fetchWithTimeout("/api/predictions/" + encodeURIComponent(id) + "?mode=" + encodeURIComponent($("#source").value) + "&cycle_id=" + encodeURIComponent(cycleId), { cache: "no-store" });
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
  const resort = $("#resort").value, mode = $("#source").value;
  const mapTitle = $("#map-title");
  if (mapTitle) mapTitle.textContent = "Sectores de " + (resort === "panticosa" ? "Panticosa" : "Formigal");
  const cycleId = newCycleId();
  await loadSnapshotStatus(resort);
  setConnection(false, "Conectando…", state.pilotCommercialMode ? "Modo comercial · sin forecast horario" : (mode === "demo" ? "Modo sintético" : (mode === "public" ? "Open-Meteo público" : "Open-Meteo comercial")));

  try {
    // Catalog transport failures are isolated from prediction/alert failures.
    let catalog;
    try {
      const response = await fetchWithTimeout("/api/pistes?resort=" + encodeURIComponent(resort), { cache: "no-store" });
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

    // These loaders handle their own errors and preserve the catalog state.
    state.alertError = null;
    if (state.pilotCommercialMode || resort === "panticosa") {
      state.alerts = [];
      state.alertSummary = null;
      state.schematicPredictions = {};
      const reason = resort === "panticosa"
        ? "Panticosa sin cobertura meteorológica configurada."
        : "Motor horario heredado bloqueado en modo comercial; no hay feed de alertas oficiales configurado.";
      $("#alerts").textContent = "No disponible · " + reason;
      $("#today-events").textContent = "No disponible · " + reason;
      $("#today-summary").textContent = reason;
      $("#alert-count").textContent = "No disponible";
      renderExecutiveSummary();
    } else {
      const alertsUpdated = await loadAlerts(resort, mode, cycleId);
      if (!alertsUpdated) {
        setConnection(false, state.alertError === "HTTP 503"
          ? "Persistencia no disponible (503)"
          : "Alertas no disponibles");
      }
    }
  } finally {
    state.busy = false;
    // The commercial pilot must remain read-only after every async load.
    $("#refresh").disabled = state.pilotCommercialMode;
    $("#source").disabled = state.pilotCommercialMode;
    if (state.pilotCommercialMode) {
      const publicOption = document.querySelector('#source option[value="public"]');
      const commercialOption = document.querySelector('#source option[value="open_meteo"]');
      if (publicOption) publicOption.disabled = true;
      if (commercialOption) commercialOption.disabled = true;
    }
  }
}
$("#refresh").addEventListener("click", load);
$("#resort").addEventListener("change", () => { state.selected = null; load(); loadMetNorwayForecast(); });
$("#source").addEventListener("change", load);
$("#sector").addEventListener("change", renderList);
$("#filter").addEventListener("input", renderList);
$("#horizon").addEventListener("change", event => setHorizon(event.target.value));
$("#horizon-scrubber").addEventListener("input", event => setHorizon(horizonKeys()[Number(event.target.value)]));
$("#play-timeline").addEventListener("click", toggleTimeline);
$("#poll-interval").addEventListener("change", configurePolling);
$("#catalog-difficulty").addEventListener("change", renderList);
$("#catalog-alert-state").addEventListener("change", renderList);
window.addEventListener("beforeunload", () => { if (state.pollTimer) window.clearInterval(state.pollTimer); if (state.playTimer) window.clearInterval(state.playTimer); if (state.officialAlertTimer) window.clearInterval(state.officialAlertTimer); if (state.avalancheTimer) window.clearInterval(state.avalancheTimer); if (state.metNorwayTimer) window.clearInterval(state.metNorwayTimer); });
loadBrand();
loadBuildInfo();
restorePreferences();
$("#pistes").addEventListener("scroll", () => renderVirtualPistes(false));
["#resort","#sector","#filter","#catalog-difficulty","#catalog-alert-state","#horizon"].forEach(selector => {
  $(selector).addEventListener("change", persistPreferences);
  $(selector).addEventListener("input", persistPreferences);
});
configurePolling();
configureRuntimeMode().then(loadCommercialSourceStatus).then(load).catch(() => load());
$("#official-alerts-refresh").addEventListener("click", loadOfficialAemetAlerts);
$("#official-avalanche-refresh").addEventListener("click", loadOfficialAvalancheBulletin);
$("#met-norway-refresh").addEventListener("click", loadMetNorwayForecast);
loadOfficialAemetAlerts();
loadMetNorwayForecast();
state.metNorwayTimer = window.setInterval(loadMetNorwayForecast, 3 * 60 * 60 * 1000);
state.officialAlertTimer = window.setInterval(loadOfficialAemetAlerts, 60000);
loadOfficialAvalancheBulletin();
state.avalancheTimer = window.setInterval(loadOfficialAvalancheBulletin, 1800000);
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
