#!/usr/bin/env python3
"""S4: separate Formigal/Panticosa OSM discovery; no protected source use."""
import hashlib,json,re,sys,time,unicodedata
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import requests,yaml
from pyproj import Transformer
from shapely.geometry import LineString,Point,Polygon,mapping,shape
from shapely.ops import polygonize,transform,unary_union
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/"data/osm_s4"; RAW=OUT/"raw"; MF=ROOT/"data/MANIFEST.yaml"
ATTR="© OpenStreetMap contributors"; LIC="ODbL-1.0"
ENDPOINTS=["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://ovp.dresel.systems/api/interpreter"]
ZONES={"formigal":"Formigal","panticosa":"Panticosa"}; TYPES={"downhill","nordic","skitour"}
P=Transformer.from_crs("EPSG:4326","EPSG:25830",always_xy=True); Q=Transformer.from_crs("EPSG:25830","EPSG:4326",always_xy=True)
def now(): return datetime.now(timezone.utc).isoformat()
def sha(b): return hashlib.sha256(b).hexdigest()
def named(n): return f'[out:json][timeout:120];nwr["landuse"="winter_sports"]["name"~"{n}",i];out geom;'
def inventory(b):
 w,s,e,n=b; box=f"({s:.7f},{w:.7f},{n:.7f},{e:.7f})"
 return '[out:json][timeout:180];(nwr["landuse"="winter_sports"]'+box+';nwr["aerialway"]'+box+';nwr["piste:type"~"^(downhill|nordic|skitour)$"]'+box+';);out geom;'
def fetch(qid,q):
 ev={"query_id":qid,"query":q,"query_sha256":sha(q.encode()),"attempts":[]};RAW.mkdir(parents=True,exist_ok=True)
 for ei,url in enumerate(ENDPOINTS):
  for no in range(2):
   a={"endpoint":url,"attempt":no+1,"at":now()}
   try:
    r=requests.post(url,data={"data":q},headers={"User-Agent":"NivoFusion-Pyrenees/0.6.1 (OSM discovery)","Accept":"application/json"},timeout=(25,210));b=r.content
    a.update(http_status=r.status_code,bytes=len(b),sha256=sha(b))
    if r.status_code in (429,406): a["error"]="rate_limited";ev["attempts"].append(a);time.sleep(30);continue
    if r.status_code!=200: a["error"]=f"http_{r.status_code}";ev["attempts"].append(a);time.sleep(2**(no+1));continue
    try:
     p=json.loads(b.decode());assert isinstance(p.get("elements"),list) and p.get("osm3s",{}).get("timestamp_osm_base") and not p.get("remark")
    except Exception as x: a.update(truncated=True,error=f"{type(x).__name__}:{x}");ev["attempts"].append(a);time.sleep(2**(no+1));continue
    f=RAW/f"{qid}_{ei}_{no}.json";f.write_bytes(b);ev.update(selected_endpoint=url,http_status=200,response_bytes=len(b),response_sha256=sha(b),raw_element_count=len(p["elements"]),osm_timestamp=p["osm3s"]["timestamp_osm_base"],fetched_at=now(),raw_response_file=str(f.relative_to(ROOT)));ev["attempts"].append(a);return ev,p
   except requests.RequestException as x: a["error"]=str(x);ev["attempts"].append(a);time.sleep(2**(no+1))
 raise RuntimeError(json.dumps(ev))
def coords(g):
 out=[]
 for p in g or []:
  if "lon" in p and "lat" in p:
   x,y=float(p["lon"]),float(p["lat"])
   if not(-180<=x<=180 and -90<=y<=90):raise ValueError("invalid_coordinate")
   out.append((x,y))
 return out
def geom(el):
 t=el.get("tags") or {};k=el.get("type")
 if k=="node":return Point(float(el["lon"]),float(el["lat"])) if "lon" in el else None
 if k=="way":
  c=coords(el.get("geometry"))
  if len(c)<2:return None
  if t.get("landuse")=="winter_sports" and c[0]==c[-1]:
   g=Polygon(c);return g if g.is_valid and g.area>0 else None
  return LineString(c)
 if k=="relation":
  outer=[];inner=[];lines=[]
  for m in el.get("members") or []:
   if m.get("type")!="way":continue
   c=coords(m.get("geometry"))
   if len(c)>1:
    l=LineString(c);lines.append(l)
    if m.get("role") in ("outer",""):outer.append(l)
    elif m.get("role")=="inner":inner.append(l)
  if t.get("landuse")=="winter_sports" and outer:
   polys=list(polygonize(unary_union(outer)))
   if polys:
    g=unary_union(polys)
    holes=list(polygonize(unary_union(inner))) if inner else []
    if holes:g=g.difference(unary_union(holes))
    if g.is_valid and not g.is_empty:return g
  return unary_union(lines) if lines else None
 return None
def named_polys(p):
 out=[]
 for e in p["elements"]:
  t=e.get("tags") or {}
  if t.get("landuse")!="winter_sports" or not t.get("name"):continue
  g=geom(e)
  if g is not None and g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty:out.append((e,g))
 return out
def aoi(polys):
 if not polys:return None
 g=unary_union([x[1] for x in polys]);m=transform(P.transform,g);buf=m.buffer(1000,quad_segs=64);b=transform(Q.transform,buf)
 if not g.is_valid or not m.is_valid or not buf.is_valid:raise ValueError("invalid_polygon_or_buffer")
 w,s,e,n=b.bounds
 return g,m,buf,b,(w,s,e,n),(s,w,n,e)
def norm(s):
 if not s:return ""
 s=unicodedata.normalize("NFKD",s);s="".join(c for c in s if not unicodedata.combining(c))
 return re.sub(r"\s+"," ",re.sub(r"[^a-z0-9]+"," ",s.lower())).strip()
def cat():
 sys.path.insert(0,str(ROOT/"backend"));from app.catalog import PISTES;return PISTES
def mkfeature(e,g,ev,method):
 t=e.get("tags") or {};m=transform(P.transform,g);length=float(m.length) if g.geom_type in ("LineString","MultiLineString") else None
 props={"osm_type":e.get("type"),"osm_id":e.get("id"),"name":t.get("name"),"landuse":t.get("landuse"),"aerialway":t.get("aerialway"),"piste_type":t.get("piste:type"),"geometry_source":"OSM","geometry_status":"OSM_COMMUNITY","license":LIC,"attribution":ATTR,"fetched_at":ev["fetched_at"],"sha256":ev["response_sha256"],"method":method,"positional_accuracy_m":None,"reviewer":None,"reviewed_at":None,"client_visibility_eligible":True,"official_boundary":False,"length_m_epsg25830":length,"length_plausible_screen":10<=length<=30000 if length is not None and t.get("piste:type") in TYPES else None,"vertical_drop_m":None,"vertical_drop_status":"AUSENTE_NO_VALIDATED_Z_OR_DEM"}
 return {"type":"Feature","id":f'{e["type"]}/{e["id"]}',"geometry":mapping(g),"properties":props}
def write(path,features,name,crs="EPSG:4326"):
 path.parent.mkdir(parents=True,exist_ok=True);b=(json.dumps({"type":"FeatureCollection","name":name,"crs":{"type":"name","properties":{"name":crs}},"attribution":ATTR,"license":LIC,"features":features},ensure_ascii=False,separators=(",",":"))+"\n").encode();path.write_bytes(b);return sha(b)
def inv(zone,p,ev,a):
 seen_geom=set();counts=defaultdict(lambda:{"with_name":0,"without_name":0,"total":0});fs=[];seen=set();dups=0
 for e in p["elements"]:
  t=e.get("tags") or {};cs=[]
  if t.get("landuse")=="winter_sports":cs.append("landuse=winter_sports")
  if "aerialway" in t:cs.append("aerialway=*")
  if t.get("piste:type") in TYPES:cs.append("piste:type="+t["piste:type"])
  if not cs:continue
  try:
   g=geom(e)
   if g is None or not g.is_valid or not transform(P.transform,g).intersects(a[2]):continue
  except Exception:continue
  ident=(e.get("type"),e.get("id"))
  if ident in seen:dups+=1;continue
  seen.add(ident)
  for c in cs:counts[c]["total"]+=1;counts[c]["with_name" if t.get("name") else "without_name"]+=1
  key=(tuple(cs),g.normalize().wkb)
  if key in seen_geom:dups+=1;continue
  seen_geom.add(key);fs.append(mkfeature(e,g,ev,"bbox from named OSM winter_sports polygon buffered 1000m EPSG:25830; Shapely metric intersection"))
 return dict(counts=dict(counts),features=fs,duplicates=dups)
def matches(zone,features,catalogue):
 ps=[p for p in catalogue if p.resort==zone];osm=[f for f in features if f["properties"].get("piste_type") in TYPES];by=defaultdict(list);cn=defaultdict(list)
 for f in osm:
  n=norm(f["properties"].get("name"))
  if n:by[n].append(f)
 for p in ps:cn[norm(p.name)].append(p)
 ok=[];amb=[];missing=[];used=set()
 for p in ps:
  n=norm(p.name);cs=by[n]
  if len(cs)==1 and len(cn[n])==1 and cs[0]["properties"].get("length_plausible_screen") is not False:
   ok.append({"piste_id":p.id,"catalogue_name":p.name,"osm_feature_id":cs[0]["id"],"method":"unique_exact_normalized_name","confidence":"candidate_requires_human_review"});used.add(cs[0]["id"])
  elif cs:amb.append({"piste_id":p.id,"name":p.name,"candidate_osm_ids":[x["id"] for x in cs],"reason":"ambiguous_no_forced_match"})
  else:missing.append({"piste_id":p.id,"name":p.name,"reason":"no_unique_exact_match_or_length_screen_failed"})
 return {"catalogue_total":len(ps),"matched":ok,"ambiguous":amb,"catalogue_without_geometry":missing,"geometries_without_piste":[{"osm_feature_id":f["id"],"name":f["properties"].get("name"),"piste_type":f["properties"].get("piste_type")} for f in osm if f["id"] not in used],"matched_count":len(ok),"coverage_percent":round(100*len(ok)/len(ps),2) if ps else None,"vertical_drop":"AUSENTE: no validated DEM/field elevations"}
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 ce,cp=fetch("control_baqueira",named("Baqueira"));cpoly=named_polys(cp)
 if not cpoly:raise RuntimeError("Known-domain control failed: Baqueira named winter_sports polygon absent.")
 catalogue=cat();reports={};queries=[ce]
 for zone,name in ZONES.items():
  ev,p=fetch("control_"+zone,named(name));queries.append(ev);poly=named_polys(p)
  pf=[mkfeature(e,g,ev,"named OSM winter_sports community area; not official boundary") for e,g in poly]
  pp=OUT/zone/"winter_sports_polygons.geojson";ph=write(pp,pf,name+" OSM winter_sports polygons")
  if not poly:
   reports[zone]={"status":"AUSENTE","cause":"Successful Overpass name query returned no named landuse=winter_sports polygon; no bbox or buffer can be derived under S4.","polygon_query":ev,"named_polygon_count":0,"bbox_wsen":None,"buffer_m":1000,"inventory":None,"match_report":matches(zone,[],catalogue),"polygon_geojson":str(pp.relative_to(ROOT)),"polygon_geojson_sha256":ph};continue
  g,m,buf,b,bbox,obbox=aoi(poly);ie,ip=fetch("inventory_"+zone,inventory(bbox));queries.append(ie);seen_geom=[]
  data=inv(zone,ip,ie,(g,m,buf,b,bbox,obbox));fs=data["features"]
  p1=OUT/zone/"inventory_EPSG4326.geojson";h1=write(p1,fs,name+" inventory EPSG:4326")
  f2=[{**f,"geometry":mapping(transform(P.transform,shape(f["geometry"])))} for f in fs];p2=OUT/zone/"inventory_EPSG25830.geojson";h2=write(p2,f2,name+" inventory EPSG:25830","EPSG:25830")
  bf=[{"type":"Feature","geometry":mapping(b),"properties":{"zone":zone,"buffer_m":1000,"geometry_source":"OSM","geometry_status":"OSM_COMMUNITY","license":LIC,"attribution":ATTR,"fetched_at":ev["fetched_at"],"sha256":ev["response_sha256"],"method":"polygon union -> EPSG:25830 -> buffer 1000m -> EPSG:4326","positional_accuracy_m":None,"reviewer":None,"reviewed_at":None}}]
  bp=OUT/zone/"aoi_buffer_1km.geojson";bh=write(bp,bf,name+" 1km buffer")
  reports[zone]={"status":"DESCARGADA" if fs else "AUSENTE","polygon_query":ev,"named_polygon_count":len(poly),"bbox_wsen":bbox,"bbox_south_west_north_east":obbox,"buffer_m":1000,"buffer_geojson":str(bp.relative_to(ROOT)),"buffer_sha256":bh,"inventory":{"query":ie,"raw_element_count":ie["raw_element_count"],"counts":data["counts"],"features":len(fs),"duplicates":data["duplicates"],"geojson_4326":str(p1.relative_to(ROOT)),"geojson_4326_sha256":h1,"geojson_25830":str(p2.relative_to(ROOT)),"geojson_25830_sha256":h2,"feature_list":fs},"match_report":matches(zone,fs,catalogue)}
 result={"mission":"S4","generated_at":now(),"status":"DISCOVERY_COMPLETE_WITH_AUSENTE_ZONES" if any(x["status"]=="AUSENTE" for x in reports.values()) else "DISCOVERY_COMPLETE","reference_point_owner_supplied":{"lat":42.77,"lon":-0.36,"crs":"EPSG:4326"},"zones_separate":True,"zone_selection":"NONE","control":{"name":"Baqueira Beret","status":"PASS","polygon_count":len(cpoly),"query":ce},"zones":reports,"queries":queries,"sources":{"license":LIC,"attribution":ATTR,"odbl_url":"https://opendatacommons.org/licenses/odbl/1-0/","osm_copyright":"https://www.openstreetmap.org/copyright","overpass_policy":"https://wiki.openstreetmap.org/wiki/Overpass_API","endpoints":ENDPOINTS,"prohibited_sources_used":[]},"method":{"bbox":"each zone's named OSM landuse=winter_sports polygon union","buffer":"1000m EPSG:25830","inventory":"bbox query then Shapely intersection with metric buffer","deduplication":"OSM identity and normalized geometry","length_screen_m":[10,30000],"vertical_drop":"AUSENTE without validated DEM/field data","matching":"unique exact normalized names only; ambiguous never forced"}}
 rp=OUT/"match_report.json";rp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
 manifest=yaml.safe_load(MF.read_text(encoding="utf-8"));manifest["osm_s4_discovery"]={"mission":"S4","generated_at":result["generated_at"],"status":result["status"],"license":LIC,"attribution":ATTR,"odbl_url":result["sources"]["odbl_url"],"overpass_policy":result["sources"]["overpass_policy"],"endpoints":ENDPOINTS,"prohibited_sources_used":[],"control":{"name":"Baqueira Beret","status":"PASS","polygon_count":len(cpoly),"query_sha256":ce["query_sha256"],"endpoint":ce["selected_endpoint"],"http_status":ce["http_status"],"bytes":ce["response_bytes"],"sha256":ce["response_sha256"],"raw_element_count":ce["raw_element_count"]},"zones":{},"match_report":str(rp.relative_to(ROOT)),"match_report_sha256":sha(rp.read_bytes())}
 for z,r in reports.items():
  e=r["polygon_query"];i=r.get("inventory");manifest["osm_s4_discovery"]["zones"][z]={"status":r["status"],"polygon_count":r["named_polygon_count"],"polygon_query":{k:e.get(k) for k in ("query_sha256","selected_endpoint","http_status","response_bytes","response_sha256","raw_element_count")},"bbox_wsen":r.get("bbox_wsen"),"buffer_m":r.get("buffer_m"),"inventory":({"query_sha256":i["query"]["query_sha256"],"endpoint":i["query"]["selected_endpoint"],"http_status":i["query"]["http_status"],"bytes":i["query"]["response_bytes"],"sha256":i["query"]["response_sha256"],"raw_element_count":i["raw_element_count"],"counts":i["counts"],"features":i["features"],"duplicates":i["duplicates"]} if i else None),"coverage_percent":r["match_report"]["coverage_percent"],"matched":r["match_report"]["matched_count"],"ambiguous":len(r["match_report"]["ambiguous"]),"catalogue_without_geometry":len(r["match_report"]["catalogue_without_geometry"]),"geometries_without_piste":len(r["match_report"]["geometries_without_piste"]),"polygon_geojson_sha256":r["polygon_geojson_sha256"]}
 MF.write_text(yaml.safe_dump(manifest,sort_keys=False,allow_unicode=True),encoding="utf-8")
 print(json.dumps({"status":result["status"],"control_polygons":len(cpoly),"zones":{z:{"status":r["status"],"polygon_count":r["named_polygon_count"],"bbox":r.get("bbox_wsen"),"counts":r.get("inventory",{}).get("counts",{}),"coverage_percent":r["match_report"]["coverage_percent"],"matched":r["match_report"]["matched_count"],"ambiguous":len(r["match_report"]["ambiguous"])} for z,r in reports.items()}},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
