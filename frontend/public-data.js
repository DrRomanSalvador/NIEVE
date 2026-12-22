(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const API_TIMEOUT_MS = 10000;
  const RESPONSE_CACHE_TTL_MS = 30000;
  const responseCache = new Map();
  const inFlightRequests = new Map();
  async function fetchWithTimeout(input, options = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      return await fetch(input, { ...options, signal: controller.signal });
    } finally {
      window.clearTimeout(timer);
    }
  }
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[ch]);
  const fmt = (value, digits = 1) => {
    if (value === null || value === undefined || value === "") return "—";
    const number = Number(value);
    return Number.isFinite(number)
      ? new Intl.NumberFormat("es-ES", {maximumFractionDigits:digits}).format(number)
      : "—";
  };
  const labelStatus = value => ({
    AVAILABLE:"Disponible", CONSULTING:"Consultando (máx. 10 s)", PARSED:"Procesado", UNAVAILABLE:"No disponible", NO_COVERING_SCENE:"Sin escena que cubra el área",
    NO_VALUES_REPORTED:"Sin valores publicados",
    NO_USABLE_STATION_OBSERVATIONS:"Sin observación utilizable",
    NOT_REPORTED_BY_AEMET_BULLETIN:"No publicado por este boletín",
    STALE:"Desactualizado",
    REVIEW_REQUIRED:"Revisión necesaria"
  }[value] || value || "Sin estado");
  const card = (title, status, body, extra) =>
    '<section class="public-data-card"><div class="public-data-card-head"><h3>' +
    esc(title) + '</h3><span class="public-data-status">' + esc(labelStatus(status)) +
    '</span></div><div class="public-data-card-body">' + body +
    '</div>' + (extra ? '<p class="public-data-note">' + extra + '</p>' : '') + '</section>';
  async function getJson(url) {
    const now = Date.now();
    const cached = responseCache.get(url);
    if (cached && now - cached.savedAt < RESPONSE_CACHE_TTL_MS) return cached.value;
    if (inFlightRequests.has(url)) return inFlightRequests.get(url);
    const request = (async () => {
      // Keep the timeout active through response-body consumption and JSON parsing.
      const controller = new AbortController();
      const timer = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
      try {
        const response = await fetch(url, {
          cache: "no-store",
          headers: { "Accept": "application/json" },
          signal: controller.signal
        });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const body = await response.text();
        let value;
        try {
          value = JSON.parse(body);
        } catch (_) {
          throw new Error("Respuesta JSON no válida");
        }
        responseCache.set(url, {savedAt:Date.now(), value});
        if (responseCache.size > 64) {
          const oldestKey = responseCache.keys().next().value;
          responseCache.delete(oldestKey);
        }
        return value;
      } catch (error) {
        if (error && error.name === "AbortError") {
          throw new Error("Timeout tras " + (API_TIMEOUT_MS / 1000) + " s");
        }
        throw error;
      } finally {
        window.clearTimeout(timer);
        inFlightRequests.delete(url);
      }
    })();
    inFlightRequests.set(url, request);
    return request;
  }
  function renderCatalog(data) {
    if (!data) return card("Fuentes públicas registradas", "UNAVAILABLE", "<p>El registro de fuentes no está disponible.</p>");
    const sources = Array.isArray(data.sources) ? data.sources : [];
    const counts = Object.entries(data.status_counts || {}).map(([key,value]) =>
      '<span>' + esc(key) + ': <strong>' + fmt(value,0) + '</strong></span>').join(" · ");
    const clms = sources.find(item => item.id === "COPERNICUS_CLMS_HR_WSI");
    const cnig = sources.find(item => item.id === "CNIG_MDT05");
    const sentinel2 = sources.find(item => item.id === "EARTH_SEARCH_SENTINEL2_C1_L2A");
    const mitecoErhin = sources.find(item => item.id === "MITECO_ERHIN_GIS");
    const mitecoReports = sources.find(item => item.id === "MITECO_ERHIN_EBRO_BHS");
    const mitecoVafn = sources.find(item => item.id === "MITECO_ERHIN_VAFN_PYRENEES_1987_2021");
    const mitecoOldArchive = sources.find(item => item.id === "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014");
    const mitecoBook = sources.find(item => item.id === "MITECO_ERHIN_BOOK_1984_2008");
    const mitecoReport2010 = sources.find(item => item.id === "MITECO_ERHIN_REPORT_2010_03_31");
    const products = Array.isArray(clms?.products) ? clms.products : [];
    const productRows = products.map(item =>
      '<tr><td>' + esc(item.id) + '</td><td>' + fmt(item.resolution_m,0) +
      ' m</td><td>' + esc(item.temporal_extent) + '</td></tr>').join("");
    const body = '<p><strong>' + fmt(data.total_sources,0) +
      '</strong> fuentes en catálogo. Estados: ' + (counts || "sin recuento") + '.</p>' +
      '<p>CLMS: ' + products.length + ' productos catalogados. La descarga de sus productos HR-WSI requiere credenciales; no se presenta como descarga ejecutada.</p>' +
      '<p>Sentinel-2 COG: ' + esc(sentinel2?.status || "no registrado") + '. Consulta puntual de escena pública disponible; licencia comercial aún en revisión por discrepancia en metadata STAC.</p>' +
      '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Producto CLMS</th><th>Resolución</th><th>Periodo</th></tr></thead><tbody>' + productRows + '</tbody></table></div>' +
      '<p>CNIG MDT05: cobertura ' + esc(cnig?.wcs?.coverage_id || "no verificada") +
      ', 5 m, EPSG:25830. WCS bajo demanda; no se ha descargado ningún ráster en esta carga.</p>' +
      '<p>MITECO ERHIN: ' + esc(mitecoErhin?.coverage || "cartografía oficial de pértigas, telenivómetros y subcuencas") +
      '. Actualización cartográfica: 02/03/2022; WMS consultable desde el mapa. No es una medición en tiempo real.</p>' +
      '<p>Descargas oficiales MITECO (SHP/GML, ETRS89, escala 1:25.000): ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=pertigas_peninsula_etrs89.zip" target="_blank" rel="noopener noreferrer">Pértigas SHP</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-pertigas_erhin.zip" target="_blank" rel="noopener noreferrer">Pértigas GML</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=telenivometros_etrs89.zip" target="_blank" rel="noopener noreferrer">Telenivómetros SHP</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-telenivometros_erhin.zip" target="_blank" rel="noopener noreferrer">Telenivómetros GML</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=subcuencas_nivales_etrs89.zip" target="_blank" rel="noopener noreferrer">Subcuencas SHP</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-subcuencasnivales.zip" target="_blank" rel="noopener noreferrer">Subcuencas GML</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=glaciares_etrs89.zip" target="_blank" rel="noopener noreferrer">Glaciares SHP</a> · ' +
      '<a href="https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-glaciares_erhih.zip" target="_blank" rel="noopener noreferrer">Glaciares GML</a>.</p>' +
      '<p>Archivo semanal MITECO / ERHIN: ' + esc(mitecoReports?.coverage || "resúmenes ASTER de varias temporadas") +
      '. Datos históricos modelados, no espesores por pista.</p>' +
      '<p>Serie histórica VAFN Pirineos 1987–2021: ' + esc(mitecoVafn?.coverage || "gráfico oficial agregado de campañas ERHIN") +
      '. Solo gráfico PDF; no se han inventado ni digitalizado valores numéricos. <a href="https://www.miteco.gob.es/content/dam/miteco/es/agua/publicaciones/vafn-pirineos-serie-1987-2021_tcm30-540622.pdf" target="_blank" rel="noopener noreferrer">Abrir serie oficial</a>.</p>' +
      '<p>Archivo semanal ERHIN 2011–2014: ' + esc(mitecoOldArchive?.access || "portal de publicaciones oficial; ficheros pendientes de resolución") +
      '. <a href="https://www.miteco.gob.es/es/agua/publicaciones/erhin_publicaciones_documentacion.html" target="_blank" rel="noopener noreferrer">Catálogo oficial de publicaciones</a>.</p>' +
      '<p>Compendio técnico ERHIN 1984–2008: ' + esc(mitecoBook?.coverage || "campañas de campo, metodología ASTER y estudios nivales/glaciares") +
      '. <a href="https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/Libro%20ERHIN_tcm30-215000.pdf" target="_blank" rel="noopener noreferrer">Abrir libro histórico</a>.</p>' +
      '<p>Informe ASTER 31/03/2010: ' + esc(mitecoReport2010?.coverage || "estimación de recursos nivales por cuenca") +
      '. <a href="https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/Informe_de_recursos_nivales_totales_31-03-2010_tcm30-215194.pdf" target="_blank" rel="noopener noreferrer">Abrir informe</a>. Los valores gráficos no están digitalizados.</p>' +
      '<p>' + esc(data.notice || "") + '</p>';
    return card("Fuentes públicas registradas", "AVAILABLE", body,
      "El acceso público no acredita por sí solo licencia comercial, cobertura completa ni idoneidad científica.");
  }

  function renderLiveAramon(data) {
    if (!data) return card("LIVE-ARAMON · Formigal + Panticosa", "UNAVAILABLE", "<p>No se pudo consultar el estado del piloto.</p>");
    const resorts = data.resorts || {};
    const lines = Object.entries(resorts).map(([key, item]) => {
      const snow = item.snowfall_24h || {};
      const depth = item.snow_depth || {};
      const weather = item.weather_current || {};
      const weatherText = ["AVAILABLE","STALE"].includes(weather.status)
        ? esc(weather.station_name || weather.station_id || "Estación AEMET") + " (" + fmt(weather.elevation_m,0) + " m) · " + fmt(weather.temperature_c,1) + " °C · viento " + fmt(weather.wind?.speed_kmh,0) +
          " km/h · racha " + fmt(weather.gust?.speed_kmh,0) + " km/h · precip. " +
          fmt(weather.precipitation_mm,1) + " mm · humedad " + fmt(weather.relative_humidity_pct,0) +
          " % · presión local " + fmt(weather.pressure_hpa,1) + " hPa (" + fmt(weather.elevation_m,0) +
          " m) · obs. " + esc(weather.observed_at || "sin fecha") + (weather.status === "STALE" ? " · DESACTUALIZADO" : "")
        : "Sin observación meteorológica utilizable";
      const snowText = "No publicado por el boletín AEMET de espesor total";
      const depthText = ["AVAILABLE","STALE"].includes(depth.status)
        ? fmt(depth.value_cm,1) + " cm · lectura " + esc(depth.valid_at || "fecha no indicada") +
          (depth.status === "STALE" ? " · DESACTUALIZADO" : "") + " · estación puntual, no pista"
        : "Sin lectura utilizable (" + esc(labelStatus(depth.status)) + ")";
      const history = item.history_7d || {};
      const historyRows = Array.isArray(history.observations) ? history.observations : [];
      const historyText = historyRows.length
        ? historyRows.map(day => esc(day.date) + ": Tmax " + fmt(day.tmax_c,1) + " °C · Tmin " + fmt(day.tmin_c,1) + " °C · precip. " + fmt(day.precipitation_00_24_mm,1) + " mm").join(" | ")
        : "Sin resumen diario AEMET utilizable";
      return '<div class="public-data-station"><strong>' + esc(key === "formigal" ? "Formigal" : "Panticosa") + '</strong>' +
        '<ul><li>Meteorología AEMET: ' + weatherText + '</li>' +
        '<li>Pistas: ' + esc(item.pistes?.status || "Sin datos") + '</li>' +
        '<li>Remontes: ' + esc(item.lifts?.status || "Sin datos") + '</li>' +
        '<li>Nieve nueva AEMET (24 h): ' + snowText + '</li>' +
        '<li>Espesor total AEMET: ' + depthText + '</li>' +
        '<li>Previsión horaria: ' + esc(item.hourly_forecast?.status || "Sin datos") + '</li>' +
        '<li>Histórico diario AEMET (hasta 7 días): ' + esc(history.status || "Sin datos") + ' · ' + historyText + '</li></ul>' +
        '<p>' + (weather.source_url ? '<a href="' + esc(weather.source_url) + '" target="_blank" rel="noopener noreferrer">Estación AEMET</a> · ' : '') + '<a href="' + esc(item.official_part?.url || "https://www.aramon.com/formigal-panticosa") + '" target="_blank" rel="noopener noreferrer">Parte oficial Aramón</a> · ' +
        '<a href="' + esc(item.webcams?.url || "https://www.aramon.com/formigal-panticosa") + '" target="_blank" rel="noopener noreferrer">Webcams oficiales</a></p></div>';
    }).join("");
    const forecast = resorts.formigal?.daily_mountain_forecast?.shared_regional_payload || {};
    const days = Array.isArray(forecast.days) ? forecast.days : [];
    const forecastRows = days.map(day =>
      '<li><strong>' + esc(day.validity || "Validez no indicada") + '</strong><br>' +
      esc(day.summary || "Sin detalle de previsión") + '</li>').join("");
    const payload = '<p>Estado del producto: ' + esc(data.status || "Sin estado") + '.</p>' +
      lines +
      '<h4>Predicción regional AEMET · Pirineo Aragonés · ' + esc(forecast.status || "Sin estado") + '</h4>' +
      (forecast.fetched_at ? '<p>Última captura: ' + esc(forecast.fetched_at) + (forecast.status === "STALE" ? ' · DESACTUALIZADO' : '') + '</p>' : '') +
      (forecastRows ? '<ol>' + forecastRows + '</ol>' : '<p>Previsión diaria aún no disponible en el almacén.</p>') +
      '<p>Alertas oficiales AEMET: ' + esc(data.alerts?.status || "Sin datos") +
      ' · avisos activos para Pirineo oscense: ' + fmt(data.alerts?.active_count,0) + '</p>' +
      '<ul>' + (Array.isArray(data.alerts?.items) ? data.alerts.items.map(item =>
        '<li><strong>' + esc(item.event || item.title || "Aviso oficial") + '</strong> · ' +
        esc(item.severity || "Severidad no publicada") + ' · ' + esc(item.expires || "caducidad no indicada") +
        (item.url ? ' · <a href="' + esc(item.url) + '" target="_blank" rel="noopener noreferrer">AEMET</a>' : '') + '</li>'
      ).join("") : "") + '</ul>' +
      '<p>Email: ' + esc(data.alerts?.email || "NO_CONFIGURADO") + ' · PDF: ' + esc(data.exports?.pdf || "Sin datos") + '</p>' +
      '<p><a href="/api/pilot/live-aramon.csv">Descargar CSV de estado y procedencia</a> · <a href="/api/pilot/live-aramon.pdf">Descargar informe PDF</a></p>';
    return card("LIVE-ARAMON · Formigal + Panticosa", data.status, payload,
      'AEMET: fuente comercialmente reutilizable con atribución. Parte, pistas, remontes y webcams Aramón permanecen como enlaces: los derechos de ingesta comercial no están acreditados. La previsión AEMET es regional y diaria, no horaria ni por pista. <a href="https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=3" target="_blank" rel="noopener noreferrer">Predicción AEMET</a> · <a href="https://www.aemet.es/es/nota_legal" target="_blank" rel="noopener noreferrer">Nota legal AEMET</a>.');
  }

  function renderAemet(data) {
    if (!data) return card("AEMET · estaciones nivológicas", "UNAVAILABLE", "<p>No se pudo consultar el boletín público.</p>");
    const rows = Array.isArray(data.observations) ? data.observations : [];
    const body = rows.length ? '<ul>' + rows.map(item =>
      '<li><strong>' + esc(item.station_name) + '</strong> (' + fmt(item.elevation_m,0) +
      ' m): ' + fmt(item.value_cm,1) + ' cm · ' + esc(item.valid_at || "fecha no indicada") + '</li>'
    ).join("") + '</ul>' : "<p>No hay valores utilizables para Sarrios o Petrosos. La ausencia no se convierte en 0 cm.</p>";
    return card("AEMET · espesor total del manto nivoso", data.status, body,
      'El valor publicado es el espesor total del manto en el punto de observación; no es nieve reciente de 24 h ni representa el espesor de las pistas. <a href="https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2" target="_blank" rel="noopener noreferrer">Boletín oficial AEMET</a>.');
  }
  function renderSaih(data) {
    if (!data) return card("SAIH Ebro · telenivómetros", "UNAVAILABLE", "<p>No se pudo consultar la red.</p>");
    const stations = Array.isArray(data.stations) ? data.stations : [];
    const names = {snow_depth:"Espesor",snow_water_equivalent:"Equivalente en agua",air_temperature:"Temperatura",atmospheric_pressure:"Presión"};
    const body = stations.map(station => {
      const observations = Array.isArray(station.observations) ? station.observations : [];
      const rows = observations.map(item =>
        '<li>' + esc(names[item.variable] || item.variable) + ': ' +
        (item.value === null || item.value === undefined ? "Sin valor publicado" : fmt(item.value,2) + " " + esc(item.unit)) +
        ' · ' + esc(item.valid_at_local || "fecha no indicada") + '</li>').join("");
      const history = Array.isArray(station.historical_statistics) ? station.historical_statistics : [];
      const periodNames = {CURRENT_MONTH:"Mes actual",PREVIOUS_MONTH:"Mes anterior",PREVIOUS_YEAR:"Año anterior"};
      const historyRows = history.map(item =>
        '<tr><td>' + esc(periodNames[item.period] || item.period) + '</td><td>' +
        esc(names[item.variable] || item.variable) + '</td><td>' + fmt(item.minimum,2) +
        '</td><td>' + fmt(item.mean,2) + '</td><td>' + fmt(item.maximum,2) +
        '</td><td>' + fmt(item.accumulated,2) + '</td></tr>').join("");
      const historyTable = historyRows ? '<details><summary>Estadísticos históricos SAIH (' +
        history.length + ')</summary><div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Periodo</th><th>Variable</th><th>Mín.</th><th>Media</th><th>Máx.</th><th>Acum.</th></tr></thead><tbody>' +
        historyRows + '</tbody></table></div></details>' : "";
      return '<div class="public-data-station"><strong>' + esc(station.station_name) +
        '</strong> <span class="public-data-status">' + esc(labelStatus(station.status)) +
        '</span><ul>' + (rows || "<li>Sin valores actuales publicados</li>") + '</ul>' +
        historyTable + '</div>';
    }).join("");
    return card("SAIH Ebro · Canal Roya y Bachimaña", data.status, body || "<p>Sin estaciones disponibles.</p>",
      'Observaciones puntuales y estadísticos históricos del portal; no valores por pista. <a href="https://www.saihebro.com/datos/graficas" target="_blank" rel="noopener noreferrer">Portal SAIH Ebro</a>. Las coordenadas conservan el CRS publicado sin transformación.');
  }
  function renderErhin(data) {
    if (!data) return card("ERHIN · campañas de campo", "UNAVAILABLE", "<p>Dataset histórico no disponible.</p>");
    const campaigns = Array.isArray(data.campaigns) ? data.campaigns : [];
    const latest = campaigns[campaigns.length - 1];
    const rows = Array.isArray(latest?.observations) ? latest.observations : [];
    const tableRows = rows.map(item => {
      const depth = item.snow_depth_cm === null || item.snow_depth_cm === undefined
        ? "Sin lectura (" + esc(item.observation_status) + ")"
        : fmt(item.snow_depth_cm,0) + " cm";
      const flags = [item.source_note, item.quality_flag, item.source_conflict ? "conflicto entre informes" : ""].filter(Boolean).join(" · ");
      return '<tr><td>' + esc(item.station_name) + '</td><td>' + fmt(item.elevation_m,0) +
        ' m</td><td>' + esc(depth) + '</td><td>' + esc(flags || item.basin) + '</td></tr>';
    }).join("");
    const summaries = (data.basin_summaries || []).map(item =>
      '<li>' + esc(item.measured_at) + ' · ' + esc(item.basin) + ': VAFN modelado ' +
      fmt(item.vafn_hm3,1) + ' hm³; nieve ' + fmt(item.snow_covered_area_km2,1) +
      ' km² (' + fmt(item.snow_covered_percent,1) + '%).</li>').join("");
    const body = '<p>Campañas: ' + campaigns.map(item=>esc(item.measured_at)).join(" y ") +
      ' · 22 puntos de los subámbitos Aragón en Yesa y Gállego en Búbal.</p>' +
      '<p><strong>Última campaña del archivo:</strong> ' + esc(latest?.measured_at || "—") + '</p>' +
      '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Estación de campo</th><th>Cota</th><th>Espesor</th><th>Nota / procedencia</th></tr></thead><tbody>' + tableRows + '</tbody></table></div>' +
      '<p><strong>Resumen de cuenca (modelado):</strong></p><ul>' + summaries + '</ul>';
    return card("ERHIN · mediciones históricas", "AVAILABLE", body,
      "Datos provisionales sujetos a revisión. -10 = no leído, no cero. VAFN es salida modelada ASTER, no medición directa de espesor ni SWE por pista.");
  }
  function renderNationalVafn(data) {
    if (!data) return card("ERHIN · VAFN nacional histórico", "UNAVAILABLE", "<p>Tabla histórica no disponible.</p>");
    const snapshots = Array.isArray(data.snapshots) ? data.snapshots : [];
    const rows = snapshots.map(item =>
      '<tr><td>' + esc(item.report_date) + '</td><td>' + fmt(item.vafn_hm3,1) +
      ' hm³</td><td>' + fmt(item.modelled_surface_km2,1) + ' km²</td><td>' +
      fmt(item.contributions_hm3,1) + ' hm³</td></tr>').join("");
    const body = '<p>Tabla histórica oficial: página ' + fmt(data.source_page,0) +
      ' · ' + fmt(snapshots.length,0) + ' cortes temporales.</p>' +
      '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Fecha</th><th>VAFN</th><th>Superficie modelizada</th><th>Aportaciones</th></tr></thead><tbody>' +
      rows + '</tbody></table></div>' +
      '<p>' + esc(data.notice || "") + '</p>';
    return card("ERHIN · VAFN nacional histórico", data.status, body,
      "Agregado nacional de cuatro sistemas montañosos; no es una serie exclusiva del Pirineo ni puede asignarse al Gállego o a pistas.");
  }
  function renderAramon(data) {
    if (!data) return card("Aramón · parte histórico", "UNAVAILABLE", "<p>No se pudo descargar el PDF público.</p>");
    const rows = Array.isArray(data.sectors) ? data.sectors : [];
    const tableRows = rows.map(item =>
      '<tr><td>' + esc(item.sector) + '</td><td>' + fmt(item.snow_depth_min_cm,0) +
      '–' + fmt(item.snow_depth_max_cm,0) + ' cm</td><td>' + esc(item.snow_quality) + '</td></tr>').join("");
    const weatherRows = (data.weather_by_elevation || []).map(item =>
      '<tr><td>' + fmt(item.elevation_m,0) + ' m</td><td>' +
      (item.temperature_c == null ? '—' : fmt(item.temperature_c,1) + ' °C') + '</td><td>' +
      (item.wind_speed_kmh == null ? '—' : fmt(item.wind_speed_kmh,1) + ' km/h') + '</td></tr>').join("");
    const statusRows = items => (items || []).map(item =>
      '<tr><td>' + esc(item.name) + '</td><td>' + esc(item.status_code) + '</td></tr>').join("");
    const liftRows = statusRows(data.lifts);
    const pisteRows = statusRows(data.pistes);
    const body = data.status === "PARSED"
      ? '<p>Parte del ' + esc(data.report_at_local || "fecha no indicada") + ' · visibilidad: ' +
        esc(data.visibility_reported || "no indicada") + '.</p>' +
        '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Sector</th><th>Espesor</th><th>Calidad</th></tr></thead><tbody>' + tableRows + '</tbody></table></div>' +
        (weatherRows ? '<p>Meteorología reportada por cota</p><div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Cota</th><th>Temperatura</th><th>Viento</th></tr></thead><tbody>' + weatherRows + '</tbody></table></div>' : '') +
        '<p>Remontes abiertos: ' + fmt(data.operational_summary?.open_lifts,0) +
        ' · Pistas principales: ' + fmt(data.operational_summary?.open_main_pistes,0) +
        ' · Riesgo de aludes reportado: ' + fmt(data.operational_summary?.avalanche_risk_level,0) + '.</p>' +
        (liftRows ? '<p>Estado histórico de remontes</p><div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Remonte</th><th>Estado</th></tr></thead><tbody>' + liftRows + '</tbody></table></div>' : '') +
        (pisteRows ? '<p>Estado histórico de pistas</p><div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Pista</th><th>Estado</th></tr></thead><tbody>' + pisteRows + '</tbody></table></div>' : '')
      : "<p>El PDF no pudo descargarse o la extracción no superó los controles. No se muestran valores inferidos.</p>";
    return card("Aramón · parte histórico Formigal-Panticosa", data.status, body,
      "Un único parte histórico fechado 26-12-2015; el propio PDF se identifica como interno. Derechos de reutilización comercial no establecidos. No representa estado actual.");
  }
  function renderIcearagon(data) {
    if (!data) return card("ICEARAGON · GIS oficial", "UNAVAILABLE", "<p>No se pudo consultar el WFS.</p>");
    const features = Array.isArray(data.features) ? data.features : [];
    const body = '<p>Elementos recibidos: <strong>' + fmt(data.features_count ?? features.length,0) + '</strong>.</p>' +
      '<p>Tipo: ' + esc(data.feature_type || "no descubierto") + ' · CRS: ' + esc(data.source_crs || "no declarado") + '.</p>' +
      '<p>' + esc(data.notice || "No se ha verificado el contenido del servicio.") + '</p>';
    return card("ICEARAGON · inventario oficial de estaciones", data.status, body,
      "Inventario de estaciones de esquí, no geometría individual de pistas/remontes. Reutilización comercial pendiente de confirmar.");
  }

  function renderIcearagonServices(data) {
    if (!data) return card("ICEARAGON · MDT, LiDAR y ortofoto", "UNAVAILABLE", "<p>No se pudo consultar WCS/WMS/ATOM.</p>");
    const services = data.services || {};
    const wcs = services.wcs_terrain || {};
    const current = services.wms_orthophoto_current || {};
    const historical = services.wms_orthophoto_historical || {};
    const atom = services.atom_download_catalogue || {};
    const coverageNames = (wcs.coverages || []).map(item => item.label || item.name).filter(Boolean);
    const atomTitles = (atom.entries || []).map(item => item.title).filter(Boolean);
    const body = '<p>WCS: ' + fmt(wcs.count,0) + ' coberturas · WMS actual: ' +
      fmt(current.count,0) + ' capas · WMS histórico: ' + fmt(historical.count,0) +
      ' capas · ATOM: ' + fmt(atom.count,0) + ' entradas.</p>' +
      '<p>Estado de descarga de productos: ' + esc(data.download_status || "no declarado") + '.</p>' +
      (coverageNames.length ? '<p>WCS: ' + esc(coverageNames.join(" · ")) + '.</p>' : '') +
      (atomTitles.length ? '<p>Descargas catalogadas: ' + esc(atomTitles.slice(0,8).join(" · ")) + '.</p>' : '') +
      '<p>' + esc(data.notice || "Descubrimiento de catálogo; no se ha descargado ningún ráster ni fichero LAS/LAZ.") + '</p>';
    return card("ICEARAGON · MDT, LiDAR y ortofoto", data.status, body,
      "Catálogo oficial WCS/WMS/ATOM. Los datos de terreno no representan la superficie de nieve.");
  }
  function renderOfficialAlerts(data) {
    if (!data) return card("AEMET · avisos oficiales Pirineo oscense", "UNAVAILABLE", "<p>No se pudo consultar el feed CAP oficial.</p>");
    const items = Array.isArray(data.alerts) ? data.alerts : [];
    const rows = items.map(item =>
      '<li><strong>' + esc(item.event || item.headline || "Aviso oficial") + '</strong> · ' +
      esc(item.severity || "Severidad no publicada") + ' · ' +
      esc((item.areas || []).join(", ") || "Área no indicada") + ' · ' +
      esc(item.expires || "Caducidad no indicada") +
      (item.url ? ' · <a href="' + esc(item.url) + '" target="_blank" rel="noopener noreferrer">Mensaje CAP</a>' : '') +
      '</li>'
    ).join("");
    const body = '<p>Avisos activos: <strong>' + fmt(data.active_count,0) + '</strong> · mensajes procesados: ' +
      fmt(data.messages_seen,0) + ' · consulta: ' + esc(data.fetched_at || "sin fecha") + '.</p>' +
      (rows ? '<ul>' + rows + '</ul>' : '<p>No hay mensajes CAP regionales activos procesados. Si el estado es UNAVAILABLE, no equivale a ausencia de riesgo.</p>') +
      (data.feed_url ? '<p><a href="' + esc(data.feed_url) + '" target="_blank" rel="noopener noreferrer">Feed Atom AEMET</a></p>' : '') +
      (data.index_url ? '<p><a href="' + esc(data.index_url) + '" target="_blank" rel="noopener noreferrer">Índice oficial de avisos de Aragón</a></p>' : '');
    return card("AEMET · avisos oficiales Pirineo oscense", data.status, body,
      "Avisos meteorológicos regionales CAP 1.2. No sustituyen la evaluación de aludes ni el estado operativo de cada pista.");
  }

  function renderRuntimeSources(ingestion, clms, erhin) {
    const sources = ingestion && ingestion.sources && typeof ingestion.sources === "object" ? ingestion.sources : {};
    const sourceCard = (title, entry, fallback, note) => {
      const status = entry && entry.status ? entry.status : fallback;
      const detail = entry && (entry.detail || entry.error_type)
        ? "<p>" + esc(entry.detail || ("Error: " + entry.error_type)) + "</p>" : "";
      const last = entry && (entry.last_success_at || entry.fetched_at)
        ? "<p>Última consulta correcta: " + esc(entry.last_success_at || entry.fetched_at) + "</p>" : "";
      return card(title, status, detail + last + "<p>" + esc(note) + "</p>");
    };
    const aemet = sources.aemet_bpa || sources.aemet_stations || sources.aemet;
    const saih = sources.saih_ebro;
    const sentinel2 = sources["sentinel-2-l2a"];
    const erhinStatus = erhin ? "LOCAL_HISTORICAL" : "UNAVAILABLE";
    return [
      sourceCard("AEMET · BPA y estaciones", aemet, ingestion?.aemet_api_key_configured ? "NOT_RUN" : "UNCONFIGURED",
        "Consulta AEMET; descarga no implica datos normalizados o validados para predicción."),
      sourceCard("SAIH Ebro", saih, ingestion?.saih_feed_configured ? "NOT_RUN" : "UNCONFIGURED",
        "Sin feed configurado no se declara una observación activa."),
      sourceCard("ERHIN · campañas históricas", erhin ? {status: erhinStatus, detail: "Dataset histórico local; no es una conexión en directo."} : null,
        erhinStatus, "Datos históricos; no se etiquetan como LIVE."),
      sourceCard("Copernicus · Sentinel-2 L2A", sentinel2, "NOT_RUN",
        "Descubrimiento de escenas; no equivale a una capa satelital descargada o procesada."),
      sourceCard("Copernicus · CLMS", clms, "NOT_RUN",
        "Estado del adaptador de descarga ráster y credenciales; catálogo no equivale a ráster persistido.")
    ].join("");
  }
  async function load() {
    const button = $("#public-data-refresh");
    const summary = $("#public-source-summary");
    const host = $("#public-data-cards");
    if (!host) return;
    if (button) button.disabled = true;
    const urls = [
      "/api/v1/sources/public",
      "/api/v1/observations/aemet/mountain",
      "/api/v1/observations/saih/telenivometers",
      "/api/v1/observations/erhin/field-campaigns",
      "/api/v1/observations/erhin/national-vafn",
      "/api/v1/observations/aramon/public-history/2015-12-26",
      "/api/v1/geospatial/icearagon/ski-stations",
      "/api/pilot/live-aramon",
      "/api/v1/alerts/official",
      "/api/ingestion/status",
      "/api/ingestion/clms-raster/status"
    ];
    const slots = [
      "catalog", "aemet", "saih", "erhin", "national-vafn",
      "aramon-history", "icearagon", "live-aramon", "official-alerts", "runtime-sources"
    ];
    const titles = [
      "Catálogo de fuentes", "AEMET · BPA y estaciones", "SAIH Ebro",
      "ERHIN · campañas históricas", "VAFN nacional", "Histórico Aramón",
      "Geoportal ICEARAGON", "LIVE Aramón · Formigal + Panticosa",
      "AEMET · avisos oficiales Pirineo oscense", "Estado de ingestión y CLMS"
    ];
    host.innerHTML = slots.map((slot, index) =>
      '<div data-source-slot="' + slot + '">' +
      card(titles[index], "CONSULTING", "<p>Consulta en curso; los resultados aparecerán individualmente al llegar.</p>") +
      '</div>'
    ).join("");
    const renderSlot = (index, value) => {
      const slot = host.querySelector('[data-source-slot="' + slots[index] + '"]');
      if (!slot) return;
      const renderers = [
        renderCatalog, renderAemet, renderSaih, renderErhin,
        renderNationalVafn, renderAramon, renderIcearagon, renderLiveAramon,
        renderOfficialAlerts
      ];
      if (index < renderers.length) {
        slot.innerHTML = renderers[index](value);
      } else if (results[9] && results[10]) {
        slot.innerHTML = renderRuntimeSources(
          results[9].status === "fulfilled" ? results[9].value : null,
          results[10].status === "fulfilled" ? results[10].value : null,
          results[3]?.status === "fulfilled" ? results[3].value : null
        );
      }
    };
    const results = new Array(urls.length);
    let completed = 0;
    const updateProgress = () => {
      if (!summary) return;
      const failed = results.filter(item => item && item.status === "rejected").length;
      summary.textContent = "Fuentes consultadas: " + completed + "/" + urls.length +
        ". Fallidas: " + failed + ". Pendientes: " + (urls.length - completed) +
        ". Timeout máximo por petición: 10 s.";
    };
    updateProgress();
    await Promise.all(urls.map((url, index) =>
      getJson(url).then(value => {
        results[index] = {status:"fulfilled", value};
        renderSlot(index, value);
        if (index === 9 || index === 10) renderSlot(9, null);
      }).catch(reason => {
        results[index] = {status:"rejected", reason};
        const targetIndex = index >= 9 ? 9 : index;
        const slot = host.querySelector('[data-source-slot="' + slots[targetIndex] + '"]');
        if (slot) slot.innerHTML = card(titles[targetIndex], "UNAVAILABLE",
          "<p>" + esc(String(reason.message || reason)) + "</p>");
        if (index === 9 || index === 10) renderSlot(9, null);
      }).finally(() => {
        completed += 1;
        updateProgress();
      })
    ));
    const values = results.map(item => item && item.status === "fulfilled" ? item.value : null);
    const [catalog,aemet,saih,erhin,nationalVafn,aramon,ice,liveAramon,alerts,ingestion,clms] = values;
    if (summary) {
      const failed = results.filter(item => item.status === "rejected").length;
      const catalogCount = Number(catalog?.total_sources);
      const catalogLabel = Number.isFinite(catalogCount) && catalogCount >= 0
        ? fmt(catalogCount, 0) + " fuentes en catálogo. "
        : "";
      summary.textContent = catalogLabel + "Fuentes consultadas: " + completed + "/" + urls.length +
        ". Fallidas: " + failed + ". Última consulta: " + new Date().toLocaleString("es-ES") + ".";
    }
    if (button) button.disabled = false;
  }
  function safeMitecoUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" &&
        ["www.miteco.gob.es","miteco.gob.es","gis.miteco.gob.es","origin.miteco.gob.es"].includes(url.hostname)
        ? url.href : null;
    } catch (_) { return null; }
  }
  function safeMapaUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && ["www.mapa.gob.es","mapa.gob.es"].includes(url.hostname) ? url.href : null;
    } catch (_) { return null; }
  }
  async function discoverAemetStations() {
    const button = $("#aemet-open-data-discover");
    const host = $("#aemet-open-data-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando inventario oficial AEMET…";
    try {
      const data = await getJson("/api/v1/observations/aemet/stations");
      const stations = Array.isArray(data.stations) ? data.stations : [];
      const matches = stations.filter(item => {
        const name = String(item.name || "").toLowerCase();
        return name.includes("formigal") || name.includes("sarrios") ||
          name.includes("panticosa") || name.includes("petrosos");
      });
      const rows = matches.map(item =>
        '<tr><td>' + esc(item.station_id || "ID no publicado") + '</td><td>' +
        esc(item.name || "Nombre no publicado") + '</td><td>' +
        fmt(item.elevation_m,0) + ' m</td><td>' + esc(item.province || "—") + '</td></tr>').join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Coincidencias exactas de nombre: ' +
        fmt(matches.length,0) + '.</p>' +
        (rows ? '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>ID AEMET</th><th>Estación</th><th>Cota</th><th>Provincia</th></tr></thead><tbody>' + rows + '</tbody></table></div>' :
          '<p>' + esc(data.notice || "No hay coincidencia exacta con Formigal-Sarrios o Panticosa-Petrosos. No se infieren identificadores.") + '</p>') +
        '<p class="public-data-note">El inventario identifica estaciones climatológicas. La serie diaria posterior es meteorología/climatología, no espesor de nieve.</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el inventario AEMET: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function discoverMapaArchive() {
    const button = $("#mapa-archive-discover");
    const host = $("#mapa-archive-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Comprobando robots.txt y descubriendo informes Ebro…";
    try {
      const data = await getJson("/api/v1/sources/mapa/nieve-archive?max_pages=60&resolve_pdf=true");
      const articles = Array.isArray(data.articles) ? data.articles : [];
      const items = articles.map(item => {
        const articleUrl = safeMapaUrl(item.article_url);
        const pdfUrl = safeMapaUrl(item.pdf_url);
        const articleLink = articleUrl ? '<a href="' + esc(articleUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(item.title) + '</a>' : esc(item.title);
        const pdfLink = pdfUrl ? ' · <a href="' + esc(pdfUrl) + '" target="_blank" rel="noopener noreferrer">PDF</a>' : ' · PDF no resuelto';
        return '<li>' + esc(item.report_date || "Fecha no extraída") + ' · ' + esc(item.report_type) + ' · ' + articleLink + pdfLink + '</li>';
      }).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Páginas: ' +
        fmt(data.pages_scanned,0) + ' · Informes Ebro: ' + fmt(data.articles_found,0) +
        ' · PDFs descargados: 0.</p>' + (items ? '<ol>' + items + '</ol>' : '<p>No se han localizado artículos Ebro en el alcance consultado.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el archivo MAPA: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }


  async function discoverIcearagonWfsCatalogue() {
    const button = $("#icearagon-wfs-catalogue");
    const host = $("#icearagon-wfs-catalogue-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando GetCapabilities WFS oficial ICEARAGON…";
    try {
      const data = await getJson("/api/v1/geospatial/icearagon/wfs/catalogue");
      const types = Array.isArray(data.feature_types) ? data.feature_types : [];
      const candidates = Array.isArray(data.ski_related_candidates) ? data.ski_related_candidates : [];
      const rows = types.map(item =>
        '<li><strong>' + esc(item.title || item.name) + '</strong> · ' + esc(item.name) +
        ' · CRS: ' + esc(item.default_crs || "no declarado") + '</li>').join("");
      const candidateRows = candidates.map(item =>
        '<li>' + esc(item.name) + ' · ' + esc(item.classification) + '</li>').join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Tipos WFS: ' +
        fmt(data.feature_types_count,0) + ' · Candidatos de esquí: ' +
        fmt(data.ski_related_candidates_count,0) + '.</p>' +
        (rows ? '<details><summary>Tipos publicados</summary><ul>' + rows + '</ul></details>' : '<p>Sin tipos WFS devueltos.</p>') +
        (candidateRows ? '<p>Candidatos que requieren validación:</p><ul>' + candidateRows + '</ul>' : '') +
        '<p class="public-data-note">' + esc(data.notice || "Un nombre de capa no acredita geometría oficial de pistas.") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el catálogo WFS ICEARAGON: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function discoverIcearagonServices() {
    const button = $("#icearagon-services-discover");
    const host = $("#icearagon-services-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando WCS, WMS y catálogo ATOM oficial ICEARAGON…";
    try {
      const data = await getJson("/api/v1/geospatial/icearagon/services");
      host.innerHTML = renderIcearagonServices(data);
    } catch (error) {
      host.textContent = "No se pudo consultar ICEARAGON: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  function safeClmsCatalogueUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && url.hostname === "api.csv.dataspace.copernicus.eu" ? url.href : null;
    } catch (_) { return null; }
  }

  async function loadSaihHistoricalSummaries() {
    const button = $("#saih-telenivometer-historicals");
    const host = $("#saih-telenivometer-historical-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando resúmenes históricos públicos de N003 Canal Roya y N004 Bachimaña…";
    try {
      const data = await getJson("/api/v1/observations/saih/telenivometer-historical-summaries");
      const rows = (data.stations || []).flatMap(station => (station.periods || []).map(period => {
        const depth = period.snow_depth_cm || {};
        const swe = period.swe_mm || {};
        const flags = (period.quality_flags || []).join(", ");
        return '<tr><td>' + esc(station.station_id) + ' · ' + esc(station.station_name) +
          '</td><td>' + esc(period.period_label) + '</td><td>' +
          fmt(depth.mean, 1) + ' / ' + fmt(depth.maximum, 1) + ' cm</td><td>' +
          fmt(swe.mean, 2) + ' / ' + fmt(swe.maximum, 2) + ' mm</td><td>' +
          esc(flags || "—") + '</td></tr>';
      })).join("");
      const stationNotes = (data.stations || []).map(station =>
        '<li><strong>' + esc(station.station_id + " " + station.station_name) + '</strong> · ' +
        esc(station.municipality || "—") + ' · ' + fmt(station.coordinates_source?.elevation_m, 0) +
        ' m · ' + esc(station.coordinates_source?.datum_or_epsg || "CRS no verificado") + '</li>'
      ).join("");
      host.innerHTML = '<p><strong>Resumen histórico indexado; no es una consulta live.</strong> La descarga de series brutas no está disponible en esta integración.</p>' +
        (rows ? '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Estación</th><th>Periodo</th><th>Espesor medio / máximo</th><th>SWE media / máxima</th><th>QC</th></tr></thead><tbody>' + rows + '</tbody></table></div>' :
          '<p>No hay agregados históricos disponibles.</p>') +
        (stationNotes ? '<ul>' + stationNotes + '</ul>' : '') +
        '<p class="public-data-note">' + esc((data.limitations || []).join(" ")) + '</p>';
    } catch (error) {
      host.textContent = "No se pudieron consultar los resúmenes históricos SAIH: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadSentinel2SnowCover() {
    const button = $("#sentinel2-public-snow-cover");
    const host = $("#sentinel2-public-snow-cover-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Buscando escena Sentinel-2 para " + ($("#resort")?.value || "Formigal") + " y procesando B03/B11/SCL…";
    try {
      const resort = $("#resort")?.value === "panticosa" ? "panticosa" : "formigal";
      const windows = {
        formigal: [-0.48, 42.68, -0.25, 42.86],
        panticosa: [-0.34, 42.64, -0.20, 42.76]
      };
      const [west, south, east, north] = windows[resort];
      const windowNotice = "Ventana geográfica aproximada para descubrir escenas; no es el límite oficial del dominio ni una geometría de pistas.";
      const end = new Date();
      const start = new Date(end.getTime() - 90 * 86400000);
      const params = new URLSearchParams({
        west: String(west), south: String(south), east: String(east), north: String(north),
        start_date: start.toISOString(), end_date: end.toISOString(),
        cloud_cover_max: "80", ndsi_threshold: "0.4"
      });
      const data = await getJson("/api/v1/satellite/sentinel2/public-snow-cover?" + params.toString());
      if (data.status !== "AVAILABLE") {
        host.innerHTML = '<p>Estado: ' + esc(labelStatus(data.status)) +
          '. Escenas candidatas: ' + fmt(data.candidate_count, 0) + '.</p>' +
          '<p>' + esc(data.notice || "No hay una escena utilizable para el área y periodo consultados.") + '</p>' +
          '<p class="public-data-note">' + esc(windowNotice) + '</p>';
        return;
      }
      const ndsi = data.ndsi_screening || {};
      const scl = data.scl_product_classification || {};
      host.innerHTML = '<p><strong>Escena:</strong> ' + esc(data.item_id) +
        ' · ' + esc(data.acquired_at_utc) + ' · nubosidad ' + fmt(data.cloud_cover_percent, 1) + '%.</p>' +
        '<p><strong>Cribado NDSI:</strong> ' + fmt(Number(ndsi.fractional_snow_cover) * 100, 1) +
        '% de píxeles terrestres válidos (umbral ' + fmt(Number(ndsi.threshold), 2) + ').</p>' +
        '<p><strong>SCL clase 11:</strong> ' + fmt(Number(scl.snow_ice_fraction) * 100, 1) +
        '% de píxeles terrestres válidos. Cobertura válida: ' +
        fmt(Number(data.valid_land_fraction) * 100, 1) + '%.</p>' +
        '<p><small>Ventana SHA-256: ' + esc(data.window_sha256 || "no disponible") + '</small></p>' +
        '<p class="public-data-note">Clasificación satelital de cobertura, no espesor ni SWE. NDSI es cribado, no CLMS FSC validado; no informa apertura o seguridad de pistas.</p>' +
        '<p class="public-data-note">' + esc(windowNotice) + '</p>';
    } catch (error) {
      host.textContent = "No se pudo procesar Sentinel-2: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function discoverClmsCsvCatalogue() {
    const button = $("#clms-catalogue-discover");
    const host = $("#clms-catalogue-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando índices CSV públicos de Copernicus CLMS…";
    try {
      const data = await getJson("/api/v1/satellite/clms/hr-wsi/catalogue-files?product_types=FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC");
      const files = Array.isArray(data.catalogue_files) ? data.catalogue_files : [];
      const items = files.map(item => {
        const url = safeClmsCatalogueUrl(item.catalogue_file_url);
        const link = url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">CSV</a>' : 'URL no verificada';
        return '<li><strong>' + esc(item.product_name || item.product_type) + '</strong> · ' +
          esc(item.display_name) + ' · ' + fmt(item.file_size_bytes,0) + ' bytes · ' + link +
          '<br><small>SHA-256: ' + esc(item.sha256_file_digest || "no disponible") + '</small></li>';
      }).join("");
      host.innerHTML = '<p>Índices encontrados: ' + fmt(data.catalogue_files_found,0) +
        '. Descarga de ráster: ' + esc(data.raster_download_status || "LISTA_SIN_CLAVE") + '.</p>' +
        (items ? '<ul>' + items + '</ul>' : '<p>No hay índices para los productos seleccionados.</p>') +
        '<p>' + esc(data.notice || "Los CSV son índices de metadatos; no equivalen a descarga de ráster.") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el catálogo CLMS: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadMitecoLegacyArchive() {
    const button = $("#miteco-legacy-archive");
    const host = $("#miteco-legacy-archive-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando el portal oficial ERHIN 2011–2014, verificando robots.txt y procesando PDF/ZIP…";
    try {
      const data = await getJson("/api/v1/observations/erhin/legacy-historicals?max_reports=100");
      const summaries = Array.isArray(data.basin_summaries) ? data.basin_summaries : [];
      const links = Array.isArray(data.links) ? data.links : [];
      const rows = summaries.map(item =>
        '<tr><td>' + esc(item.report_date || "—") + '</td><td>' + esc(item.basin || "—") +
        '</td><td>' + fmt(item.vafn_hm3,2) + ' hm³</td><td>' +
        fmt(item.snow_covered_area_km2,2) + ' km²</td><td>' +
        fmt(item.snowline_elevation_m,0) + ' m</td></tr>').join("");
      const linkRows = links.map(item => {
        const url = safeMitecoUrl(item.url);
        return url ? '<li>' + esc(item.title || "Informe ERHIN") + ' · ' + esc(item.kind) +
          ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">Abrir enlace oficial</a></li>' : "";
      }).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Archivos procesados: ' +
        fmt(data.files_processed,0) + '/' + fmt(data.files_discovered,0) +
        ' · No seleccionados por límite: ' + fmt(data.files_not_selected_due_to_limit,0) +
        ' · Archivos con datos extraídos: ' + fmt(data.files_parsed,0) + '.</p>' +
        (rows ? '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Fecha</th><th>Cuenca</th><th>VAFN ASTER</th><th>Área innivada</th><th>Cota inicio</th></tr></thead><tbody>' + rows + '</tbody></table></div>' :
          '<p>No se extrajeron resúmenes de cuenca de los informes seleccionados.</p>') +
        (linkRows ? '<details><summary>Enlaces originales del portal MITECO</summary><ul>' + linkRows + '</ul></details>' : '') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo procesar el archivo ERHIN 2011–2014: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadErhinBasinHistoricals() {
    const button = $("#erhin-basin-historicals");
    const host = $("#erhin-basin-historical-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando informes públicos ERHIN y extrayendo resúmenes de cuenca…";
    try {
      const data = await getJson("/api/v1/observations/erhin/basin-historicals?max_reports=50");
      const reports = Array.isArray(data.reports) ? data.reports : [];
      const rows = reports.flatMap(report => (report.basin_summaries || []).map(item => {
        const pdfUrl = safeMapaUrl(report.pdf_url);
        const link = pdfUrl ? ' · <a href="' + esc(pdfUrl) + '" target="_blank" rel="noopener noreferrer">Informe PDF</a>' : "";
        return '<li><strong>' + esc(item.report_date || report.report_date_index || "Fecha no extraída") +
          '</strong> · ' + esc(item.basin) + ' · VAFN modelado: ' + fmt(item.vafn_hm3,1) +
          ' hm³ · Área innivada: ' + fmt(item.snow_covered_area_km2,1) + ' km² (' +
          fmt(item.snow_covered_percent,1) + '%)' + link + '</li>';
      })).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Informes procesados: ' +
        fmt(data.reports_processed,0) + ' · Informes parseados: ' + fmt(data.reports_parsed,0) + '.</p>' +
        (rows ? '<ul>' + rows + '</ul>' : '<p>No hay resúmenes de cuenca extraídos en esta consulta.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo procesar el archivo histórico ERHIN: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
  async function loadMitecoErhinGisInventory() {
    const button = $("#miteco-erhin-gis-inventory");
    const host = $("#miteco-erhin-gis-inventory-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Verificando robots.txt y descargando inventarios GML oficiales ERHIN…";
    try {
      const data = await getJson("/api/v1/geospatial/erhin/inventory");
      const datasets = Array.isArray(data.datasets) ? data.datasets : [];
      const rows = datasets.map(item =>
        '<tr><td>' + esc(item.dataset || "—") + '</td><td>' +
        fmt(item.feature_count,0) + '</td><td>' + esc(item.status || "PARSED") + '</td><td>' +
        esc((item.crs || []).join(", ") || "—") + '</td></tr>').join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Inventarios descubiertos: ' +
        fmt(data.datasets_discovered,0) + ' · GML extraídos: ' + fmt(data.datasets_parsed,0) +
        ' · Bloqueados por robots: ' + fmt(data.datasets_blocked_by_robots,0) + '.</p>' +
        (rows ? '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Dataset</th><th>Features</th><th>Estado</th><th>CRS</th></tr></thead><tbody>' + rows + '</tbody></table></div>' :
          '<p>No se han extraído features GML. Se conserva el estado de error/robots; no se inventan geometrías.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "Inventario geográfico oficial; no equivale a mediciones de nieve.") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo descargar el inventario GML ERHIN: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadMitecoErhinWeeklyReports() {
    const button = $("#miteco-erhin-weekly");
    const host = $("#miteco-erhin-weekly-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando archivos ZIP/PDF oficiales MITECO de varias temporadas…";
    try {
      const data = await getJson("/api/v1/observations/erhin/ebro-weekly?max_reports=300");
      const reports = Array.isArray(data.reports) ? data.reports : [];
      const rows = reports.flatMap(report => (report.basin_summaries || []).map(item =>
        '<li><strong>' + esc(item.report_date || report.report_date || "Fecha no extraída") +
        '</strong> · ' + esc(item.basin) + ' · VAFN ASTER: ' + fmt(item.vafn_hm3,2) +
        ' hm³ · Área innivada: ' + fmt(item.snow_covered_area_km2,2) +
        ' km² · Cota inicio: ' + fmt(item.snowline_elevation_m,0) + ' m</li>'
      )).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Temporadas: ' +
        esc((data.seasons_discovered || []).join(", ") || "no identificadas") +
        ' · Archivos procesados: ' + fmt(data.archives_processed,0) + '/' + fmt(data.archives_found,0) +
        ' · No seleccionados por límite: ' + fmt(data.archives_not_selected_due_to_limit,0) +
        ' · Con resumen Ebro: ' + fmt(data.archives_parsed,0) + '.</p>' +
        (rows ? '<ul>' + rows + '</ul>' : '<p>No se extrajeron resúmenes de cuenca.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo procesar el archivo MITECO ERHIN: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
  let requested = false;
  function startOnce() {
    if (requested) return;
    requested = true;
    load().catch(() => {
      const summary = $("#public-source-summary");
      if (summary) summary.textContent = "No se pudo completar la consulta de fuentes públicas.";
      const button = $("#public-data-refresh");
      if (button) button.disabled = false;
    });
  }
  document.addEventListener("DOMContentLoaded", () => {
    const aemetInventoryButton = $("#aemet-open-data-discover");
    if (aemetInventoryButton) aemetInventoryButton.addEventListener("click", discoverAemetStations);
    const saihHistoricalButton = $("#saih-telenivometer-historicals");
    if (saihHistoricalButton) saihHistoricalButton.addEventListener("click", loadSaihHistoricalSummaries);
    const archiveButton = $("#mapa-archive-discover");
    if (archiveButton) archiveButton.addEventListener("click", discoverMapaArchive);
    const erhinButton = $("#erhin-basin-historicals");
    if (erhinButton) erhinButton.addEventListener("click", loadErhinBasinHistoricals);
    const mitecoButton = $("#miteco-erhin-weekly");
    if (mitecoButton) mitecoButton.addEventListener("click", loadMitecoErhinWeeklyReports);
    const mitecoGisButton = $("#miteco-erhin-gis-inventory");
    if (mitecoGisButton) mitecoGisButton.addEventListener("click", loadMitecoErhinGisInventory);
    const legacyArchiveButton = $("#miteco-legacy-archive");
    if (legacyArchiveButton) legacyArchiveButton.addEventListener("click", loadMitecoLegacyArchive);
    const sentinel2Button = $("#sentinel2-public-snow-cover");
    if (sentinel2Button) sentinel2Button.addEventListener("click", loadSentinel2SnowCover);
    const clmsButton = $("#clms-catalogue-discover");
    if (clmsButton) clmsButton.addEventListener("click", discoverClmsCsvCatalogue);
    const iceServicesButton = $("#icearagon-services-discover");
    if (iceServicesButton) iceServicesButton.addEventListener("click", discoverIcearagonServices);
    const iceWfsButton = $("#icearagon-wfs-catalogue");
    if (iceWfsButton) iceWfsButton.addEventListener("click", discoverIcearagonWfsCatalogue);
    const button = $("#public-data-refresh");
    if (button) button.addEventListener("click", () => {
      requested = true;
      load().catch(() => {
        const summary = $("#public-source-summary");
        if (summary) summary.textContent = "No se pudo completar la consulta de fuentes públicas.";
        button.disabled = false;
      });
    });
    document.querySelectorAll('a[href="#data-tab"]').forEach(link => link.addEventListener("click", startOnce));
    startOnce();
  });
})();
