from datetime import datetime,timezone,timedelta
import math,os,httpx
async def forecast(lat,lon,mode='demo'):
    if mode=='open_meteo':
        url=os.getenv('OPEN_METEO_BASE_URL','https://api.open-meteo.com/v1/forecast')
        params={'latitude':lat,'longitude':lon,'hourly':'temperature_2m,precipitation,rain,snowfall,wind_speed_10m,shortwave_radiation','forecast_days':14,'timezone':'UTC'}
        async with httpx.AsyncClient(timeout=25) as c: res=await c.get(url,params=params);res.raise_for_status();raw=res.json()['hourly']
        return [{'time':t,'temperature_c':raw['temperature_2m'][i],'precip_mm':raw['precipitation'][i],'rain_mm':raw['rain'][i],'snowfall_cm':raw['snowfall'][i],'wind_kmh':raw['wind_speed_10m'][i],'radiation_wm2':raw['shortwave_radiation'][i]} for i,t in enumerate(raw['time'])]
    now=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0);out=[]
    for h in range(336):
        phase=(h%96)/96*2*math.pi;temp=-3+4*math.sin(phase-math.pi/2)-.025*h/24;p=(1+1.5*math.sin(h/11)) if h%73<9 else 0
        temp+=2.5 if p else 0
        out.append({'time':(now+timedelta(hours=h)).isoformat(),'temperature_c':temp,'precip_mm':p,'rain_mm':p if temp>1 else 0,'snowfall_cm':p*1.1 if temp<=1 else 0,'wind_kmh':18+12*abs(math.sin(h/17)),'radiation_wm2':max(0,180*math.sin(phase))})
    return out
