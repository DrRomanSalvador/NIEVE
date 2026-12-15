const { test, expect } = require("@playwright/test");

test("P1 public data panel separates live stations, ERHIN history and official GIS", async ({ page }) => {
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/**", route => route.fulfill({
    status: 503, contentType: "application/json", body: JSON.stringify({detail:"CI fixture"})
  }));
  const fulfill = body => route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify(body)
  });
  await page.route("**/api/v1/sources/public", fulfill({
    total_sources: 22, status_counts: {DISCOVERED:21, LISTA_SIN_CLAVE:1},
    notice: "Public availability does not itself establish commercial reuse rights.",
    sources: [
      {id:"COPERNICUS_CLMS_HR_WSI",status:"LISTA_SIN_CLAVE",products:[{id:"FSC_EUROPE_20M_DAILY_V2",resolution_m:20,temporal_extent:"2016-present"}]},
      {id:"CNIG_MDT05",wcs:{coverage_id:"Elevacion25830_5"}},
      {id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",coverage:"WCS MDT, WMS ortofoto y ATOM"},
      {id:"MITECO_ERHIN_GIS",coverage:"Cartografía de pértigas, telenivómetros, subcuencas y glaciares",official_downloads:[{dataset:"ERHIN snow stakes",format:"SHP",url:"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=stakes.zip"}]},
      {id:"MITECO_ERHIN_EBRO_BHS_2025_2026",coverage:"Informes ASTER semanales de cuenca del Ebro 2025-2026"},
      {id:"MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",coverage:"Informes estacionales 2018-2026 en PDF y ZIP"},
      {id:"MITECO_ERHIN_PYRENEES_VAFN_1987_2021_GRAPH",coverage:"Gráfico VAFN histórico 1987-2021"},
      {id:"MITECO_ERHIN_BOOK_1984_2008",coverage:"Compendio técnico 1984-2008",url:"https://www.miteco.gob.es/content/dam/miteco/es/agua/Libro_ERHIN.pdf"},
      {id:"MITECO_ERHIN_REPORT_2010_03_31",coverage:"Informe ASTER 31 March 2010",url:"https://www.miteco.gob.es/content/dam/miteco/es/agua/Informe_2010.pdf"},
      {id:"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",coverage:"Portal de informes 2011-2014",url:"https://origin.miteco.gob.es/app/publicaciones/rev_numero.asp?codrevista=ERNE"},
      {id:"MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013",coverage:"National ERHIN VAFN snapshots 2011-2013",url:"https://www.miteco.gob.es/content/dam/miteco/es/calidad-y-evaluacion-ambiental/publicaciones/PAE_2012_completo_baja_tcm30-185199.pdf"}
    ]
  }));
  await page.route("**/api/v1/observations/aemet/mountain", fulfill({
    status:"NO_USABLE_STATION_OBSERVATIONS",observations:[],
    source_url:"https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2"
  }));
  await page.route("**/api/v1/observations/saih/telenivometers", fulfill({
    status:"AVAILABLE",stations:[{
      station_id:"N004",station_name:"Bachimaña",status:"NO_VALUES_REPORTED",
      observations:[{variable:"snow_depth",value:null,unit:"cm",status:"UNAVAILABLE"}]
    }]
  }));
  await page.route("**/api/v1/observations/erhin/field-campaigns", fulfill({
    campaigns:[{measured_at:"2014-03-14",observations:[{
      station_name:"Anayet",elevation_m:2250,snow_depth_cm:405,observation_status:"MEASURED",basin:"Gállego"
    }]}],
    basin_summaries:[{measured_at:"2014-03-14",basin:"Gállego",vafn_hm3:264.6,snow_covered_area_km2:229.2,snow_covered_percent:77.3}]
  }));
  await page.route("**/api/v1/observations/aramon/public-history/2015-12-26", fulfill({
    status:"PARSED",report_at_local:"2015-12-26T07:13:00+01:00",
    sectors:[{sector:"Anayet",snow_depth_min_cm:20,snow_depth_max_cm:40,snow_quality:"polvo-dura"}],
    operational_summary:{open_lifts:20,open_main_pistes:37,avalanche_risk_level:1},
    commercial_use_permitted:false
  }));
  await page.route("**/api/v1/observations/erhin/national-vafn", fulfill({
    status:"AVAILABLE",source_id:"MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013",
    spatial_support:"NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS",
    source_url:"https://www.miteco.gob.es/content/dam/miteco/es/calidad-y-evaluacion-ambiental/publicaciones/PAE_2012_completo_baja_tcm30-185199.pdf",
    notice:"National-scale model output; not Pyrenees-only or piste-level.",
    snapshots:[
      {report_date:"2011-06-30",modelled_surface_km2:48386.9,vafn_hm3:0.3,contributions_hm3:24644.2},
      {report_date:"2012-06-02",modelled_surface_km2:48386.9,vafn_hm3:32.8,contributions_hm3:12629.7},
      {report_date:"2013-04-07",modelled_surface_km2:48664.5,vafn_hm3:2654.3,contributions_hm3:21281.2}
    ]
  }));
  await page.route("**/api/v1/satellite/clms/hr-wsi/catalogue-files*", fulfill({
    status:"AVAILABLE",catalogue_files_found:1,
    notice:"CSV catalogue files are public metadata indexes.",
    catalogue_files:[{product_type:"FSC",display_name:"CLMS_FSC_catalogue.csv",file_size_bytes:1024,sha256_file_digest:"a".repeat(64),catalogue_file_url:"https://api.csv.dataspace.copernicus.eu/odata/v1/Csvs(csv-id-1)/$value"}]
  }));
  await page.route("**/api/v1/observations/erhin/historical-archive*", fulfill({
    status:"PARTIAL",source_id:"MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
    seasons_discovered:["2025-2026","2024-2025","2018-2019"],
    archives_found:3,archives_processed:3,archives_parsed:1,
    reports_processed:1,reports_parsed:1,reports_review_required:0,reports_unparsed:1,
    notice:"Historical basin-scale ASTER outputs only; chart history is not digitized.",
    reports:[{hydrological_year:"2025-2026",archive_url:"https://www.miteco.gob.es/content/dam/miteco/es/agua/ERHIN_Ebro_ASTER_21.pdf",
      basin_summaries:[{report_date:"2026-05-25",basin:"Gallego En Embalse De Bubal",vafn_hm3:43.83,
        snow_covered_area_km2:86.11,snowline_elevation_m:2174,mean_water_equivalent_mm:509.01}]}]
  }));

  await page.route("**/api/v1/observations/erhin/basin-historicals*", fulfill({
    status:"AVAILABLE",reports_processed:1,reports_parsed:1,
    notice:"Basin-scale ASTER outputs only.",
    reports:[{pdf_url:"https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_HTE/HTE_2012_1Enero.pdf",
      basin_summaries:[{report_date:"2012-01-03",basin:"Gállego en embalse de Búbal",vafn_hm3:264.6,snow_covered_area_km2:229.2,snow_covered_percent:77.3}]}]
  }));
  await page.route("**/api/v1/sources/mapa/nieve-archive*", fulfill({
    status:"COMPLETE_CATALOG_SCAN",pages_scanned:60,articles_found:1,pdfs_downloaded:0,
    notice:"Bibliography discovery only; PDFs not downloaded.",
    articles:[{report_date:"2012-03-12",report_type:"FIELD_MEASUREMENTS",
      title:"Hipsometría mediciones nivales Ebro : 12/03/2012",
      article_url:"https://www.mapa.gob.es/biblioteca/articulos/art_datos.asp?articuloid=7&codrevista=IMC",
      pdf_url:"https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_IMC/IMCG_2012_1Ebro.pdf"}]
  }));
  await page.route("**/api/v1/geospatial/icearagon/services*", fulfill({
    status:"PARTIAL",source_id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",
    download_status:"CATALOGUE_ONLY",
    services:{
      wcs_terrain:{status:"AVAILABLE",count:4,coverages:[
        {name:"MDT_5m",label:"Modelo Digital del Terreno 5 m"},
        {name:"MDT_20m",label:"Modelo Digital del Terreno 20 m"},
        {name:"Orientacion_20m",label:"Orientaciones 20 m"},
        {name:"Pendiente_20m",label:"Pendientes 20 m"}]},
      wms_orthophoto_current:{status:"AVAILABLE",count:1,layers:[{name:"ortofoto_2025",title:"Ortofoto reciente"}]},
      wms_orthophoto_historical:{status:"AVAILABLE",count:1,layers:[{name:"ortofoto_2018",title:"Ortofoto histórica"}]},
      atom_download_catalogue:{status:"AVAILABLE",count:1,entries:[{title:"LiDAR Aragón",updated:"2025-01-01",link:"https://icearagon.aragon.es/downloads/lidar.zip"}]}
    },
    notice:"Catalogue metadata only; no raster or LiDAR payloads downloaded."
  }));
  await page.route("**/api/v1/geospatial/icearagon/ski-stations", fulfill({
    status:"AVAILABLE",features_count:1,features:[],
    feature_type:"oma:OMA_Estaciones_esqui",source_crs:"urn:ogc:def:crs:EPSG::25830",
    notice:"Official ski-resort inventory only. It is not an individual piste/lift GIS."
  }));

  await page.goto("/");
  await page.locator('a[href="#data-tab"]').click();
  await expect(page.locator("#public-data-refresh")).toBeVisible();
  await expect(page.locator("#public-data-cards")).toContainText("AEMET");
  await expect(page.locator("#public-data-cards")).toContainText("18 fuentes en catálogo");
  await expect(page.locator("#public-data-cards")).toContainText("SAIH Ebro");
  await expect(page.locator("#public-data-cards")).toContainText("ERHIN");
  await expect(page.locator("#public-data-cards")).toContainText("Anayet");
  await expect(page.locator("#public-data-cards")).toContainText("VAFN modelado");
  await expect(page.locator("#public-data-cards")).toContainText("Aramón");
  await expect(page.locator("#public-data-cards")).toContainText("ICEARAGON");
  await expect(page.locator("#public-data-cards")).toContainText("MITECO ERHIN");
  await expect(page.locator("#public-data-cards")).toContainText("20–40 cm");
  await expect(page.locator("#public-data-cards")).toContainText("Sin valor publicado");
  const bachimana = page.locator(".public-data-station").filter({hasText:"Bachimaña"});
  await expect(bachimana).toContainText("Sin valor publicado");
  await expect(bachimana).not.toContainText("0 cm");
  await page.locator("#mapa-archive-discover").click();
  await expect(page.locator("#mapa-archive-results")).toContainText("Hipsometría mediciones nivales Ebro");
  await expect(page.locator("#mapa-archive-results")).toContainText("PDFs descargados: 0");
  await page.locator("#erhin-basin-historicals").click();
  await expect(page.locator("#erhin-basin-historical-results")).toContainText("VAFN modelado: 264,6 hm³");
  await page.locator("#miteco-erhin-historical-archive").click();
  await expect(page.locator("#miteco-erhin-historical-archive-results")).toContainText("2024-2025");
  await expect(page.locator("#miteco-erhin-historical-archive-results")).toContainText("VAFN ASTER: 43,83 hm³");
  await page.locator("#icearagon-services-discover").click();
  await expect(page.locator("#icearagon-services-results")).toContainText("Modelo Digital del Terreno 5 m");
  await expect(page.locator("#icearagon-services-results")).toContainText("Ortofoto reciente");
  await expect(page.locator("#icearagon-services-results")).toContainText("LiDAR Aragón");
  await page.locator("#clms-catalogue-discover").click();
  await expect(page.locator("#clms-catalogue-results")).toContainText("CLMS_FSC_catalogue.csv");
  await expect(page.locator("#clms-catalogue-results")).toContainText("Descargar índice CSV público");
  await page.locator("#miteco-national-vafn").click();
  await expect(page.locator("#miteco-national-vafn-results")).toContainText("2.654,3 hm³");
  await expect(page.locator("#miteco-national-vafn-results")).toContainText("NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS");
});
