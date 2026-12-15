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
    total_sources: 19, status_counts: {DISCOVERED:18,LISTA_SIN_CLAVE:1},
    notice: "Public availability does not itself establish commercial reuse rights.",
    sources: [
      {id:"COPERNICUS_CLMS_HR_WSI",products:[{id:"FSC_EUROPE_20M_DAILY_V2",resolution_m:20,temporal_extent:"2016-present"}]},
      {id:"CNIG_MDT05",wcs:{coverage_id:"Elevacion25830_5"}},
      {id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",coverage:"WCS MDT, WMS ortofoto y ATOM"},
      {id:"MITECO_ERHIN_GIS",coverage:"Cartografía oficial de pértigas, telenivómetros y subcuencas."},
      {id:"MITECO_ERHIN_EBRO_BHS",coverage:"Publicly listed hydrological seasons 2018-2019 through 2025-2026."},
      {id:"MITECO_ERHIN_VAFN_PYRENEES_1987_2021",coverage:"Pyrenees 1987-2021."},
      {id:"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",access:"Historical 2011-2014 reports; direct files unresolved."},
      {id:"MITECO_ERHIN_BOOK_1984_2008",coverage:"Spanish mountain ranges, 1984-2008."},
      {id:"MITECO_ERHIN_REPORT_2010_03_31",coverage:"31 March 2010; basin-scale ASTER report."}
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
  await page.route("**/api/v1/observations/erhin/ebro-weekly*", fulfill({
    status:"AVAILABLE",source_id:"MITECO_ERHIN_EBRO_BHS",seasons_discovered:["2018-2019","2019-2020","2020-2021","2021-2022","2022-2023","2023-2024","2024-2025","2025-2026"],archives_processed:1,archives_parsed:1,
    reports_found:1,reports_processed:1,reports_parsed:1,
    notice:"Historical basin-scale ASTER model outputs only.",
    reports:[{report_date:"2026-05-25",status:"PARSED",basin_summaries:[{
      basin:"Gallego En Embalse De Bubal",report_date:"2026-05-25",vafn_hm3:43.83,
      snow_covered_area_km2:86.11,snowline_elevation_m:2174,mean_water_equivalent_mm:509.01
    }]}]
  }));
  await page.route("**/api/v1/observations/erhin/book-1984-2008", fulfill({
    status:"PARSED",source_id:"MITECO_ERHIN_BOOK_1984_2008",report_date:"2007-04-23",
    pdf_page_count:237,pdf_sha256:"fixture-sha256",
    basin_catalogue:[{river_or_basin:"Gállego",closure_station:"E. de Búbal",basin_area_km2:295.1,mean_elevation_m:1940}],
    historical_campaigns:[{basin:"Gállego en E. de Búbal",report_date:"2007-04-23",
      snow_covered_area_km2:129.8,snow_covered_percent:44.0,relative_density_mean_reported:0.4,vafn_hm3:79.3}],
    historical_graph_references:[{printed_page:59,period:"1950/51-2005/06",metric:"Precipitación anual",numeric_values_digitized:false}],
    notice:"ASTER model output with field and satellite support; basin scale."
  }));
  await page.route("**/api/v1/observations/erhin/book-1984-2008", fulfill({
    status:"PARSED",source_id:"MITECO_ERHIN_BOOK_1984_2008",report_date:"2007-04-23",
    pdf_page_count:237,pdf_sha256:"a".repeat(64),
    historical_campaigns:[
      {basin:"Gállego en E. de Búbal",report_date:"2007-04-23",vafn_hm3:79.3,
       snow_covered_area_km2:129.8,snow_covered_percent:44.0,relative_density_mean_reported:0.4},
      {basin:"Aragón en E. de Yesa",report_date:"2007-04-23",vafn_hm3:56.2,
       snow_covered_area_km2:150.7,snow_covered_percent:7.0,relative_density_mean_reported:0.5}
    ],
    basin_catalogue:[{river_or_basin:"Gállego",closure_station:"E. de Búbal",basin_area_km2:295.1,mean_elevation_m:1940}],
    historical_graph_references:[{printed_page:68,period:"2002/03-2006/07",metric:"VAFN evolution",numeric_values_digitized:false}],
    notice:"Basin-scale ASTER model outputs, not piste-level measurements. ND remains null."
  }));
  await page.route("**/api/v1/geospatial/icearagon/services", fulfill({
    status:"PARTIAL",source_id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",download_status:"CATALOGUE_ONLY",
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
  await expect(page.locator("#public-source-summary")).toContainText("19 fuentes en catálogo");
  await expect(page.locator("#public-data-cards")).toContainText("AEMET");
  await expect(page.locator("#public-data-cards")).toContainText("SAIH Ebro");
  await expect(page.locator("#public-data-cards")).toContainText("ERHIN");
  await expect(page.locator("#public-data-cards")).toContainText("Anayet");
  await expect(page.locator("#public-data-cards")).toContainText("VAFN modelado");
  await expect(page.locator("#public-data-cards")).toContainText("Aramón");
  await expect(page.locator("#public-data-cards")).toContainText("ICEARAGON");
  await expect(page.locator("#public-data-cards")).toContainText("MITECO ERHIN");
  await expect(page.locator("#public-data-cards")).toContainText("Pértigas SHP");
  await expect(page.locator("#public-data-cards")).toContainText("Glaciares GML");
  await expect(page.locator("#public-data-cards")).toContainText("Abrir libro histórico");
  await expect(page.locator("#public-data-cards")).toContainText("Abrir informe");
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
  await page.locator("#miteco-erhin-book-parse").click();
  await expect(page.locator("#miteco-erhin-book-results")).toContainText("VAFN ASTER: 79,3 hm³");
  await expect(page.locator("#miteco-erhin-book-results")).toContainText("cota media 1.940 m");
  await expect(page.locator("#miteco-erhin-book-results")).toContainText("valores no digitalizados");
  await page.locator("#miteco-erhin-weekly").click();
  await expect(page.locator("#miteco-erhin-weekly-results")).toContainText("VAFN ASTER: 43,83 hm³");
  await page.locator("#miteco-erhin-book-parse").click();
  await expect(page.locator("#miteco-erhin-book-results")).toContainText("Gállego en E. de Búbal");
  await expect(page.locator("#miteco-erhin-book-results")).toContainText("79,3 hm³");
  await page.locator("#icearagon-services-discover").click();
  await expect(page.locator("#icearagon-services-results")).toContainText("Modelo Digital del Terreno 5 m");
  await expect(page.locator("#icearagon-services-results")).toContainText("Ortofoto reciente");
  await expect(page.locator("#icearagon-services-results")).toContainText("LiDAR Aragón");
});
