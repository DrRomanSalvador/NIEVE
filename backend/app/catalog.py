"""147-entry piste inventory for Formigal and Panticosa.

Names and difficulty are transcribed from the public Aramon snow report.
The numeric elevations in RAW are unverified legacy model proxies only. They
are not surveyed piste elevations, certified topographic elevations, or
verified sector measurements. They remain internal model inputs and must not
be represented as measured/documented catalogue elevations.
No lengths or GPS geometries are available.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Piste:
    id: str
    resort: str
    sector: str
    name: str
    difficulty: str
    upper_m: int
    lower_m: int
    length_m: int | None = None
    synthetic_geometry: bool = True
    name_source: str = "aramon_public_snow_report"
    difficulty_source: str = "aramon_public_snow_report"
    elevation_status: str = "unverified_sector_proxy"
    geometry_status: str = "not_available"

# (resort, sector, name, difficulty, unverified internal altitude proxies; NOT topographic elevations)
RAW = [
# Formigal — Sextas/Tres Hombres (22)
('formigal','Tres Hombres–Sextas','Selva','green',2220,1500),
('formigal','Tres Hombres–Sextas','Sextas','green',1600,1500),
('formigal','Tres Hombres–Sextas','Enlace Cantal','blue',1900,1650),
('formigal','Tres Hombres–Sextas','Entrenamientos','blue',1900,1600),
('formigal','Tres Hombres–Sextas','Peñablanca','blue',1900,1550),
('formigal','Tres Hombres–Sextas','Pista de Enrique','blue',1900,1550),
('formigal','Tres Hombres–Sextas','Río','blue',1800,1500),
('formigal','Tres Hombres–Sextas','Snow Park Cantal Azul','blue',1900,1650),
('formigal','Tres Hombres–Sextas','Bosque','red',2220,1550),
('formigal','Tres Hombres–Sextas','Descenso','red',2220,1500),
('formigal','Tres Hombres–Sextas','Desvío del Fuentes','red',2000,1600),
('formigal','Tres Hombres–Sextas','El Furco','red',1900,1550),
('formigal','Tres Hombres–Sextas','Estadium','red',1900,1600),
('formigal','Tres Hombres–Sextas','Las Fuentes','red',1900,1600),
('formigal','Tres Hombres–Sextas','Pala del Furco','red',2000,1600),
('formigal','Tres Hombres–Sextas','Pista del Agua','red',1900,1550),
('formigal','Tres Hombres–Sextas','Tosquera','red',2050,1650),
('formigal','Tres Hombres–Sextas','Tres Hombres','red',2220,1750),
('formigal','Tres Hombres–Sextas','La Catarreta','black',2220,1750),
('formigal','Tres Hombres–Sextas','Las Lomas','black',2100,1750),
('formigal','Tres Hombres–Sextas','Tubo Crestas','black',2220,1750),
('formigal','Tres Hombres–Sextas','Tubo de Tosquera','black',2220,1750),
# Formigal — Izas/Sarrios (34)
('formigal','Izas–Sarrios','Crono Slalom','blue',2200,1800),
('formigal','Izas–Sarrios','Izas','blue',2050,1800),
('formigal','Izas–Sarrios','Nido','blue',2000,1800),
('formigal','Izas–Sarrios','Pico Royo','blue',2200,1800),
('formigal','Izas–Sarrios','Sarrios','blue',2050,1800),
('formigal','Izas–Sarrios','Valle de Izas','blue',2100,1800),
('formigal','Izas–Sarrios','Arandanos','red',2150,1800),
('formigal','Izas–Sarrios','Boarder Cross','red',2150,1800),
('formigal','Izas–Sarrios','Collado','red',2200,1800),
('formigal','Izas–Sarrios','Collado II','red',2200,1800),
('formigal','Izas–Sarrios','Escarra','red',2200,1800),
('formigal','Izas–Sarrios','Estadium Huegas','red',2200,1800),
('formigal','Izas–Sarrios','Funny track','red',2150,1800),
('formigal','Izas–Sarrios','Huegas','red',2200,1800),
('formigal','Izas–Sarrios','La Ralla','red',2200,1800),
('formigal','Izas–Sarrios','Lanuza','red',2150,1800),
('formigal','Izas–Sarrios','Minutar','red',2200,1800),
('formigal','Izas–Sarrios','Pala Escarra','red',2200,1800),
('formigal','Izas–Sarrios','Snow Park Cantal Roja','red',2100,1800),
('formigal','Izas–Sarrios','Tobogán Huegas','red',2200,1800),
('formigal','Izas–Sarrios','Tubo Lanuza','red',2150,1800),
('formigal','Izas–Sarrios','El tubo','black',2200,1900),
('formigal','Izas–Sarrios','La Canal','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Collado','black',2200,1800),
('formigal','Izas–Sarrios','Tubo del Pino','black',2100,1800),
('formigal','Izas–Sarrios','Tubo Escarra Inf.','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Escarra Sup.','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Inferior','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Mirador','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Sarrios','black',2200,1800),
('formigal','Izas–Sarrios','Tubo Superior','black',2200,1800),
('formigal','Izas–Sarrios','TuboMinutar','black',2200,1800),
('formigal','Izas–Sarrios','Chinepros','itinerary',2200,1800),
('formigal','Izas–Sarrios','Las Saleras','itinerary',2200,1800),
# Formigal — Anayet (29)
('formigal','Anayet','Debutantes Anayet','green',1900,1750),
('formigal','Anayet','El Enlace','green',1900,1750),
('formigal','Anayet','Snowy','green',1900,1750),
('formigal','Anayet','Anayet','blue',2200,1750),
('formigal','Anayet','Culivillas','blue',2200,1750),
('formigal','Anayet','El Garmet','blue',2200,1750),
('formigal','Anayet','La Carbonera','blue',2200,1750),
('formigal','Anayet','La Escollera','blue',2200,1750),
('formigal','Anayet','La Glera','blue',2200,1750),
('formigal','Anayet','La Mina','blue',2200,1750),
('formigal','Anayet','Pastores','blue',2200,1750),
('formigal','Anayet','El Solano','red',2200,1750),
('formigal','Anayet','Lapazuso','red',2200,1750),
('formigal','Anayet','Las Arroyetas','red',2200,1750),
('formigal','Anayet','Midi','red',2200,1750),
('formigal','Anayet','Pipos','red',2200,1750),
('formigal','Anayet','Brocuso','black',2200,1750),
('formigal','Anayet','El Paco','black',2200,1750),
('formigal','Anayet','Escarrilla','black',2200,1750),
('formigal','Anayet','La Foratata','black',2200,1750),
('formigal','Anayet','Las Hayas','black',2200,1750),
('formigal','Anayet','Las Masacuas','black',2200,1750),
('formigal','Anayet','Las Peirinas','black',2200,1750),
('formigal','Anayet','Ministerio','black',2200,1750),
('formigal','Anayet','Pecariza','black',2200,1750),
('formigal','Anayet','Tubo de Anayet','black',2200,1750),
('formigal','Anayet','Tubo la glera','black',2200,1750),
('formigal','Anayet','Arrigal','itinerary',2200,1750),
('formigal','Anayet','Garmo la Mina','itinerary',2200,1750),
# Formigal — Portalet (16)
('formigal','Portalet','Batallero','blue',2200,1750),
('formigal','Portalet','Rinconada','blue',2200,1750),
('formigal','Portalet','Rododendros','blue',2200,1750),
('formigal','Portalet','Corona','red',2200,1750),
('formigal','Portalet','Espelunciecha','red',2200,1750),
('formigal','Portalet','Vacarizal','red',2200,1750),
('formigal','Portalet','Bocalé','black',2200,1750),
('formigal','Portalet','Canal Roya','black',2200,1750),
('formigal','Portalet','Cubilaret','black',2200,1750),
('formigal','Portalet','El Ibon','black',2200,1750),
('formigal','Portalet','El Infierno','black',2200,1750),
('formigal','Portalet','El Petruso','black',2200,1750),
('formigal','Portalet','Grallera','black',2200,1750),
('formigal','Portalet','La Cueva','black',2200,1750),
('formigal','Portalet','La Losa','black',2200,1750),
('formigal','Portalet','Las Corbas','black',2200,1750),
# Panticosa — Sabocos (16)
('panticosa','Sabocos','Cuartalé','blue',2100,1850),
('panticosa','Sabocos','Faceras','blue',2100,1850),
('panticosa','Sabocos','Marmotas','blue',2100,1850),
('panticosa','Sabocos','Martín Belio','blue',2100,1850),
('panticosa','Sabocos','Napazal','blue',2100,1850),
('panticosa','Sabocos','O\'fonil','blue',2100,1850),
('panticosa','Sabocos','Pista del Bolo','blue',2100,1850),
('panticosa','Sabocos','Sabocos','blue',2100,1850),
('panticosa','Sabocos','Senderos','blue',2100,1850),
('panticosa','Sabocos','Ibón','red',2100,1850),
('panticosa','Sabocos','La Ripera','red',2100,1850),
('panticosa','Sabocos','Los Asnos','red',2100,1850),
('panticosa','Sabocos','Peña Blanca','red',2100,1850),
('panticosa','Sabocos','Tendeñera','red',2100,1850),
('panticosa','Sabocos','Surferos','black',2100,1850),
('panticosa','Sabocos','Valle de Tena','black',2100,1850),
# Panticosa — Petrosos (30)
('panticosa','Petrosos','Argualas','green',1900,1500),
('panticosa','Petrosos','Chiquitines','green',1650,1500),
('panticosa','Petrosos','Debutantes','green',1650,1500),
('panticosa','Petrosos','Debutantes II','green',1650,1500),
('panticosa','Petrosos','Edelweiss','green',1650,1500),
('panticosa','Petrosos','Yanel','green',1900,1500),
('panticosa','Petrosos','Fobas del Pueyo','blue',1900,1650),
('panticosa','Petrosos','Fobas I','blue',1900,1650),
('panticosa','Petrosos','Fobas II','blue',1950,1650),
('panticosa','Petrosos','Funny Track','blue',1900,1650),
('panticosa','Petrosos','Garmo Negro','blue',2000,1650),
('panticosa','Petrosos','Hoz de Jaca','blue',1900,1500),
('panticosa','Petrosos','Los Corzos','blue',1900,1650),
('panticosa','Petrosos','Petrosos','blue',1900,1650),
('panticosa','Petrosos','Estrimal','red',1850,1500),
('panticosa','Petrosos','Fora O\'Maduro','red',1900,1650),
('panticosa','Petrosos','Mandilar','red',2200,1750),
('panticosa','Petrosos','Mazaranuala','red',1900,1650),
('panticosa','Petrosos','Pala del Pino','red',2100,1750),
('panticosa','Petrosos','Pala Fobas I','red',1950,1650),
('panticosa','Petrosos','Pala Fobas II','red',1950,1650),
('panticosa','Petrosos','Pala Petrosos','red',1900,1650),
('panticosa','Petrosos','Selva Verde','red',1900,1550),
('panticosa','Petrosos','Stadium','red',1900,1650),
('panticosa','Petrosos','Tozal','red',1900,1650),
('panticosa','Petrosos','Zorros','red',1900,1650),
('panticosa','Petrosos','La Travenosa','black',1900,1650),
('panticosa','Petrosos','Tubo de Mandilar','black',2200,1900),
('panticosa','Petrosos','Tubo del Espejo','black',1900,1650),
('panticosa','Petrosos','El Bosque','itinerary',1900,1500),
]

PISTES = [Piste(f"{resort[:3]}-{i:03d}", resort, sector, name, difficulty, upper, lower)
          for i, (resort, sector, name, difficulty, upper, lower) in enumerate(RAW, 1)]


# Reconciled against the official Aramón 2026/27 piste report on 2026-12-19.
# Counts are inventory totals, not a claim that all piste geometry/elevations are known.
PISTES_CATALOG_METADATA = {
    "source": "ARAMON_OFFICIAL_PISTE_REPORT",
    "source_url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=3",
    "checked_at": "2026-12-19",
    "official_total": 147,
    "official_by_resort": {"formigal": 101, "panticosa": 46},
    "catalog_total": len(PISTES),
    "catalog_by_resort": {
        resort: sum(1 for piste in PISTES if piste.resort == resort)
        for resort in ("formigal", "panticosa")
    },
    "official_difficulty_totals": {"green": 11, "blue": 40, "red": 50, "black": 41, "itinerary": 5},
    "catalog_difficulty_totals": {
        difficulty: sum(1 for piste in PISTES if piste.difficulty == difficulty)
        for difficulty in ("green", "blue", "red", "black", "itinerary")
    },
    "inventory_count_match": len(PISTES) == 147
        and sum(1 for piste in PISTES if piste.resort == "formigal") == 101
        and sum(1 for piste in PISTES if piste.resort == "panticosa") == 46
        and {
            difficulty: sum(1 for piste in PISTES if piste.difficulty == difficulty)
            for difficulty in ("green", "blue", "red", "black", "itinerary")
        } == {"green": 11, "blue": 40, "red": 50, "black": 41, "itinerary": 5},
}
