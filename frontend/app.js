const $=s=>document.querySelector(s);
let rows=[],selected=null;
const labels={'24h':'24 horas','48h':'48 horas','72h':'72 horas','7d':'7 días','14d':'14 días'};
async function load(){
  const resort=$('#resort').value,mode=$('#source').value;
  $('#mode').textContent=mode==='demo'?'DEMO SINTÉTICA':'OPEN-METEO';
  try{
    const r=await fetch('/api/pistes?resort='+resort);
    if(!r.ok) throw new Error('HTTP '+r.status);
    rows=await r.json();$('#count').textContent=rows.length;renderList();
    if(rows.length) await select(rows[0].id);
    await loadAlerts(resort,mode);
  }catch(e){$('#pistes').textContent='No se pudo cargar el catálogo.';$('#prediction').textContent='Servicio temporalmente no disponible.'}
}
function renderList(){
  const q=$('#filter').value.toLowerCase();
  const filtered=rows.filter(p=>(p.name+' '+p.sector).toLowerCase().includes(q));
  $('#pistes').innerHTML=filtered.map(p=>'<div class="piste '+(selected===p.id?'active':'')+'" data-id="'+p.id+'"><b>'+p.name+'</b><small>'+p.sector+' · '+p.difficulty+' · sin cotas verificadas</small></div>').join('');
  document.querySelectorAll('.piste').forEach(el=>el.onclick=()=>select(el.dataset.id));
}
function provenanceLabel(meta){
  if(!meta)return 'Procedencia meteorológica no informada.';
  const source=meta.source==='open_meteo'?'Open-Meteo · pronóstico horario':meta.source==='synthetic_demo'?'Datos sintéticos de demostración':'Fuente no identificada';
  const freshness=meta.synthetic?'SINTÉTICO / NO REAL':meta.stale?'CACHÉ CADUCADA / DESACTUALIZADA':meta.served_from_cache?'CACHÉ RECIENTE':'CONSULTA RECIENTE AL PROVEEDOR';
  return '<b>'+source+'</b> · '+freshness+' · '+(meta.fetched_at||'fecha no disponible');
}
function snowLabel(obs,meta,state){
  if(obs)return 'Aramón · espesor observado por sector: '+obs.depth_min_cm+'–'+obs.depth_max_cm+' cm · '+obs.observed_at+' · no es una medición de esta pista.';
  if(meta&&meta.stale)return 'Parte Aramón caducado: no se incorpora al cálculo. SWE inicial sintético.';
  if(state&&state.synthetic)return 'Sin observación nivológica fresca: SWE inicial sintético/estimado por el modelo, no medido.';
  return 'Sin espesor sectorial fresco utilizable; el estado inicial del manto es estimado por el modelo.';
}
async function select(id){
  selected=id;renderList();const p=rows.find(x=>x.id===id);
  $('#name').textContent=p.name;$('#sector').textContent=p.resort.toUpperCase()+' · '+p.sector;
  $('#difficulty').textContent=p.difficulty;$('#prediction').textContent='Calculando…';
  try{
    const res=await fetch('/api/predictions/'+id+'?mode='+$('#source').value);
    if(!res.ok)throw new Error('HTTP '+res.status);
    const payload=await res.json(),data=payload.result,obs=payload.snow_observation;
    const weather=payload.weather_provenance||{};
    snowState=snowLabel(obs,payload.snow_report_provenance,payload.snow_initial_state);
    let html='<div class="model-meta">Modelo '+payload.model_version+' · confianza global baja / no validada</div>';
    html+='<div class="confidence-panel"><b>Procedencia de datos</b><p>'+provenanceLabel(weather)+'</p><p>'+snowState+'</p>';
    html+='<p>Los datos meteorológicos de Open-Meteo son pronósticos, no mediciones de una estación local. El parte Aramón aporta rangos sectoriales cuando están fechados y disponibles.</p>';
    html+='<p>Los cuantiles del ensemble no son intervalos calibrados. SWE y continuidad son estimaciones del modelo, no observaciones.</p></div><div class="horizons">';
    Object.entries(data.horizons).forEach(([k,v])=>{
      const pc=Math.round(v.physical_continuity_probability*100),ros=Math.round(v.ros_risk_probability*100);
      html+='<article class="horizon"><small>'+labels[k]+'</small><div class="metric"><b>'+pc+'%</b><span>continuidad física</span></div><div class="bar"><i style="width:'+pc+'%"></i></div><p>ROS: <b>'+ros+'%</b></p><p>SWE P10–P90: '+Math.round(v.swe_mm.p10)+'–'+Math.round(v.swe_mm.p90)+' mm</p><p>Espesor P10–P90: '+v.snow_depth_cm.p10.toFixed(1)+'–'+v.snow_depth_cm.p90.toFixed(1)+' cm</p><p>Agua drenada P50: '+v.liquid_water_drainage_mm.p50.toFixed(1)+' mm</p><small>Incertidumbre: '+v.uncertainty+' · confianza: baja · '+v.ensemble_members+' miembros</small></article>';
    });
    html+='</div><div class="notice" style="margin-top:14px"><b>Esquiabilidad física:</b> cribado heurístico, no predicción de apertura.<br><b>Apertura operativa:</b> desconocida; no hay feed oficial de pistas, remontes ni incidencias.<br><b>Cartografía:</b> sin geometría GPS verificada.</div>';
    $('#prediction').innerHTML=html;
  }catch(e){$('#prediction').textContent='No se pudo obtener la predicción. El catálogo y el servicio pueden seguir disponibles.'}
}
async function loadAlerts(resort,mode){
  const box=$('#alerts');box.textContent='Calculando…';
  try{
    const r=await fetch('/api/alerts?resort='+resort+'&mode='+mode);
    if(!r.ok)throw new Error('HTTP '+r.status);
    const d=await r.json();
    box.innerHTML=d.items.length?d.items.slice(0,20).map(a=>'<div class="alert-row"><b>'+a.piste+'</b> · '+a.sector+' · '+a.horizon+' · '+a.type+' · '+Math.round(a.value*100)+'%</div>').join(''):'Sin alertas por encima de los umbrales configurados.';
  }catch(e){box.textContent='No se pudieron cargar las alertas.'}
}
$('#refresh').onclick=load;$('#resort').onchange=load;$('#source').onchange=load;$('#filter').oninput=renderList;load();
