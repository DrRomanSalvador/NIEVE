(() => {
  const panel = document.querySelector("#metno-forecast-panel");
  if (!panel) return;

  const resortSelect = document.querySelector("#resort");
  const refreshButton = document.querySelector("#metno-forecast-refresh");
  const summary = document.querySelector("#metno-forecast-summary");
  const provenance = document.querySelector("#metno-forecast-provenance");
  const rows = document.querySelector("#metno-forecast-rows");
  let activeController = null;

  const numberText = (value, digits = 1) =>
    typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";

  function addCell(row, value) {
    const cell = document.createElement("td");
    cell.textContent = value == null ? "—" : String(value);
    row.appendChild(cell);
  }

  function render(payload) {
    const resortName = payload.resort === "panticosa" ? "Panticosa" : "Formigal";
    const ageMinutes = typeof payload.age_seconds === "number"
      ? Math.round(payload.age_seconds / 60)
      : null;
    summary.textContent = [
      resortName,
      payload.status || "ESTADO DESCONOCIDO",
      (payload.timeseries_count || payload.points?.length || 0) + " intervalos",
      ageMinutes == null ? "antigüedad no disponible" : "última captura hace " + ageMinutes + " min"
    ].join(" · ");

    provenance.textContent = [
      payload.model_source || "Modelo no identificado",
      payload.model_grid_resolution_km ? "resolución aprox. " + payload.model_grid_resolution_km + " km" : null,
      payload.temporal_resolution || null,
      payload.provider_updated_at ? "actualizado por proveedor " + payload.provider_updated_at : null,
      payload.attribution || null
    ].filter(Boolean).join(" · ");

    const fragment = document.createDocumentFragment();
    for (const point of (payload.points || []).slice(0, 18)) {
      const row = document.createElement("tr");
      const date = point.time
        ? new Date(point.time).toLocaleString("es-ES", {
            timeZone: "Europe/Madrid", day: "2-digit", month: "2-digit",
            hour: "2-digit", minute: "2-digit"
          })
        : "—";
      addCell(row, date);
      addCell(row, point.air_temperature_c == null ? "—" : numberText(point.air_temperature_c) + " °C");
      addCell(row, point.precipitation_amount_mm == null
        ? "—"
        : numberText(point.precipitation_amount_mm) + " mm / " + point.precipitation_period_hours + " h");
      addCell(row, point.wind_speed_ms == null ? "—" : numberText(point.wind_speed_ms) + " m/s");
      addCell(row, point.relative_humidity_pct == null ? "—" : numberText(point.relative_humidity_pct) + " %");
      addCell(row, point.cloud_area_fraction_pct == null ? "—" : numberText(point.cloud_area_fraction_pct) + " %");
      fragment.appendChild(row);
    }
    rows.replaceChildren(fragment);
    if (!payload.points || payload.points.length === 0) {
      const row = document.createElement("tr");
      addCell(row, "Sin intervalos disponibles.");
      rows.replaceChildren(row);
    }
  }

  async function load() {
    if (activeController) activeController.abort();
    activeController = new AbortController();
    const resort = resortSelect?.value === "panticosa" ? "panticosa" : "formigal";
    refreshButton.disabled = true;
    summary.textContent = "Consultando PostgreSQL…";
    try {
      const response = await fetch(
        "/api/weather/metno?resort=" + encodeURIComponent(resort),
        { headers: { Accept: "application/json" }, signal: activeController.signal }
      );
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.detail || "HTTP " + response.status);
      }
      render(payload);
    } catch (error) {
      if (error?.name === "AbortError") return;
      summary.textContent = "Previsión no disponible: " + (error?.message || "error de consulta");
      provenance.textContent = "No se sustituyen datos ausentes por ceros ni por valores sintéticos.";
      rows.replaceChildren();
    } finally {
      refreshButton.disabled = false;
    }
  }

  refreshButton?.addEventListener("click", load);
  resortSelect?.addEventListener("change", load);
  load();
})();
