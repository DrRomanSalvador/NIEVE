import os
from fastapi import FastAPI,HTTPException,Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .catalog import PISTES
from .weather import forecast
from .engine import simulate,HORIZONS
app=FastAPI(title='NivoFormigal API',version='0.2.0',description='Experimental piste-scale snow continuity and ROS estimates.')
MODE=os.getenv('DATA_MODE','demo')
@app.get('/api/health')
def health(): return {'status':'ok','mode':MODE,'pistes_seeded':len(PISTES),'warning':'experimental; not for operational decisions'}
@app.get('/api/stations')
def stations(): return [{'id':'formigal','name':'Formigal','sectors':['Tres Hombres–Sextas','Izas–Sarrios','Anayet','Portalet']},{'id':'panticosa','name':'Panticosa','sectors':['Petrosos','Sabocos']}]
@app.get('/api/pistes')
def pistes(resort:str|None=None,sector:str|None=None):
 rows=PISTES
 if resort: rows=[p for p in rows if p.resort==resort.lower()]
 if sector: rows=[p for p in rows if p.sector.lower()==sector.lower()]
 return [{'id':p.id,'resort':p.resort,'sector':p.sector,'name':p.name,'difficulty':p.difficulty,'upper_m_approx':p.upper_m,'lower_m_approx':p.lower_m,'length_m_approx':p.length_m,'geometry':'synthetic_sector_proxy'} for p in rows]
@app.get('/api/predictions/{piste_id}')
async def prediction(piste_id:str,mode:str|None=Query(default=None,pattern='^(demo|open_meteo)$')):
 p=next((x for x in PISTES if x.id==piste_id),None)
 if p is None: raise HTTPException(404,'Unknown piste id')
 m=mode or MODE;coords={'formigal':(42.77,-.36),'panticosa':(42.70,-.28)}[p.resort]
 try: wx=await forecast(*coords,m)
 except Exception as e: raise HTTPException(502,'Weather provider error: '+type(e).__name__)
 return {'mode':m,'model':'NivoFusion-Pyrenees experimental 0.2','forecast_provider':'Open-Meteo' if m=='open_meteo' else 'synthetic demo','horizon_hours':HORIZONS,'result':simulate(p,wx,int(os.getenv('MONTE_CARLO_MEMBERS','500')))}
@app.get('/api/predictions')
async def all_predictions(resort:str=Query(pattern='^(formigal|panticosa)$'),mode:str|None=None):
 ps=[p for p in PISTES if p.resort==resort];items=[]
 for p in ps: items.append((await prediction(p.id,mode))['result'])
 return {'resort':resort,'mode':mode or MODE,'count':len(ps),'items':items}
@app.get('/')
def index(): return FileResponse(os.path.join(os.getenv('FRONTEND_DIR','/app/frontend'),'index.html'))
app.mount('/static',StaticFiles(directory=os.getenv('FRONTEND_DIR','/app/frontend')),name='static')
