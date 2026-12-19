"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { buildCsv } = require("./trust-export.js");
const GENERATED_AT = "2026-12-19T14:00:00.000Z";
const csv = (payload) => buildCsv(payload, GENERATED_AT).replace(/^\\uFEFF/, "");

test("CSV reports a fresh source", () => {
  const output = csv({
    availability: "DISPONIBILIDAD_COMPLETA",
    counts: { FRESCO: 1, VENCIDO: 0, SIN_DATOS: 0, DESACTIVADO: 0, SIN_POLITICA: 0, SIN_EDAD: 0 },
    sources: { weather_formigal: { verdict: "FRESCO", status: "ONLINE", class: "LIVE",
      age_seconds: 60, max_age_seconds: 120, last_success_at: "2026-12-19T13:59:00Z",
      reason: "antigüedad dentro de la política" } },
    breaches: [], limits: { does_not_evaluate: ["exactitud de la predicción"] },
    policy: { note: "Política operativa; no es SLA." },
  });
  assert.match(output, /"weather_formigal";"FRESCO";"ONLINE";"60";"120";"2026-12-19T13:59:00Z"/);
  assert.match(output, /"Generado en";"2026-12-19T14:00:00.000Z"/);
});

test("CSV reports a stale source as VENCIDO", () => {
  const output = csv({ availability: "DISPONIBILIDAD_PARCIAL", counts: { VENCIDO: 1 },
    sources: { aramon_snow_report: { verdict: "VENCIDO", status: "DEGRADED", class: "DEGRADED",
      age_seconds: 90000, max_age_seconds: 3600, last_success_at: "2026-12-18T13:00:00Z",
      reason: "antigüedad superior a la política" } }, breaches: [{ source: "aramon_snow_report" }] });
  assert.match(output, /"aramon_snow_report";"VENCIDO";"DEGRADED";"90000";"3600"/);
  assert.match(output, /"Brechas";"1"/);
});

test("CSV marks missing policy and age as AUSENTE, never zero", () => {
  const output = csv({ availability: "DISPONIBILIDAD_PARCIAL", counts: { SIN_POLITICA: 1 },
    sources: { source_without_policy: { verdict: "SIN_POLITICA", status: "ONLINE", class: "LIVE",
      age_seconds: null, max_age_seconds: null, last_success_at: null,
      reason: "sin umbral de frescura declarado" } } });
  assert.match(output, /"source_without_policy";"SIN_POLITICA";"ONLINE";"AUSENTE";"AUSENTE";"AUSENTE"/);
  assert.doesNotMatch(output, /"source_without_policy";"SIN_POLITICA";"ONLINE";"0";"0"/);
});

test("CSV handles an empty payload without invented values", () => {
  const output = csv({ availability: "SIN_FUENTES", counts: {}, sources: {}, breaches: [] });
  assert.match(output, /"Disponibilidad agregada";"SIN_FUENTES"/);
  assert.match(output, /"Fuentes evaluadas";"0"/);
  assert.match(output, /"Recuento FRESCO";"AUSENTE"/);
  assert.match(output, /"fuente";"veredicto";"estado_del_proveedor"/);
  assert.doesNotMatch(output, /100%/);
});
