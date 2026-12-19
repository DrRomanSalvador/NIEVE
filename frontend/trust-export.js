"use strict";

const ABSENT = "AUSENTE";
const VERDICT_KEYS = ["FRESCO", "VENCIDO", "SIN_DATOS", "DESACTIVADO", "SIN_POLITICA", "SIN_EDAD"];

function valueOrAbsent(value) {
  if (value === null || value === undefined || value === "") return ABSENT;
  if (typeof value === "number" && !Number.isFinite(value)) return ABSENT;
  return String(value);
}

function csvCell(value) {
  return `"${String(valueOrAbsent(value)).replace(/"/g, '""')}"`;
}

function buildCsv(payload, generatedAt) {
  const report = payload && typeof payload === "object" ? payload : {};
  const sources = report.sources && typeof report.sources === "object" && !Array.isArray(report.sources) ? report.sources : {};
  const counts = report.counts && typeof report.counts === "object" ? report.counts : {};
  const sourceNames = Object.keys(sources).sort((a, b) => a.localeCompare(b));
  const limitations = report.limits && Array.isArray(report.limits.does_not_evaluate)
    ? report.limits.does_not_evaluate.join(" | ") : ABSENT;
  const breaches = Array.isArray(report.breaches) ? report.breaches.length : ABSENT;
  const lines = [
    ["Informe", "NIEVE Data Intelligence — Fiabilidad de datos"],
    ["Generado en", valueOrAbsent(generatedAt)],
    ["Disponibilidad agregada", valueOrAbsent(report.availability)],
    ["Fuentes evaluadas", String(sourceNames.length)],
    ...VERDICT_KEYS.map((key) => [`Recuento ${key}`, valueOrAbsent(counts[key])]),
    ["Brechas", String(breaches)],
    ["Limitaciones", limitations],
    ["Nota de política (no es SLA)", valueOrAbsent(report.policy && report.policy.note)],
    [],
    ["fuente", "veredicto", "estado_del_proveedor", "antiguedad_segundos",
      "umbral_politica_segundos", "ultimo_exito", "motivo"],
  ];
  for (const name of sourceNames) {
    const source = sources[name] && typeof sources[name] === "object" ? sources[name] : {};
    lines.push([name, source.verdict, source.status || source.class, source.age_seconds,
      source.max_age_seconds, source.last_success_at, source.reason]);
  }
  return "\uFEFF" + lines.map((line) => line.map(csvCell).join(";")).join("\r\n") + "\r\n";
}

if (typeof module !== "undefined" && module.exports) module.exports = { buildCsv };
else globalThis.NieveTrustExport = { buildCsv };
