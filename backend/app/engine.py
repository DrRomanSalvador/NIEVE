import numpy as np
HORIZONS={'24h':24,'48h':48,'72h':72,'7d':168,'14d':336}
def sigmoid(x): return 1/(1+np.exp(-np.clip(x,-30,30)))
def simulate(piste,weather,members=500,seed=17):
    rng=np.random.default_rng(seed+sum(map(ord,piste.id)));n=min(len(weather),336)
    if not n: raise ValueError('empty weather horizon')
    alt=(piste.upper_m+piste.lower_m)/2;swe=np.clip(rng.normal(220+max(0,alt-1600)*.45,75,members),20,650);density=np.clip(rng.normal(.34,.045,members),.22,.48);ros_cum=np.zeros(members);melt_cum=np.zeros(members);out={}
    for h,w in enumerate(weather[:n]):
        t=float(w['temperature_c'])-.0065*(alt-1900);tm=t+rng.normal(0,.9,members);prec=max(0,float(w.get('precip_mm',0)));rain=max(0,float(w.get('rain_mm',0)));snow=max(0,float(w.get('snowfall_cm',0)))
        solid=snow*10*density if snow>0 else prec*sigmoid((1-tm)*1.8);liquid=np.maximum(0,prec-solid)
        melt=np.minimum(np.maximum(0,tm)*.055+max(0,float(w.get('radiation_wm2',0)))*.000035,4);ros=(rain+liquid)*np.clip(swe/100,0,1.5);swe=np.maximum(0,swe+solid-melt);ros_cum+=ros;melt_cum+=melt
        hour=h+1
        if hour in HORIZONS.values():
            key=next(k for k,v in HORIZONS.items() if v==hour);depth=swe*10/np.maximum(100,density*1000);exposure=max(0,(1900-piste.lower_m)/500);required=18+7*exposure+max(0,piste.length_m-1500)/1500*2;cont=np.clip(sigmoid((depth-required)/5)*np.exp(-ros_cum/160),0,1);risk=sigmoid((ros_cum-8)/5)
            out[key]={'swe_mm':{'p10':float(np.percentile(swe,10)),'p50':float(np.percentile(swe,50)),'p90':float(np.percentile(swe,90))},'snow_depth_cm':{'p10':float(np.percentile(depth,10)),'p50':float(np.percentile(depth,50)),'p90':float(np.percentile(depth,90))},'physical_continuity_probability':float(np.mean(cont)),'ros_risk_index':float(np.mean(risk)),'melt_mm_median':float(np.median(melt_cum)),'uncertainty':'high' if hour>72 else 'moderate'}
    return {'piste_id':piste.id,'piste_name':piste.name,'resort':piste.resort,'sector':piste.sector,'difficulty':piste.difficulty,'synthetic_geometry':piste.synthetic_geometry,'initial_swe':'unobserved_prior','horizons':out,'operational_open_probability':None,'operational_status':'unknown_no_official_feed'}
