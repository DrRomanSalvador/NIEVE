(function(){
"use strict";
if(typeof document==="undefined"){module.exports={parseCSV,audit,report};return;}
const fileInput=document.getElementById("file"),status=document.getElementById("status"),results=document.getElementById("results"),summary=document.getElementById("summary"),checks=document.getElementById("checks"),download=document.getElementById("download"),reset=document.getElementById("reset"),drop=document.getElementById("dropzone");
let latest=null;
function parseCSV(input){
 const text=input.replace(/^\uFEFF/,"");let candidates=[",",";","\t"],delimiter=candidates.map(d=>({d,n:(text.split("\n")[0].match(new RegExp(d==="\t"?"\\t":d===";"?";":",","g"))||[]).length})).sort((a,b)=>b.n-a.n)[0].d;
 let rows=[],row=[],cell="",quoted=false;
 for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'&&text[i+1]==='"'){cell+='"';i++;}else if(c==='"'){quoted=false;}else{cell+=c;}}else if(c==='"'&&cell===""){quoted=true;}else if(c===delimiter){row.push(cell);cell="";}else if(c==="\n"||c==="\r"){if(c==="\r"&&text[i+1]==="\n")i++;row.push(cell);rows.push(row);row=[];cell="";}else{cell+=c;}}
 if(quoted)throw new Error("El archivo contiene un campo entrecomillado sin cerrar.");
 if(cell.length||row.length){row.push(cell);rows.push(row);}
 while(rows.length&&rows[rows.length-1].every(v=>v.trim()===""))rows.pop();
 return {rows,delimiter};
}
function audit(input,name,size){
 const parsed=parseCSV(input),rows=parsed.rows;if(!rows.length)throw new Error("El archivo está vacío o no contiene filas.");
 const header=rows[0],data=rows.slice(1),expected=header.length;
 const emptyHeaders=header.map((v,i)=>v.trim()?null:i+1).filter(Boolean);
 const seen=new Set(),duplicates=[];header.forEach((v,i)=>{const k=v.trim().toLocaleLowerCase();if(k&&seen.has(k))duplicates.push(v);seen.add(k);});
 const blankRows=data.filter(r=>r.every(v=>v.trim()==="")).length;
 const inconsistent=data.map((r,i)=>({line:i+2,actual:r.length})).filter(x=>x.actual!==expected);
 const emptyCells=[];data.forEach((r,i)=>r.forEach((v,j)=>{if(v.trim()==="")emptyCells.push({line:i+2,column:j+1});}));const missing=emptyCells.length;
 const recordSet=new Set(),duplicateRows=[];data.forEach((r,i)=>{if(r.every(v=>v.trim()===""))return;const key=JSON.stringify(r);if(recordSet.has(key))duplicateRows.push(i+2);recordSet.add(key);});
 const issues=emptyHeaders.length+duplicates.length+inconsistent.length+blankRows+duplicateRows.length+missing;
 return {name,size,delimiter:parsed.delimiter,columns:expected,rows:data.length,emptyHeaders,duplicateHeaders:[...new Set(duplicates)],blankRows,inconsistent,missing,emptyCells,duplicateRows,issues,checkedAt:new Date().toISOString()};
}
function render(r){
 const metrics=[["Filas de datos",r.rows],["Columnas",r.columns],["Incidencias",r.issues],["Celdas vacías",r.missing]];
 summary.replaceChildren(...metrics.map(([k,v])=>{const box=document.createElement("div"),value=document.createElement("b"),label=document.createElement("span");box.className="metric";value.textContent=String(v);label.textContent=k;box.append(value,label);return box;}));
 const items=[
 ["Encabezados vacíos",r.emptyHeaders.length,r.emptyHeaders.length?"Posiciones: "+r.emptyHeaders.join(", "):"Ninguno"],
 ["Encabezados duplicados",r.duplicateHeaders.length,r.duplicateHeaders.join(", ")||"Ninguno"],
 ["Filas con columnas inconsistentes",r.inconsistent.length,r.inconsistent.slice(0,20).map(x=>"Línea "+x.line+": "+x.actual+" columnas").join("; ")||"Ninguna"],
 ["Filas completamente vacías",r.blankRows,r.blankRows?"Se excluyen del recuento de duplicados.":"Ninguna"],
 ["Celdas vacías",r.missing,r.emptyCells.slice(0,20).map(x=>"Línea "+x.line+", columna "+x.column).join("; ")||"Ninguna"],
 ["Registros duplicados",r.duplicateRows.length,r.duplicateRows.length?"Líneas: "+r.duplicateRows.slice(0,30).join(", "):"Ninguno"],
 ["Delimitador",r.delimiter==="\t"?"TAB":r.delimiter,r.columns+" columnas detectadas"]
 ];
 checks.replaceChildren(...items.map(([label,count,detail])=>{const tr=document.createElement("tr"),name=document.createElement("td"),value=document.createElement("td"),description=document.createElement("td");name.textContent=label;value.textContent=String(count);value.className=Number(count)>0?"warn":"ok";description.textContent=detail;tr.append(name,value,description);return tr;}));
 results.hidden=false;
}
function report(r){return ["CSV AUDIT — INFORME DE CALIDAD","Archivo: "+r.name,"Tamaño: "+r.size+" bytes","Fecha: "+r.checkedAt,"Filas de datos: "+r.rows,"Columnas: "+r.columns,"Delimitador: "+(r.delimiter==="\t"?"TAB":r.delimiter),"Incidencias estructurales: "+r.issues,"","Encabezados vacíos: "+r.emptyHeaders.join(", "),"Encabezados duplicados: "+r.duplicateHeaders.join(", "),"Filas inconsistentes: "+JSON.stringify(r.inconsistent),"Filas vacías: "+r.blankRows,"Celdas vacías: "+r.missing,"Posiciones de celdas vacías (fila,columna): "+r.emptyCells.map(x=>x.line+","+x.column).join("; "),"Registros duplicados (líneas): "+r.duplicateRows.join(", "),"","El análisis se ejecutó localmente. No certifica la validez semántica de los datos."].join("\n");}
fileInput.addEventListener("change",async()=>{const f=fileInput.files[0];if(!f)return;status.textContent="Analizando "+f.name+"…";results.hidden=true;if(f.size>20*1024*1024){status.textContent="Archivo superior al límite de 20 MB.";return;}try{let content;try{content=new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer());}catch(_){throw new Error("El archivo no está codificado en UTF-8. Guarda una copia como CSV UTF-8 y vuelve a intentarlo.");}latest=audit(content,f.name,f.size);render(latest);status.textContent="Análisis completado. El archivo no se ha enviado a ningún servidor.";}catch(e){latest=null;status.textContent="No se pudo analizar: "+e.message;}});
download.addEventListener("click",()=>{if(!latest)return;const blob=new Blob([report(latest)],{type:"text/plain;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=(latest.name.replace(/\.csv$/i,"")||"csv")+".audit.txt";a.click();URL.revokeObjectURL(url);});
reset.addEventListener("click",()=>{fileInput.value="";latest=null;results.hidden=true;status.textContent="Ningún archivo seleccionado.";});
drop.addEventListener("dragover",e=>{e.preventDefault();drop.classList.add("drag");});drop.addEventListener("dragleave",()=>drop.classList.remove("drag"));drop.addEventListener("drop",e=>{e.preventDefault();drop.classList.remove("drag");const f=e.dataTransfer.files[0];if(f){const dt=new DataTransfer();dt.items.add(f);fileInput.files=dt.files;fileInput.dispatchEvent(new Event("change"));}});
if(typeof module!=="undefined")module.exports={parseCSV,audit,report};
})();