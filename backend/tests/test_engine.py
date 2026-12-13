from app.catalog import PISTES
from app.engine import simulate,HORIZONS
def test_catalog_scope_and_size():
 assert {p.resort for p in PISTES}=={'formigal','panticosa'};assert len(PISTES)>=50
def test_five_horizons_and_operational_separation():
 wx=[{'temperature_c':-4,'precip_mm':0,'rain_mm':0,'snowfall_cm':0,'radiation_wm2':0} for _ in range(336)];r=simulate(PISTES[0],wx,80)
 assert set(r['horizons'])==set(HORIZONS);assert r['operational_open_probability'] is None
 for h in r['horizons'].values(): assert 0<=h['physical_continuity_probability']<=1 and 0<=h['ros_risk_index']<=1
def test_rain_on_snow_risk_rises():
 p=PISTES[0];dry=[{'temperature_c':-2,'precip_mm':0,'rain_mm':0,'snowfall_cm':0,'radiation_wm2':0} for _ in range(24)];wet=[{'temperature_c':3,'precip_mm':8,'rain_mm':8,'snowfall_cm':0,'radiation_wm2':80} for _ in range(24)]
 assert simulate(p,wet,200)['horizons']['24h']['ros_risk_index']>simulate(p,dry,200)['horizons']['24h']['ros_risk_index']
