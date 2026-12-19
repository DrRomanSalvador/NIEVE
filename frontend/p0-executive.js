(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const API_TIMEOUT_MS = 10000;
  async function fetchWithTimeout(input, options = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      return await fetch(input, { ...options, signal: controller.signal });
    } finally {
      window.clearTimeout(timer);
    }
  }
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[c]);
  const KEY = "nieve-p0-decision-ledger-v1";
  const SCENARIO_KEY = "nieve-p0-scenarios-v1";
  const now = () => new Date().toISOString();
  const money = value => new Intl.NumberFormat("es-ES", {
    style:"currency", currency:"EUR", maximumFractionDigits:0
  }).format(Number(value) || 0);
  const number = value => Number.isFinite(Number(value)) ? Number(value) : 0;
  const stullWetBulb = (temperature, humidity) => {
    const t = Number(temperature), rh = Number(humidity);
    if (!Number.isFinite(t) || !Number.isFinite(rh) || t < -20 || t > 50 || rh < 5 || rh > 99 || (t < 10 && rh < 10)) return null;
    return t * Math.atan(0.151977 * Math.sqrt(rh + 8.313659)) +
      Math.atan(t + rh) - Math.atan(rh - 1.676331) +
      0.00391838 * Math.pow(rh,1.5) * Math.atan(0.023101 * rh) - 4.686035;
  };
  const read = key => {
    try { const v = JSON.parse(localStorage.getItem(key) || "[]"); return Array.isArray(v) ? v : []; }
    catch { return []; }
  };
  const write = (key, value) => {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; }
    catch { return false; }
  };
  const download = (name, type, body) => {
    const blob = new Blob([body], {type});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const csvCell = value => '"' + String(value ?? "").replace(/"/g, '""') + '"';
  const css = document.createElement("style");
  css.textContent = `
    #p0-executive { display:grid; gap:12px; }
    #p0-executive .p0-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }
    #p0-executive .p0-field { display:grid; gap:4px; min-width:0; color:var(--muted); font-size:.75rem; }
    #p0-executive input,#p0-executive select,#p0-executive textarea { width:100%; min-width:0; min-height:42px; padding:8px 10px; border:1px solid var(--line); border-radius:8px; color:var(--white); background:#0b1c28; font:inherit; }
    #p0-executive textarea { min-height:76px; resize:vertical; }
    #p0-executive .p0-actions { display:flex; flex-wrap:wrap; gap:7px; margin-top:9px; }
    #p0-executive button { min-height:40px; padding:7px 12px; border:1px solid #3b7086; border-radius:8px; color:var(--white); background:#17384a; cursor:pointer; }
    #p0-executive button:disabled { opacity:.5; cursor:not-allowed; }
    #p0-executive .p0-muted { color:var(--muted); font-size:.72rem; }
    #p0-executive .p0-table { width:100%; border-collapse:collapse; font-size:.76rem; }
    #p0-executive .p0-table th,#p0-executive .p0-table td { padding:7px 5px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; overflow-wrap:anywhere; }
    #p0-executive .p0-status { padding:8px 10px; border:1px solid var(--line); border-radius:8px; color:var(--muted); font-size:.75rem; }
    #p0-executive .p0-subpanel { padding:10px; border:1px solid var(--line); border-radius:10px; background:#102635; }\n    #geo-map .p0-osm-frame { display:block; width:100%; height:520px; border:0; border-radius:8px; background:#102635; }
    #p0-executive h3 { margin:2px 0 8px; font-size:.95rem; }
    @media(max-width:520px) { #p0-executive .p0-grid { grid-template-columns:1fr; } #p0-executive .p0-table { font-size:.68rem; } }
  `;
  document.head.append(css);

  const host = document.createElement("section");
  host.id = "p0-executive";
  host.className = "panel";
  host.setAttribute("aria-label", "Herramientas ejecutivas P0");
  host.innerHTML = `
    <div class="section-heading"><div><div class="eyebrow">P0 · HERRAMIENTAS DE DIRECCIÓN</div><h2>Escenarios y registro de decisiones</h2></div><span class="count-pill">Modo sombra</span></div>
    <p class="p0-muted">Los importes y condiciones de esta sección son entradas del usuario. No son datos de Aramón, previsiones, mediciones ni recomendaciones. El almacenamiento es local a este navegador y dispositivo.</p>
    <div class="p0-subpanel">
      <h3>Diccionario de KPI disponibles</h3>
      <table class="p0-table"><thead><tr><th>KPI</th><th>Definición</th><th>Fuente / límite</th></tr></thead><tbody>
      <tr><td>Registros de catálogo</td><td>Filas devueltas por /api/pistes para Formigal.</td><td>Catálogo transcrito; no certifica inventario oficial completo.</td></tr>
      <tr><td>Alertas modeladas</td><td>Registros que devuelve /api/alerts en el ciclo actual.</td><td>Salida del modelo; no son incidentes operativos.</td></tr>
      <tr><td>Horizonte activo</td><td>Horizonte discreto seleccionado en el visor.</td><td>24 h, 48 h, 72 h, 7 d o 14 d; no es una serie horaria.</td></tr>
      <tr><td>Readiness</td><td>Estado informado por GET /ready.</td><td>Disponibilidad de persistencia; no acredita calidad de datos ni validez científica.</td></tr>
      <tr><td>Exposición neta aritmética</td><td>Ingresos expuestos introducidos menos coste introducido.</td><td>Entradas hipotéticas del usuario; no es P&amp;L ni pérdida estimada.</td></tr>
      </tbody></table>
      <p class="p0-muted">Ventas, margen, coste de nieve, agua, energía, aforo y rendimiento operativo: AUSENTE / NO VERIFICADO; requieren datos autorizados del propietario.</p>
    </div>
    <div class="p0-subpanel">
      <h3>Escenario editable</h3>
      <form id="p0-scenario-form">
        <div class="p0-grid">
          <label class="p0-field">Nombre del escenario<input name="name" maxlength="80" required value="Escenario base"></label>
          <label class="p0-field">Lluvia supuesta (mm)<input name="rain" type="number" min="0" max="1000" step="0.1" value="0"></label>
          <label class="p0-field">Cambio supuesto de temperatura (°C)<input name="temperature" type="number" min="-40" max="40" step="0.1" value="0"></label>\n          <label class="p0-field">Temperatura seca de escenario (°C)<input name="air_temp" type="number" min="-20" max="50" step="0.1" value="0"></label>\n          <label class="p0-field">Humedad relativa (%)<input name="humidity" type="number" min="5" max="99" step="1" value="80"></label>
          <label class="p0-field">Viento supuesto (km/h)<input name="wind" type="number" min="0" max="300" step="1" value="0"></label>
          <label class="p0-field">Coste introducido (€)<input name="cost" type="number" min="0" step="1" value="0"></label>
          <label class="p0-field">Ingresos expuestos introducidos (€)<input name="exposure" type="number" min="0" step="1" value="0"></label>
        </div>
        <div class="p0-actions"><button type="submit">Guardar escenario</button><button type="button" id="p0-clear-scenarios">Borrar escenarios locales</button></div>
      </form>
      <div id="p0-scenario-status" class="p0-status" role="status" aria-live="polite">Sin escenarios guardados.</div>
      <div id="p0-scenarios"></div>
      <p class="p0-muted">Tw se calcula con la aproximación empírica de Stull (2011) a partir de temperatura seca y humedad relativa, dentro de su rango declarado. Supone presión estándar a nivel del mar: no corrige la altitud de Formigal y no determina una ventana de innivación. Exposición neta = ingresos expuestos introducidos − coste introducido; es una resta aritmética, no una estimación de pérdidas.</p>
    </div>
    <div class="p0-subpanel">
      <h3>Libro de decisiones</h3>
      <form id="p0-decision-form">
        <div class="p0-grid">
          <label class="p0-field">Decisión / asunto<input name="subject" maxlength="120" required></label>
          <label class="p0-field">Registrado por (declarado)<input name="actor" maxlength="80" required></label>\n          <label class="p0-field">Responsable<input name="owner" maxlength="80" required></label>
          <label class="p0-field">Fecha de revisión<input name="review" type="date" required></label>
          <label class="p0-field">Escenario asociado<select name="scenario"><option value="">Sin escenario asociado</option></select></label>
        </div>
        <label class="p0-field">Alternativa elegida o estado (texto libre)<textarea name="choice" maxlength="1200" required></textarea></label>
        <label class="p0-field">Evidencia, supuestos y límites<textarea name="evidence" maxlength="2000" required></textarea></label>
        <div class="p0-actions"><button type="submit">Registrar decisión</button><button type="button" id="p0-export-json">Exportar JSON</button><button type="button" id="p0-export-csv">Exportar CSV</button><button type="button" id="p0-clear-decisions">Borrar libro local</button></div>
      </form>
      <div id="p0-decision-status" class="p0-status" role="status" aria-live="polite">No hay decisiones locales registradas.</div>
      <div id="p0-decisions"></div>
      <p class="p0-muted">Cada registro incluye timestamp UTC y SHA-256 cuando Web Crypto está disponible. No constituye firma electrónica, sello de tiempo cualificado, almacenamiento inmutable ni cadena de custodia. No introduzcas datos personales o confidenciales.</p>
    </div>
    <div class="p0-subpanel">
      <h3>Consulta de evidencia</h3>
      <label class="p0-field">Pregunta sobre el estado verificable del sistema<input id="p0-question" maxlength="240" placeholder="Ej.: ¿está lista la persistencia?"></label>
      <div class="p0-actions"><button type="button" id="p0-ask">Consultar evidencia</button></div>
      <div id="p0-answer" class="p0-status" role="status" aria-live="polite">Consultas limitadas a estado, procedencia, cobertura y build. Si no hay evidencia, se abstiene.</div>
      <p class="p0-muted">No es un asistente generativo ni una evaluación científica. Responde únicamente a consultas cubiertas por endpoints y afirmaciones documentadas.</p>
    </div>
    <div class="p0-subpanel">
      <h3>Estado de fuentes y sistema</h3>
      <div id="p0-source-status" class="p0-status" role="status" aria-live="polite">Consultando endpoints de solo lectura…</div>
      <p class="p0-muted">Los estados se leen del backend disponible. Un endpoint no consultable se etiqueta como no verificado; no se interpreta como ausencia física del fenómeno.</p>
    </div>
  `;
  const main = document.querySelector("main");
  const anchor = main?.querySelector(".executive-summary");
  if (main && anchor) anchor.insertAdjacentElement("afterend", host);
  const geoMap = document.querySelector("#geo-map");
  const geoStatus = document.querySelector("#geo-source-status");
  if (geoMap) {
    geoMap.innerHTML = '<iframe class="p0-osm-frame" title="Mapa comunitario de pistas OpenSnowMap centrado en Formigal" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" src="https://beta.opensnowmap.org/embed.html?zoom=13&amp;lat=42.77&amp;lon=-0.36"></iframe><p class="p0-muted">Cartografía comunitaria externa. No es el GIS oficial de Aramón, no acredita apertura y no está vinculada a los indicadores modelados de NIEVE. Verifica los trazados con la señalización y el parte oficial.</p><p><a href="https://www.opensnowmap.org/#map=13/-0.36/42.77" target="_blank" rel="noopener noreferrer">Abrir OpenSnowMap en una pestaña</a></p>';
  }
  if (geoStatus) geoStatus.textContent = "OpenSnowMap · datos de pistas OpenStreetMap · ODbL; teselas OpenSnowMap · CC BY-SA. Geometría comunitaria, no oficial.";


  const scenarios = read(SCENARIO_KEY);
  const decisions = read(KEY);
  const renderScenarios = () => {
    $("#p0-scenarios",host).innerHTML = scenarios.length ? '<table class="p0-table"><thead><tr><th>Escenario</th><th>Entradas</th><th>Tw estimada (Stull)</th><th>Exposición neta aritmética</th></tr></thead><tbody>' +
      scenarios.map(s => '<tr><td>'+esc(s.name)+'</td><td>lluvia '+esc(s.rain)+' mm · ΔT '+esc(s.temperature)+' °C · T seca '+esc(s.air_temp)+' °C · HR '+esc(s.humidity)+' % · viento '+esc(s.wind)+' km/h · coste '+money(s.cost)+' · exposición '+money(s.exposure)+'</td><td>'+esc(s.wet_bulb_c == null ? "NO CALCULABLE" : Number(s.wet_bulb_c).toFixed(1)+" °C · MODELADO")+'</td><td>'+money(s.exposure-s.cost)+'</td></tr>').join("") +
      '</tbody></table>' : '<p class="p0-muted">No hay escenarios guardados.</p>';
    const select = $('select[name="scenario"]',host);
    select.innerHTML = '<option value="">Sin escenario asociado</option>' + scenarios.map(s => '<option value="'+esc(s.id)+'">'+esc(s.name)+'</option>').join("");
    $("#p0-scenario-status",host).textContent = scenarios.length + " escenario(s) guardado(s) en este navegador.";
  };
  const renderDecisions = () => {
    $("#p0-decisions",host).innerHTML = decisions.length ? '<table class="p0-table"><thead><tr><th>Fecha / asunto</th><th>Registro / responsable</th><th>Snapshot</th><th>Estado y evidencia</th><th>SHA-256</th></tr></thead><tbody>' +
      decisions.slice().reverse().map(d => '<tr><td>'+esc(d.created_at)+'<br><strong>'+esc(d.subject)+'</strong></td><td>'+esc(d.actor_declared || "No indicado")+'<br>Responsable: '+esc(d.owner)+'<br>Revisión: '+esc(d.review)+'</td><td>'+esc(d.snapshot_id || "NOT_AVAILABLE")+'<br><code>'+esc(d.snapshot_sha256 || "hash de snapshot no disponible")+'</code></td><td>'+esc(d.choice)+'<br><small>'+esc(d.evidence)+'</small></td><td><code>'+esc(d.sha256 || "no disponible")+'</code></td></tr>').join("") +
      '</tbody></table>' : '<p class="p0-muted">No hay decisiones locales registradas.</p>';
    $("#p0-decision-status",host).textContent = decisions.length + " decisión(es) guardada(s) localmente. No sincronizado con servidor.";
  };
  const digest = async value => {
    if (!crypto?.subtle) return null;
    const bytes = new TextEncoder().encode(JSON.stringify(value));
    const hash = await crypto.subtle.digest("SHA-256",bytes);
    return Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,"0")).join("");
  };

  $("#p0-scenario-form",host).addEventListener("submit",event => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const item = { id: crypto?.randomUUID?.() || String(Date.now()), created_at:now(),
      name:String(form.get("name")).trim(), rain:number(form.get("rain")), temperature:number(form.get("temperature")),
      wind:number(form.get("wind")), air_temp:number(form.get("air_temp")), humidity:number(form.get("humidity")),
      wet_bulb_c:stullWetBulb(form.get("air_temp"),form.get("humidity")), cost:number(form.get("cost")), exposure:number(form.get("exposure")),
      provenance:"USER_INPUT_SCENARIO_NOT_OBSERVATION" };
    scenarios.push(item);
    if (!write(SCENARIO_KEY,scenarios)) { scenarios.pop(); $("#p0-scenario-status",host).textContent = "No se pudo guardar: almacenamiento local no disponible."; return; }
    renderScenarios();
  });
  $("#p0-clear-scenarios",host).addEventListener("click",() => {
    if (!window.confirm("¿Borrar todos los escenarios guardados en este navegador?")) return;
    scenarios.splice(0,scenarios.length); write(SCENARIO_KEY,scenarios); renderScenarios();
  });
  $("#p0-decision-form",host).addEventListener("submit",async event => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const snapshotRows = [...document.querySelectorAll("#snapshot-meta > div")].map(node => node.textContent || "");
    const snapshotIdRow = snapshotRows.find(row => /^snapshot_id\s*:/i.test(row)) || "";
    const snapshotHashRow = snapshotRows.find(row => /^snapshot_sha256\s*:/i.test(row)) || "";
    const snapshotId = snapshotIdRow.replace(/^snapshot_id\s*:/i,"").trim() || "NOT_AVAILABLE";
    const snapshotHashCandidate = snapshotHashRow.replace(/^snapshot_sha256\s*:/i,"").trim();
    const snapshotHash = /^[a-f0-9]{64}$/i.test(snapshotHashCandidate) ? snapshotHashCandidate : null;
    const record = { created_at:now(), actor_declared:String(form.get("actor")).trim(), subject:String(form.get("subject")).trim(), owner:String(form.get("owner")).trim(),
      snapshot_id:snapshotId, snapshot_sha256:snapshotHash,
      review:String(form.get("review")), scenario_id:String(form.get("scenario") || ""),
      choice:String(form.get("choice")).trim(), evidence:String(form.get("evidence")).trim(),
      provenance:"USER_AUTHORED_DECISION_RECORD", resort:"Formigal", release_scope:"shadow_mode" };
    record.sha256 = await digest(record);
    decisions.push(record);
    if (!write(KEY,decisions)) { decisions.pop(); $("#p0-decision-status",host).textContent = "No se pudo guardar: almacenamiento local no disponible."; return; }
    renderDecisions(); event.currentTarget.reset();
  });
  $("#p0-export-json",host).addEventListener("click",() => download("nieve-p0-decision-ledger.json","application/json;charset=utf-8",JSON.stringify({exported_at:now(),scope:"local_browser_only",decisions,scenarios},null,2)));
  $("#p0-export-csv",host).addEventListener("click",() => {
    const rows = [["created_at","actor_declared","subject","owner","review","scenario_id","snapshot_id","snapshot_sha256","choice","evidence","sha256"],...decisions.map(d=>[d.created_at,d.actor_declared,d.subject,d.owner,d.review,d.scenario_id,d.snapshot_id,d.snapshot_sha256,d.choice,d.evidence,d.sha256])];
    download("nieve-p0-decision-ledger.csv","text/csv;charset=utf-8","\uFEFF"+rows.map(row=>row.map(csvCell).join(";")).join("\r\n"));
  });
  $("#p0-clear-decisions",host).addEventListener("click",() => {
    if (!window.confirm("¿Borrar todas las decisiones guardadas en este navegador?")) return;
    decisions.splice(0,decisions.length); write(KEY,decisions); renderDecisions();
  });

  let sourceSnapshot = [];
  async function sourceStatus() {
    const checks = [
      ["/api/health","Health / build"],
      ["/ready","Readiness / persistencia"],
      ["/api/metadata","Metadatos / modo"],
      ["/api/ingestion/status","Conectores / planificador"]
    ];
    const results = await Promise.all(checks.map(async ([url,label]) => {
      try {
        const response = await fetchWithTimeout(url,{cache:"no-store"});
        const body = await response.json().catch(()=>({}));
        return {label,ok:response.ok,status:response.status,body};
      } catch { return {label,ok:false,status:"NO_VERIFICADO",body:{}}; }
    }));
    sourceSnapshot = results;
    $("#p0-source-status",host).innerHTML = results.map(r => {
      let detail = "HTTP "+r.status;
      if (r.label.startsWith("Health")) detail += " · build "+String(r.body.build_sha || "NO_VERIFICADO");
      if (r.label.startsWith("Readiness")) detail += " · "+String(r.body.status || "estado no disponible");
      if (r.label.startsWith("Metadatos")) detail += " · modo "+String(r.body.forecast_mode || "no informado")+" · previsión comercial "+String(r.body.commercial_forecast_configured === true ? "configurada" : "no verificada/no configurada");
      if (r.label.startsWith("Conectores")) detail += " · planificador "+String(r.body.scheduler_enabled === true ? "habilitado" : r.body.scheduler_enabled === false ? "deshabilitado" : "no verificado");
      return '<div><strong>'+esc(r.label)+'</strong>: '+esc(r.ok ? detail : "AUSENTE / NO VERIFICADO · "+detail)+'</div>';
    }).join("");
  }
  renderScenarios(); renderDecisions(); sourceStatus();

  $("#p0-ask",host).addEventListener("click", async () => {
    const question = $("#p0-question",host).value.trim().toLocaleLowerCase("es");
    const answer = $("#p0-answer",host);
    if (!question) { answer.textContent = "Escribe una pregunta."; return; }
    const match = (prefix) => sourceSnapshot.find(item => item.label.startsWith(prefix));
    const cite = (path) => '<a href="'+path+'" target="_blank" rel="noopener noreferrer">'+esc(path)+'</a>';
    let result = null;
    if (/persist|base de datos|postgres|readiness|lista/.test(question)) {
      const item = match("Readiness");
      result = item ? {text:"Readiness HTTP "+item.status+": "+String(item.body.status || "estado no informado")+". Esto solo describe el endpoint en el momento de la consulta.",path:"/ready"} : null;
    } else if (/sha|build|versi[oó]n desplegada/.test(question)) {
      const item = match("Health");
      result = item ? {text:"Build SHA informado por health: "+String(item.body.build_sha || "NO_VERIFICADO")+".",path:"/api/health"} : null;
    } else if (/meteo|meteor|tiempo|previsi[oó]n|open.meteo|fuente/.test(question)) {
      const item = match("Metadatos");
      result = item ? {text:"Modo informado: "+String(item.body.forecast_mode || "no disponible")+". Previsión comercial configurada: "+String(item.body.commercial_forecast_configured === true ? "sí" : "no verificada/no configurada")+". La previsión no equivale a observación de estación.",path:"/api/metadata"} : null;
    } else if (/conector|ingesta|planificador|scheduler/.test(question)) {
      const item = match("Conectores");
      result = item ? {text:"Planificador de ingesta: "+String(item.body.scheduler_enabled === true ? "habilitado" : item.body.scheduler_enabled === false ? "deshabilitado" : "NO_VERIFICADO")+".",path:"/api/ingestion/status"} : null;
    } else if (/pista|cat[aá]logo|inventario/.test(question)) {
      try {
        const response = await fetchWithTimeout("/api/pistes?resort=formigal",{cache:"no-store"});
        if (!response.ok) throw new Error("HTTP "+response.status);
        const rows = await response.json();
        if (!Array.isArray(rows)) throw new Error("payload no válido");
        result = {text:"El endpoint devuelve "+rows.filter(row=>row.resort==="formigal").length+" registros de Formigal. Este conteo no acredita inventario oficial completo.",path:"/api/pistes?resort=formigal"};
      } catch { result = null; }
    } else if (/mapa|geometr[ií]a|gps/.test(question)) {
      result = {text:"La versión actual no incluye mapa geográfico ni geometría GPS individual verificada. El esquema por sectores no representa posiciones reales.",path:"/api/pistes?resort=formigal"};
    }
    answer.innerHTML = result
      ? '<strong>[VERIFICADO en consulta]</strong> '+esc(result.text)+'<br><small>Fuente: '+cite(result.path)+' · Consulta UTC: '+esc(now())+'</small>'
      : 'AUSENTE / NO VERIFICADO: no hay una respuesta respaldada por las fuentes disponibles para esa pregunta. No se infiere ni se completa con datos externos.';
  });

})();
