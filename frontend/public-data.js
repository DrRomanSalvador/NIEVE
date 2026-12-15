(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[ch]);
  const fmt = (value, digits = 1) => Number.isFinite(Number(value))
    ? new Intl.NumberFormat("es-ES", {maximumFractionDigits:digits}).format(Number(value))
    : "—";
  const labelStatus = value => ({
    AVAILABLE:"Disponible", PARSED:"Procesado", UNAVAILABLE:"No disponible",
    NO_VALUES_REPORTED:"Sin valores publicados",
    NO_USABLE_STATION_OBSERVATIONS:"Sin observación utilizable",
    REVIEW_REQUIRED:"Revisión necesaria", PARTIAL:"Parcial",
    ROBOTS_DISALLOW:"Bloqueado por robots.txt", ROBOTS_UNVERIFIED:"robots.txt no verificado"
  }[value] || value || "Sin estado");
  const card = (title, status, body, extra) =>
    '<section class="public-data-card"><div class="public-data-card-head"><h3>' +
    esc(title) + '</h3><span class="public-data-status">' + esc(labelStatus(status)) +
    '</span></div><div class="public-data-card-body">' + body +
    '</div>' + (extra ? '<p class="public-data-note">' + extra + '</p>' : '') + '</section>';
  async function getJson(url) {
    const response = await fetch(url, {cache:"no-store", headers:{"Accept":"application/json"}});
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }
  function safeMitecoUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && ["www.miteco.gob.es","miteco.gob.es","gis.miteco.gob.es","origin.miteco.gob.es"].includes(url.hostname) ? url.href : null;
    } catch (_) { return null; }
  }
  function safeIcearagonUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && url.hostname === "icearagon.aragon.es" ? url.href : null;
    } catch (_) { return null; }
  }
  function renderCatalog(data) {
    if (!data) return card("Fuentes públicas registradas", "UNAVAILABLE", "<p>El registro de fuentes no está disponible.</p>");
    const sources = Array.isArray(data.sources) ? data.sources : [];
    const counts = Object.entries(data.status_counts || {}).map(([key,value]) =>
      '<span>' + esc(key) + ': <strong>' + fmt(value,0) + '</strong></span>').join(" · ");
    const clms = sources.find(item => item.id === "COPERNICUS_CLMS_HR_WSI");
    const cnig = sources.find(item => item.id === "CNIG_MDT05");
    const icearagonRaster = sources.find(item => item.id === "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES");
    const mitecoErhin = sources.find(item => item.id === "MITECO_ERHIN_GIS");
    const mitecoReports = sources.find(item => item.id === "MITECO_ERHIN_EBRO_BHS_2025_2026");
    const mitecoArchive = sources.find(item => item.id === "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026");
    const vafnHistory = sources.find(item => item.id === "MITECO_ERHIN_PYRENEES_VAFN_1987_2021_GRAPH");
    const mitecoCompendium = sources.find(item => item.id === "MITECO_ERHIN_BOOK_1984_2008");
    const mitecoAster2010 = sources.find(item => item.id === "MITECO_ERHIN_REPORT_2010_03_31");
    const mitecoLegacy = sources.find(item => item.id === "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014");
    const mitecoDownloads = Array.isArray(mitecoErhin?.official_downloads) ? mitecoErhin.official_downloads : [];
    const mitecoDownloadLinks = mitecoDownloads.map(item => {
      const url = safeMitecoUrl(item.url);
      return url ? '<li>' + esc(item.dataset) + ' · ' + esc(item.format) +
        ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">Descarga oficial</a></li>' : "";
    }).join("");
    const products = Array.isArray(clms?.products) ? clms.products : [];
    const productRows = products.map(item =>
      '<tr><td>' + esc(item.id) + '</td><td>' + fmt(item.resolution_m,0) +
      ' m</td><td>' + esc(item.temporal_extent) + '</td></tr>').join("");
    const body = '<p><strong>' + fmt(data.total_sources,0) +
      '</strong> fuentes en catálogo. Estados: ' + (counts || "sin recuento") + '.</p>' +
      '<p>CLMS: ' + products.length + ' productos catalogados. La descarga ráster requiere credenciales; no se presenta como descarga ejecutada.</p>' +
      '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Producto CLMS</th><th>Resolución</th><th>Periodo</th></tr></thead><tbody>' + productRows + '</tbody></table></div>' +
      '<p>CNIG MDT05: cobertura ' + esc(cnig?.wcs?.coverage_id || "no verificada") +
      ', 5 m, EPSG:25830. WCS bajo demanda; no se ha descargado ningún ráster en esta carga.</p>' +
      '<p>ICEARAGON / IGEAR: ' + esc(icearagonRaster?.access || "WCS MDT 5/20 m, pendientes/orientación, WMS ortofoto y ATOM") +
      '. El catálogo de servicios se consulta bajo demanda; no se descargan rásteres, LAS/LAZ ni ortofotos.</p>' +
      '<p>MITECO ERHIN: ' + esc(mitecoErhin?.coverage || "cartografía oficial de pértigas, telenivómetros y subcuencas") +
      '. Actualización cartográfica: 02/03/2022; WMS consultable desde el mapa. No es una medición en tiempo real.</p>' +
      (mitecoDownloadLinks ? '<p>Descargas oficiales SHP/GML INSPIRE:</p><ul>' + mitecoDownloadLinks + '</ul>' : '') +
      '<p>ERHIN 1984–2008: ' + esc(mitecoCompendium?.coverage || "compendio técnico histórico") + ' · <a href="' + esc(safeMitecoUrl(mitecoCompendium?.url) || "#") + '" target="_blank" rel="noopener noreferrer">Abrir compendio</a>.</p>' +
      '<p>ASTER 31/03/2010: ' + esc(mitecoAster2010?.coverage || "informe de recursos nivales totales") + ' · <a href="' + esc(safeMitecoUrl(mitecoAster2010?.url) || "#") + '" target="_blank" rel="noopener noreferrer">Abrir informe</a>.</p>' +
      '<p>Archivo semanal 2011–2014: ' + esc(mitecoLegacy?.coverage || "portal histórico pendiente de resolver por informe") + ' · <a href="' + esc(safeMitecoUrl(mitecoLegacy?.url) || "#") + '" target="_blank" rel="noopener noreferrer">Portal oficial</a>. Los PDF individuales aún no están inventariados.</p>' +
      '<p>Archivo semanal MITECO / ERHIN 2025–26: ' + esc(mitecoReports?.coverage || "resúmenes ASTER de cuenca del Ebro") +
      '. Datos históricos modelados, no espesores por pista.</p>' +
      '<p>Archivo histórico MITECO / ERHIN 2018–2026: ' + esc(mitecoArchive?.coverage || "informes estacionales en PDF y ZIP") +
      '. <a href="' + esc(safeMitecoUrl(mitecoArchive?.url) || "#") + '" target="_blank" rel="noopener noreferrer">Índice oficial de históricos</a>.</p>' +
      '<p>VAFN Pirineos 1987–2021: gráfico histórico oficial de campañas. No incluye tabla numérica; no se han digitalizado valores. ' +
      '<a href="' + esc(safeMitecoUrl(vafnHistory?.url) || "#") + '" target="_blank" rel="noopener noreferrer">Abrir gráfico PDF</a>.</p>' +
      '<p>' + esc(data.notice || "") + '</p>';
    return card("Fuentes públicas registradas", "AVAILABLE", body,
      "El acceso público no acredita por sí solo licencia comercial, cobertura completa ni idoneidad científica.");
  }
  function renderAemet(data) {
    if (!data) return card("AEMET · estaciones nivológicas", "UNAVAILABLE", "<p>No se pudo consultar el boletín público.</p>");
    const rows = Array.isArray(data.observations) ? data.observations : [];
    const body = rows.length ? '<ul>' + rows.map(item =>
      '<li><strong>' + esc(item.station_name) + '</strong> (' + fmt(item.elevation_m,0) +
      ' m): ' + fmt(item.value_cm,1) + ' cm acumulados en 24 h · ' + esc(item.valid_at || "fecha no indicada") + '</li>'
    ).join("") + '</ul>' : "<p>No hay valores utilizables para Sarrios o Petrosos. La ausencia no se convierte en 0 cm.</p>";
    return card("AEMET · nieve acumulada en 24 h", data.status, body,
      'Acumulación de nieve fresca en las 24 h previas; no equivale al espesor total del manto. Soporte puntual de estación. <a href="https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2" target="_blank" rel="noopener noreferrer">Boletín oficial AEMET</a>.');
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
  function renderAramon(data) {
    if (!data) return card("Aramón · parte histórico", "UNAVAILABLE", "<p>No se pudo descargar el PDF público.</p>");
    const rows = Array.isArray(data.sectors) ? data.sectors : [];
    const tableRows = rows.map(item =>
      '<tr><td>' + esc(item.sector) + '</td><td>' + fmt(item.snow_depth_min_cm,0) +
      '–' + fmt(item.snow_depth_max_cm,0) + ' cm</td><td>' + esc(item.snow_quality) + '</td></tr>').join("");
    const body = data.status === "PARSED"
      ? '<p>Parte del ' + esc(data.report_at_local || "fecha no indicada") + '.</p>' +
        '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Sector</th><th>Espesor</th><th>Calidad</th></tr></thead><tbody>' + tableRows + '</tbody></table></div>' +
        '<p>Remontes abiertos: ' + fmt(data.operational_summary?.open_lifts,0) +
        ' · Pistas principales: ' + fmt(data.operational_summary?.open_main_pistes,0) +
        ' · Riesgo de aludes reportado: ' + fmt(data.operational_summary?.avalanche_risk_level,0) + '.</p>'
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
    if (!data) return card("ICEARAGON · MDT, LiDAR y ortofoto", "UNAVAILABLE", "<p>No se pudo consultar el catálogo WCS/WMS/ATOM.</p>");
    const services = data.services || {};
    const wcs = services.wcs_terrain || {};
    const current = services.wms_orthophoto_current || {};
    const historical = services.wms_orthophoto_historical || {};
    const atom = services.atom_download_catalogue || {};
    const coverageNames = (wcs.coverages || []).map(item => item.label || item.name).filter(Boolean);
    const atomTitles = (atom.entries || []).map(item => item.title).filter(Boolean);
    const body = '<p>WCS: ' + fmt(wcs.count,0) + ' coberturas · WMS ortofoto actual: ' +
      fmt(current.count,0) + ' capas · WMS histórico: ' + fmt(historical.count,0) +
      ' capas · ATOM: ' + fmt(atom.count,0) + ' entradas.</p>' +
      (coverageNames.length ? '<p>WCS: ' + esc(coverageNames.join(" · ")) + '.</p>' : '') +
      (atomTitles.length ? '<p>Descargas catalogadas: ' + esc(atomTitles.slice(0,8).join(" · ")) + '.</p>' : '') +
      '<p>' + esc(data.notice || "Descubrimiento de catálogo; no se ha descargado ningún ráster ni fichero LAS/LAZ.") + '</p>';
    return card("ICEARAGON · MDT, LiDAR y ortofoto", data.status, body,
      "Catálogo oficial WCS/WMS/ATOM. Los datos de terreno no representan la superficie de nieve.");
  }

  async function load() {
    const button = $("#public-data-refresh");
    const summary = $("#public-source-summary");
    const host = $("#public-data-cards");
    if (!host) return;
    if (button) button.disabled = true;
    if (summary) summary.textContent = "Consultando fuentes públicas…";
    const urls = [
      "/api/v1/sources/public",
      "/api/v1/observations/aemet/mountain",
      "/api/v1/observations/saih/telenivometers",
      "/api/v1/observations/erhin/field-campaigns",
      "/api/v1/observations/aramon/public-history/2015-12-26",
      "/api/v1/geospatial/icearagon/ski-stations",
      "/api/v1/geospatial/icearagon/services"
    ];
    const results = await Promise.allSettled(urls.map(getJson));
    const values = results.map(item => item.status === "fulfilled" ? item.value : null);
    const [catalog,aemet,saih,erhin,aramon,ice,iceServices] = values;
    if (summary) {
      const failed = results.filter(item => item.status === "rejected").length;
      summary.textContent = "Fuentes consultadas: " + (urls.length - failed) + "/" + urls.length +
        ". Última consulta: " + new Date().toLocaleString("es-ES") + ".";
    }
    host.innerHTML = [
      renderCatalog(catalog), renderAemet(aemet), renderSaih(saih),
      renderErhin(erhin), renderAramon(aramon), renderIcearagon(ice), renderIcearagonServices(iceServices)
    ].join("");
    if (button) button.disabled = false;
  }
  function safeMapaUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && ["www.mapa.gob.es","mapa.gob.es"].includes(url.hostname) ? url.href : null;
    } catch (_) { return null; }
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
  function safeClmsUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" && url.hostname === "api.csv.dataspace.copernicus.eu" ? url.href : null;
    } catch (_) { return null; }
  }
  async function loadClmsCatalogueFiles() {
    const button = $("#clms-catalogue-discover");
    const host = $("#clms-catalogue-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando el índice público de productos CLMS HR-WSI…";
    try {
      const data = await getJson("/api/v1/satellite/clms/hr-wsi/catalogue-files");
      const files = Array.isArray(data.catalogue_files) ? data.catalogue_files : [];
      const rows = files.map(item => {
        const url = safeClmsUrl(item.catalogue_file_url);
        const link = url ? ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">Descargar índice CSV público</a>' : "";
        return '<li><strong>' + esc(item.product_type) + '</strong> · ' + esc(item.display_name) +
          ' · ' + fmt(item.file_size_bytes / 1048576, 2) + ' MB · SHA-256: <code>' +
          esc(item.sha256_file_digest) + '</code>' + link + '</li>';
      }).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Índices de catálogo: ' +
        fmt(data.catalogue_files_found, 0) + '.</p>' +
        (rows ? '<ul>' + rows + '</ul>' : '<p>No se han encontrado índices para los productos seleccionados.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el índice público CLMS: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
async function loadMitecoErhinHistoricalArchive() {
    const button = $("#miteco-erhin-historical-archive");
    const host = $("#miteco-erhin-historical-archive-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando índices estacionales MITECO y procesando PDF/ZIP…";
    try {
      const data = await getJson("/api/v1/observations/erhin/historical-archive?max_reports=300");
      const reports = Array.isArray(data.reports) ? data.reports : [];
      const rows = reports.flatMap(report => (report.basin_summaries || []).map(item => {
        const url = safeMitecoUrl(report.pdf_url || report.archive_url);
        const link = url ? ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">' +
          esc(report.pdf_member || "Informe PDF/ZIP") + '</a>' : "";
        return '<li><strong>' + esc(item.report_date || report.hydrological_year || "Fecha no extraída") +
          '</strong> · ' + esc(item.basin) + ' · VAFN ASTER: ' + fmt(item.vafn_hm3,2) +
          ' hm³ · Área innivada: ' + fmt(item.snow_covered_area_km2,2) +
          ' km² · Cota inicio: ' + fmt(item.snowline_elevation_m,0) + ' m' + link + '</li>';
      })).join("");
      const seasons = Array.isArray(data.seasons_discovered) ? data.seasons_discovered.join(", ") : "no disponibles";
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Temporadas: ' + esc(seasons) +
        ' · Archivos: ' + fmt(data.archives_processed,0) + '/' + fmt(data.archives_found,0) +
        ' · Resúmenes Ebro: ' + fmt(data.reports_parsed,0) +
        ' · No parseados: ' + fmt(data.reports_unparsed,0) + '.</p>' +
        (rows ? '<ul>' + rows + '</ul>' : '<p>No se extrajeron resúmenes de cuenca.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo procesar el archivo histórico MITECO ERHIN: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
async function loadIcearagonOfficialServices() {
    const button = $("#icearagon-services-discover");
    const host = $("#icearagon-services-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando capacidades WCS/WMS y catálogo ATOM de ICEARAGON…";
    try {
      const data = await getJson("/api/v1/geospatial/icearagon/services");
      const services = data.services || {};
      const wcs = services.wcs_terrain || {};
      const wms = [services.wms_orthophoto_current, services.wms_orthophoto_historical].filter(Boolean);
      const atom = services.atom_download_catalogue || {};
      const coverageRows = (wcs.coverages || []).map(item =>
        '<li><strong>' + esc(item.label || item.name) + '</strong> · ' + esc(item.name || "ID no publicado") + '</li>'
      ).join("");
      const wmsRows = wms.flatMap(service => (service.layers || []).map(layer =>
        '<li>' + esc(layer.title || layer.name) + ' · ' + esc(layer.name || "capa sin nombre") + '</li>'
      )).join("");
      const atomRows = (atom.entries || []).slice(0,20).map(item => {
        const url = safeIcearagonUrl(item.link);
        const link = url ? ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">Abrir ficha/descarga</a>' : "";
        return '<li>' + esc(item.title || item.id || "Dataset sin título") + ' · ' + esc(item.updated || "Fecha no publicada") + link + '</li>';
      }).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · WCS: ' +
        fmt(wcs.count,0) + ' coberturas · WMS: ' +
        fmt(wms.reduce((sum,item) => sum + (item.count || 0),0),0) + ' capas · ATOM: ' +
        fmt(atom.count,0) + ' entradas.</p>' +
        '<p><strong>WCS MDT / pendiente / orientación</strong></p>' +
        (coverageRows ? '<ul>' + coverageRows + '</ul>' : '<p>Sin coberturas WCS enumeradas.</p>') +
        '<p><strong>WMS ortofoto</strong></p>' +
        (wmsRows ? '<ul>' + wmsRows + '</ul>' : '<p>Sin capas WMS enumeradas.</p>') +
        '<p><strong>ATOM · catálogo de descargas</strong></p>' +
        (atomRows ? '<ul>' + atomRows + '</ul>' : '<p>Sin entradas ATOM enumeradas.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el catálogo oficial ICEARAGON: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
  async function loadMitecoNationalVafn() {
    const button = $("#miteco-national-vafn");
    const host = $("#miteco-national-vafn-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando la tabla histórica oficial ERHIN…";
    try {
      const data = await getJson("/api/v1/observations/erhin/national-vafn");
      const rows = (data.snapshots || []).map(item =>
        '<tr><td>' + esc(item.report_date) + '</td><td>' + fmt(item.modelled_surface_km2,1) +
        ' km²</td><td>' + fmt(item.vafn_hm3,1) + ' hm³</td><td>' +
        fmt(item.contributions_hm3,1) + ' hm³</td></tr>'
      ).join("");
      const sourceUrl = safeMitecoUrl(data.source_url);
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · ' +
        esc(data.spatial_support) + '.</p>' +
        '<div class="public-data-table-wrap"><table class="public-data-table"><thead><tr><th>Fecha</th><th>Superficie modelizada</th><th>VAFN</th><th>Aportaciones</th></tr></thead><tbody>' +
        rows + '</tbody></table></div>' +
        '<p class="public-data-note">' + esc(data.notice || "") +
        (sourceUrl ? ' <a href="' + esc(sourceUrl) + '" target="_blank" rel="noopener noreferrer">Fuente oficial, página 60</a>.' : "") +
        '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar la serie VAFN nacional: " + String(error.message || error);
    } finally {
      if (button) button.disabled = false;
    }
  }
  async function loadMitecoLegacyArchive() {
    const button = $("#miteco-legacy-archive");
    const host = $("#miteco-legacy-archive-results");
    if (!host) return;
    if (button) button.disabled = true;
    host.textContent = "Consultando el portal oficial ERHIN 2011–2014 y verificando robots.txt…";
    try {
      const data = await getJson("/api/v1/observations/erhin/legacy-archive");
      const links = Array.isArray(data.links) ? data.links : [];
      const rows = links.map(item => {
        const url = safeMitecoUrl(item.url);
        return url ? '<li>' + esc(item.title || "Informe ERHIN") + ' · ' + esc(item.kind) +
          ' · <a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">Abrir enlace oficial</a></li>' : "";
      }).join("");
      host.innerHTML = '<p><strong>' + esc(labelStatus(data.status)) + '</strong> · Enlaces: ' +
        fmt(data.links_found,0) + ' · Archivos PDF/ZIP directos: ' + fmt(data.direct_report_files_found,0) + '.</p>' +
        (rows ? '<ul>' + rows + '</ul>' : '<p>El portal no ha devuelto enlaces accesibles en esta consulta.</p>') +
        '<p class="public-data-note">' + esc(data.notice || "") + '</p>';
    } catch (error) {
      host.textContent = "No se pudo consultar el archivo ERHIN 2011–2014: " + String(error.message || error);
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
    const archiveButton = $("#mapa-archive-discover");
    if (archiveButton) archiveButton.addEventListener("click", discoverMapaArchive);
    const erhinButton = $("#erhin-basin-historicals");
    if (erhinButton) erhinButton.addEventListener("click", loadErhinBasinHistoricals);
    const mitecoButton = $("#miteco-erhin-historical-archive");
    if (mitecoButton) mitecoButton.addEventListener("click", loadMitecoErhinHistoricalArchive);
    const clmsButton = $("#clms-catalogue-discover");
    if (clmsButton) clmsButton.addEventListener("click", loadClmsCatalogueFiles);
    const nationalVafnButton = $("#miteco-national-vafn");
    if (nationalVafnButton) nationalVafnButton.addEventListener("click", loadMitecoNationalVafn);
    const legacyArchiveButton = $("#miteco-legacy-archive");
    if (legacyArchiveButton) legacyArchiveButton.addEventListener("click", loadMitecoLegacyArchive);
    const icearagonButton = $("#icearagon-services-discover");
    if (icearagonButton) icearagonButton.addEventListener("click", loadIcearagonOfficialServices);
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
    if (window.location.hash === "#data-tab") startOnce();
  });
})();
