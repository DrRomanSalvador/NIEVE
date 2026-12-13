const $ = (selector) => document.querySelector(selector);
const state = { rows: [], selected: null, alerts: [], alertFilter: "all", alertSummary: null, busy: false };
const horizonLabels = { "24h":"24 horas", "48h":"48 horas", "72h":"72 horas", "7d":"7 días", "14d":"14 días" };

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
function provenance(meta) {
  if (!meta) return "Procedencia meteorológica no informada.";
  if (meta.synthetic || meta.source === "synthetic_demo") return "Datos sintéticos de demostración; no son observaciones reales.";
  const source = meta.source === "open_meteo" ? "Open-Meteo · previsión horaria" : "Proveedor meteorológico";
  const freshness = meta.stale ? "caché desactualizada" : meta.served_from_cache ? "caché reciente" : "consulta al proveedor";
  return source + " · " + freshness + (meta.fetched_at ? " · " + meta.fetched_at : "");
}
function snowProvenance(payload) {
  const obs = payload.snow_observation;
  if (obs) return "Aramón · rango sectorial " + obs.depth_min_cm + "–" + obs.depth_max_cm +
    " cm · " + (obs.observed_at || "fecha no disponible") + ". No es una medición individual de esta pista.";
  if (payload.snow_report_provenance?.stale) return "Parte de nieve desactualizado; no se usa en el cálculo. Estado inicial sintético.";
  return "Sin observación sectorial fresca utilizable; SWE inicial estimado, no medido.";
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
  $("#count").textContent = filtered.length + " / " + state.rows.length;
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
    const key = item.piste_id + "|" + item.type;
    if (!groups.has(key)) groups.set(key, { ...item, horizons: [], highCount: 0 });
    const group = groups.get(key);
    group.horizons.push(item.horizon);
    if (item.severity === "high") group.highCount += 1;
  }
  const grouped = [...groups.values()].map(group => ({ ...group, horizons: [...new Set(group.horizons)] }));
  grouped.sort((a,b) => Number(b.highCount > 0) - Number(a.highCount > 0) ||
    Number(b.value) - Number(a.value) || a.piste.localeCompare(b.piste,"es"));
  const totalRecords = state.alertSummary?.total_alert_records ?? state.alerts.length;
  const affected = new Set(filtered.map(item => item.piste_id)).size;
  const highRecords = filtered.filter(item => item.severity === "high").length;
  const recordLabel = state.alertFilter === "all" ? totalRecords + " registros" : filtered.length + "/" + totalRecords + " registros";
  $("#alert-count").textContent = recordLabel + " · " + affected + " pistas · " + highRecords + " altas";
  $("#alerts").innerHTML = grouped.length ? grouped.slice(0,24).map(group => {
    const title = group.type === "ROS_RISK" ? "Riesgo ROS" : "Continuidad física baja";
    const horizons = group.horizons.map(key => horizonLabels[key] || key).join(", ");
    const percent = Math.round(Number(group.value) * 100);
    return '<article class="alert-row"><div><strong>' + escapeHTML(group.piste) +
      '</strong><small>' + escapeHTML(group.sector) + " · " + title + " · " + escapeHTML(horizons) +
      '</small></div><span class="alert-tag ' + (group.highCount ? "high" : "") + '">' +
      (group.highCount ? group.highCount + " altas" : "MODERADA") + " · " + percent + '%</span></article>';
  }).join("") : '<p class="muted">No hay alertas para este filtro y estación.</p>';
}
async function loadAlerts(resort, mode) {
  $("#alerts").textContent = "Calculando alertas…";
  try {
    const response = await fetch("/api/alerts?resort=" + encodeURIComponent(resort) + "&mode=" + encodeURIComponent(mode), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    state.alerts = Array.isArray(payload.items) ? payload.items : [];
    state.alertSummary = { total_alert_records: payload.total_alert_records ?? payload.count ?? state.alerts.length };
    renderAlertRows();
  } catch {
    state.alerts = [];
    state.alertSummary = null;
    $("#alert-count").textContent = "—";
    $("#alerts").textContent = "No se pudieron cargar las alertas.";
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
function renderPrediction(payload) {
  const data = payload.result || {};
  const horizons = data.horizons || {};
  const entries = Object.entries(horizons);
  const cards = entries.map(([key, value]) => {
    const continuity = Math.round(Number(value.physical_continuity_probability) * 100);
    const swe = value.swe_mm || {}, depth = value.snow_depth_cm || {}, drain = value.liquid_water_drainage_mm || {};
    const range = (metric, digits, unit) => metric && Number.isFinite(Number(metric.p10)) && Number.isFinite(Number(metric.p90))
      ? Number(metric.p10).toFixed(digits) + "–" + Number(metric.p90).toFixed(digits) + " " + unit : "No disponible";
    const drainage = drain.p50 != null ? Number(drain.p50).toFixed(1) + " mm" : "No disponible";
    return '<article class="horizon"><small>' + escapeHTML(horizonLabels[key] || key) + '</small>' +
      '<div class="continuity"><b>' + continuity + '%</b><span>Continuidad física<br>estimada</span></div>' +
      '<div class="bar" role="meter" aria-label="Continuidad física" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + continuity + '"><i style="width:' + Math.max(0,Math.min(100,continuity)) + '%"></i></div>' +
      '<div class="metric-line"><span>SWE P10–P90</span><b>' + range(swe,0,"mm") + '</b></div>' +
      '<div class="metric-line"><span>Espesor P10–P90</span><b>' + range(depth,1,"cm") + '</b></div>' +
      '<div class="metric-line"><span>Agua drenada P50</span><b>' + drainage + '</b></div>' +
      '<div class="metric-line"><span>Riesgo ROS</span><b>' + Math.round(Number(value.ros_risk_probability || 0) * 100) + '%</b></div>' +
      '<p class="uncertainty">Incertidumbre: ' + escapeHTML(value.uncertainty || "no informada") + ' · ' +
      escapeHTML(value.ensemble_members ?? "—") + ' miembros</p></article>';
  }).join("");
  const modeText = payload.mode === "demo" ? "Modo demo" : "Modo meteorológico";
  const meta = payload.weather_provenance || {};
  $("#source-label").textContent = meta.synthetic ? "Fuente sintética" : (meta.source === "open_meteo" ? "Open-Meteo" : "Fuente no identificada");
  $("#prediction").innerHTML =
    '<p class="model-meta">' + escapeHTML(data.model_version || payload.model_version || "Modelo") +
    " · " + modeText + ' · confianza baja / no validada</p>' +
    '<div class="data-status"><p><strong>Meteorología:</strong> ' + escapeHTML(provenance(meta)) + '</p>' +
    '<p><strong>Manto:</strong> ' + escapeHTML(snowProvenance(payload)) + '</p></div>' +
    renderGeospatial(payload.piste_geospatial) +
    '<div class="horizons">' + (cards || '<p class="muted">Horizontes no disponibles.</p>') + '</div>' +
    '<p class="model-warning">Los cuantiles P10–P90 son dispersión del ensemble, no intervalos calibrados. La continuidad y el riesgo ROS son cribados experimentales; la apertura operativa es desconocida.</p>';
}
async function selectPiste(id) {
  state.selected = id;
  renderList();
  const piste = state.rows.find(row => row.id === id);
  if (!piste) return;
  $("#name").textContent = piste.name;
  $("#sector-label").textContent = piste.resort.toUpperCase() + " · " + piste.sector;
  $("#difficulty").textContent = piste.difficulty || "—";
  $("#prediction").textContent = "Calculando horizontes…";
  try {
    const response = await fetch("/api/predictions/" + encodeURIComponent(id) + "?mode=" + encodeURIComponent($("#source").value), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (state.selected !== id) return;
    renderPrediction(payload);
    setConnection(true, "Conectado", $("#source-label").textContent);
  } catch {
    $("#prediction").textContent = "No se pudo obtener la predicción. Comprueba la conexión e inténtalo de nuevo.";
    setConnection(false, "Sin respuesta API");
  }
}
async function load() {
  if (state.busy) return;
  state.busy = true;
  $("#refresh").disabled = true;
  const resort = $("#resort").value, mode = $("#source").value;
  setConnection(false, "Conectando…", mode === "demo" ? "Modo sintético" : "Open-Meteo");
  try {
    const response = await fetch("/api/pistes?resort=" + encodeURIComponent(resort), { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    state.rows = await response.json();
    renderSectors();
    renderList();
    const selected = state.rows.some(p => p.id === state.selected) ? state.selected :
      (state.rows[0] && state.rows[0].id);
    if (selected) await selectPiste(selected);
    else {
      $("#prediction").textContent = "No hay pistas para esta estación.";
      setConnection(true, "Conectado", "Catálogo vacío");
    }
    await loadAlerts(resort, mode);
  } catch {
    $("#pistes").textContent = "No se pudo cargar el catálogo.";
    $("#prediction").textContent = "Servicio temporalmente no disponible.";
    setConnection(false, "Sin conexión API");
  } finally {
    state.busy = false;
    $("#refresh").disabled = false;
  }
}
$("#refresh").addEventListener("click", load);
$("#resort").addEventListener("change", () => { state.selected = null; load(); });
$("#source").addEventListener("change", load);
$("#sector").addEventListener("change", renderList);
$("#filter").addEventListener("input", renderList);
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
