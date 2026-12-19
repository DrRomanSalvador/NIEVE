"use strict";

const ENDPOINT = "/api/ops/data-trust";
const VERDICTS = ["FRESCO", "VENCIDO", "SIN_DATOS", "DESACTIVADO", "SIN_POLITICA", "SIN_EDAD"];
const LABELS = {
  FRESCO: "Fresca",
  VENCIDO: "Vencida",
  SIN_DATOS: "Sin datos",
  DESACTIVADO: "Desactivada",
  SIN_POLITICA: "Sin política",
  SIN_EDAD: "Sin antigüedad",
};

const $ = (id) => document.getElementById(id);
const state = { payload: null, selected: null };

function downloadFile(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadCsv() {
  if (!state.payload) return;
  const generatedAt = new Date().toISOString();
  const stamp = generatedAt.replace(/[:.]/g, "-");
  downloadFile(`nieve-data-trust-${stamp}.csv`,
    window.NieveTrustExport.buildCsv(state.payload, generatedAt),
    "text/csv;charset=utf-8");
}

function downloadJson() {
  if (!state.payload) return;
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  downloadFile(`nieve-data-trust-${stamp}.json`,
    JSON.stringify(state.payload, null, 2),
    "application/json;charset=utf-8");
}

function humanAge(seconds) {
  if (typeof seconds !== "number" || !isFinite(seconds)) return "AUSENTE";
  const s = Math.max(0, Math.round(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h >= 48) return `${Math.floor(h / 24)} d ${h % 24} h`;
  if (h > 0) return `${h} h ${m} min`;
  return `${m} min`;
}

function humanThreshold(seconds) {
  return typeof seconds === "number" && isFinite(seconds) ? humanAge(seconds) : "AUSENTE";
}

function availabilityText(value) {
  return {
    DISPONIBILIDAD_COMPLETA: "Disponibilidad completa",
    DISPONIBILIDAD_PARCIAL: "Disponibilidad parcial",
    SIN_DATOS_UTILIZABLES: "Sin datos utilizables",
    SIN_FUENTES: "Sin fuentes",
  }[value] || "Sin evaluar";
}

function availabilityClass(value) {
  return {
    DISPONIBILIDAD_COMPLETA: "pill-ok",
    DISPONIBILIDAD_PARCIAL: "pill-warn",
    SIN_DATOS_UTILIZABLES: "pill-bad",
    SIN_FUENTES: "pill-bad",
  }[value] || "pill-wait";
}

function rows(payload) {
  const sources = (payload && payload.sources) || {};
  return Object.keys(sources)
    .map((name) => ({ name, ...sources[name] }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function filtered(data) {
  const q = $("q").value.trim().toLowerCase();
  const verdict = $("filter").value;
  return data.filter((row) => {
    if (verdict && row.verdict !== verdict) return false;
    if (!q) return true;
    return `${row.name} ${row.class || ""}`.toLowerCase().includes(q);
  });
}

function renderKpis(payload) {
  const counts = payload.counts || {};
  $("kpi-total").textContent = String(rows(payload).length);
  $("kpi-fresco").textContent = String(counts.FRESCO || 0);
  $("kpi-vencido").textContent = String(counts.VENCIDO || 0);
  $("kpi-sin-datos").textContent = String(counts.SIN_DATOS || 0);
  $("kpi-desactivado").textContent = String(counts.DESACTIVADO || 0);
  $("kpi-sin-politica").textContent = String((counts.SIN_POLITICA || 0) + (counts.SIN_EDAD || 0));
  const badge = $("availability");
  badge.textContent = availabilityText(payload.availability);
  badge.className = `pill ${availabilityClass(payload.availability)}`;
  const at = payload.evaluated_at ? new Date(payload.evaluated_at) : null;
  $("evaluated-at").textContent = at && !isNaN(at) ? `Evaluado ${at.toLocaleString("es-ES")}` : "Fecha de evaluación AUSENTE";
}

function renderList(data) {
  const list = $("source-list");
  list.textContent = "";
  if (!data.length) {
    const empty = document.createElement("li");
    empty.className = "muted empty";
    empty.textContent = state.payload ? "Ninguna fuente coincide con el filtro." : "Sin datos de fuentes.";
    list.appendChild(empty);
    $("list-count").textContent = "";
    return;
  }
  $("list-count").textContent = `${data.length} de ${rows(state.payload).length}`;
  for (const row of data) {
    const li = document.createElement("li");
    li.className = `source-row ${state.selected === row.name ? "is-selected" : ""}`;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "source-button";
    const name = document.createElement("span");
    name.className = "source-name";
    name.textContent = row.name;
    const meta = document.createElement("span");
    meta.className = "source-meta";
    meta.textContent = `antigüedad ${humanAge(row.age_seconds)} · política ${humanThreshold(row.max_age_seconds)}`;
    const pill = document.createElement("span");
    pill.className = `pill verdict verdict-${row.verdict.toLowerCase()}`;
    pill.textContent = LABELS[row.verdict] || row.verdict;
    button.append(name, meta, pill);
    button.addEventListener("click", () => {
      state.selected = row.name;
      renderList(filtered(rows(state.payload)));
      renderDetail(row);
    });
    li.appendChild(button);
    list.appendChild(li);
  }
}

function field(label, value) {
  const wrap = document.createElement("div");
  wrap.className = "field";
  const dt = document.createElement("span");
  dt.className = "field-label";
  dt.textContent = label;
  const dd = document.createElement("span");
  dd.className = "field-value";
  dd.textContent = value === null || value === undefined || value === "" ? "AUSENTE" : String(value);
  wrap.append(dt, dd);
  return wrap;
}

function renderDetail(row) {
  const detail = $("detail");
  detail.textContent = "";
  const title = document.createElement("h2");
  title.textContent = row.name;
  const pill = document.createElement("span");
  pill.className = `pill verdict verdict-${row.verdict.toLowerCase()}`;
  pill.textContent = LABELS[row.verdict] || row.verdict;
  const reason = document.createElement("p");
  reason.className = "muted";
  reason.textContent = row.reason || "Motivo AUSENTE";
  const grid = document.createElement("div");
  grid.className = "detail-grid";
  grid.append(
    field("Estado del proveedor", row.class),
    field("Último dato", humanAge(row.age_seconds)),
    field("Política aplicada", humanThreshold(row.max_age_seconds)),
    field("Último éxito", row.last_success_at),
    field("Payload presente", row.has_payload === true ? "sí" : row.has_payload === false ? "no" : "AUSENTE"),
    field("Proveedor", "AUSENTE (no documentado en esta fuente)"),
    field("Categoría", "AUSENTE (no documentada)"),
    field("Licencia", "AUSENTE (no verificada)"),
    field("Último error", "AUSENTE (no expuesto por la fuente)")
  );
  const note = document.createElement("p");
  note.className = "muted small";
  note.textContent = "Historial e informes: pendiente de la unidad de observabilidad persistente.";
  detail.append(title, pill, reason, grid, note);
}

function render(payload) {
  state.payload = payload;
  $("download-csv").hidden = false;
  $("download-json").hidden = false;
  renderKpis(payload);
  renderList(filtered(rows(payload)));
  if (!state.selected) {
    const detail = $("detail");
    detail.textContent = "";
    const h = document.createElement("h2");
    h.textContent = "Ficha de fuente";
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "Selecciona una fuente para ver su detalle.";
    detail.append(h, p);
  }
}

function showError(error) {
  state.payload = null;
  state.selected = null;
  $("download-csv").hidden = true;
  $("download-json").hidden = true;
  $("error-box").hidden = false;
  $("error-detail").textContent = error && error.message ? ` (${error.message})` : "";
  const list = $("source-list");
  list.textContent = "";
  const li = document.createElement("li");
  li.className = "muted empty";
  li.textContent = "Sin datos: la consulta ha fallado. No se muestran valores de ejemplo.";
  list.appendChild(li);
  $("availability").textContent = "Sin respuesta";
  $("availability").className = "pill pill-bad";
}

async function load() {
  $("error-box").hidden = true;
  try {
    const response = await fetch(ENDPOINT, { headers: { accept: "application/json" } });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (!payload || typeof payload !== "object" || !payload.sources) {
      throw new Error("respuesta sin fuentes");
    }
    render(payload);
  } catch (error) {
    showError(error);
  }
}

for (const verdict of VERDICTS) {
  if (!LABELS[verdict]) LABELS[verdict] = verdict;
}

$("q").addEventListener("input", () => state.payload && renderList(filtered(rows(state.payload))));
$("filter").addEventListener("change", () => state.payload && renderList(filtered(rows(state.payload))));
$("refresh").addEventListener("click", load);
$("retry").addEventListener("click", load);
$("download-csv").addEventListener("click", downloadCsv);
$("download-json").addEventListener("click", downloadJson);
load();
setInterval(load, 60000);
