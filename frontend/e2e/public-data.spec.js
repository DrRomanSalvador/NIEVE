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
    total_sources: 20, status_counts: {DISCOVERED:18,LISTA_SIN_CLAVE:1,SCHEMA_VALIDATED:1},
    notice: "Public availability does not itself establish commercial reuse rights.",
    sources: [
      {id:"COPERNICUS_CLMS_HR_WSI",products:[{id:"FSC_EUROPE_20M_DAILY_V2",resolution_m:20,temporal_extent:"2016-present"}]},
      {id:"EARTH_SEARCH_SENTINEL2_C1_L2A",status:"DISCOVERED",license_status:"OPEN_LEGAL_NOTICE_STAC_METADATA_CONFLICT_REVIEW_REQUIRED"},
      {id:"CNIG_MDT05",wcs:{coverage_id:"Elevacion25830_5"}},
      {id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",protocol:["WCS 1.0.0","WMS","ATOM"]},
      {id:"MITECO_ERHIN_GIS",coverage:"Cartografía oficial de pértigas, telenivómetros y subcuencas."},
      {id:"MITECO_ERHIN_EBRO_BHS",coverage:"Publicly listed hydrological seasons 2018-2019 through 2025-2026."},
      {id:"MITECO_ERHIN_VAFN_PYRENEES_1987_2021",coverage:"Pyrenees 1987-2021."},
      {id:"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",access:"Historical 2011-2014 reports; direct files unresolved."},
      {id:"MITECO_ERHIN_BOOK_1984_2008",coverage:"Spanish mountain ranges, 1984-2008."},
      {id:"MITECO_ERHIN_REPORT_2010_03_31",coverage:"31 March 2010; basin-scale ASTER report."}
    ]
  }));
  await page.route("**/api/v1/observations/aemet/stations", fulfill({
    status:"AVAILABLE",stations_returned:3,
    stations:[
      {station_id:"FORMIGAL_TEST",name:"Formigal Sarrios",province:"Huesca",elevation_m:1800},
      {station_id:"PANTICOSA_TEST",name:"Panticosa Petrosos",province:"Huesca",elevation_m:1850},
      {station_id:"UNRELATED",name:"Jaca",province:"Huesca",elevation_m:820}
    ]
  }));
  await page.route("**/api/v1/observations/aemet/mountain", fulfill({
    status:"AVAILABLE",
    observations:[
      {station_id:"formigal_sarrios",station_name:"Formigal Sarrios",resort:"formigal",elevation_m:1800,
       variable:"snow_depth",value_cm:67,value_semantics:"TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION",
       valid_at:"2026-12-21T08:00:00+00:00",measurement_support:"AEMET_NAMED_STATION"},
      {station_id:"panticosa_petrosos",station_name:"Panticosa Petrosos",resort:"panticosa",elevation_m:1850,
       variable:"snow_depth",value_cm:25,value_semantics:"TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION",
       valid_at:"2026-12-21T08:00:00+00:00",measurement_support:"AEMET_NAMED_STATION"}
    ],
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
  await page.route("**/api/v1/observations/erhin/national-vafn", fulfill({
    status:"AVAILABLE",source_page:60,
    spatial_support:"NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS",
    notice:"National total; not Pyrenees-only or piste-level.",
    snapshots:[
      {report_date:"2011-06-30",vafn_hm3:0.3,modelled_surface_km2:48386.9,contributions_hm3:24644.2},
      {report_date:"2012-06-02",vafn_hm3:32.8,modelled_surface_km2:48386.9,contributions_hm3:12629.7},
      {report_date:"2013-04-07",vafn_hm3:2654.3,modelled_surface_km2:48664.5,contributions_hm3:21281.2}
    ]
  }));
  await page.route("**/api/v1/observations/aramon/public-history/2015-12-26", fulfill({
    status:"PARSED",report_at_local:"2015-12-26T07:13:00+01:00",
    sectors:[{sector:"Anayet",snow_depth_min_cm:20,snow_depth_max_cm:40,snow_quality:"polvo-dura"}],
    visibility_reported:"buena",
    weather_by_elevation:[{elevation_m:1800,temperature_c:1,wind_speed_kmh:5}],
    lifts:[{name:"TS. SALLENT",status_code:"A",status:"OPEN"}],
    pistes:[{name:"ANAYET",status_code:"A",status:"OPEN"}],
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
  await page.route("**/api/v1/geospatial/icearagon/ski-stations", fulfill({
    status:"AVAILABLE",features_count:1,features:[],
    feature_type:"oma:OMA_Estaciones_esqui",source_crs:"urn:ogc:def:crs:EPSG::25830",
    notice:"Official ski-resort inventory only. It is not an individual piste/lift GIS."
  }));
  await page.route("**/api/v1/geospatial/erhin/inventory", fulfill({
    status:"AVAILABLE",datasets_discovered:4,datasets_parsed:2,datasets_blocked_by_robots:0,
    datasets:[
      {dataset:"ERHIN snow stakes",feature_count:113,status:"PARSED",crs:["EPSG:25830"]},
      {dataset:"ERHIN telenivometers",feature_count:11,status:"PARSED",crs:["EPSG:25830"]}
    ],
    notice:"Official geographic inventory only; not snow measurements."
  }));
  await page.route("**/api/v1/observations/erhin/legacy-historicals?max_reports=100", fulfill({
    status:"AVAILABLE",source_id:"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
    files_discovered:1,files_processed:1,files_parsed:1,files_not_selected_due_to_limit:0,
    basin_summaries:[{report_date:"2013-02-14",basin:"Gallego En Embalse De Bubal",vafn_hm3:12.3,snow_covered_area_km2:44.2,snowline_elevation_m:1800}],
    links:[{title:"Informe ERHIN 2013",url:"https://origin.miteco.gob.es/app/publicaciones/erhin-2013.pdf",kind:"DIRECT_REPORT"}],
    notice:"Only official portal links; robots.txt checked."
  }));
  await page.route("**/api/v1/geospatial/icearagon/wfs/catalogue", fulfill({
    status:"AVAILABLE",source_id:"ICEARAGON_WFS_CATALOGUE",
    feature_types_count:2,ski_related_candidates_count:1,
    feature_types:[{name:"oma:OMA_Estaciones_esqui",title:"Estaciones de esquí",default_crs:"EPSG:25830"}],
    ski_related_candidates:[{name:"ski:Pistas_esqui",classification:"CANDIDATE_REQUIRES_SCHEMA_AND_GEOMETRY_REVIEW"}],
    notice:"A candidate name is not certified piste geometry."
  }));
  await page.route("**/api/v1/geospatial/icearagon/services", fulfill({
    status:"AVAILABLE",source_id:"ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",
    download_status:"CATALOGUE_ONLY",
    services:{
      wcs_terrain:{status:"AVAILABLE",count:2,coverages:[{name:"MDT_5m",label:"Modelo Digital del Terreno 5 m"}]},
      wms_orthophoto_current:{status:"AVAILABLE",count:2},
      wms_orthophoto_historical:{status:"AVAILABLE",count:4},
      atom_download_catalogue:{status:"AVAILABLE",count:12,entries:[{title:"LiDAR 2016 Aragón"}]}
    },
    notice:"Catalogue only. No raster or LAS/LAZ payload has been downloaded."
  }));
  await page.route("**/api/v1/satellite/clms/hr-wsi/catalogue-files*", fulfill({
    status:"AVAILABLE",source_id:"COPERNICUS_CLMS_HR_WSI",
    catalogue_files_found:1,csv_catalogue_download_requires_auth:false,
    raster_download_status:"LISTA_SIN_CLAVE",
    catalogue_files:[{product_type:"FSC",product_name:"Fractional Snow Cover 20 m",display_name:"FSC 20 m CSV catalogue",
      file_size_bytes:1024,sha256_file_digest:"a".repeat(64),
      catalogue_file_url:"https://api.csv.dataspace.copernicus.eu/odata/v1/Csvs(1)/$value"}],
    notice:"CSV is metadata index; raster download requires CDSE credentials."
  }));

  await page.route("**/api/v1/satellite/sentinel2/public-snow-cover*", fulfill({
    status:"AVAILABLE",source_id:"EARTH_SEARCH_SENTINEL2_C1_L2A",item_id:"S2A_FORMIGAL_FIXTURE",
    acquired_at_utc:"2026-03-15T10:00:00Z",cloud_cover_percent:8,
    valid_land_fraction:.75,window_sha256:"a".repeat(64),
    ndsi_screening:{threshold:.4,fractional_snow_cover:.62},
    scl_product_classification:{snow_ice_fraction:.58}
  }));
  await page.goto("/");
  await page.locator('a[href="#data-tab"]').click();
  await expect(page.locator("#public-data-refresh")).toBeVisible();
  await expect(page.locator("#public-source-summary")).toContainText("20 fuentes en catálogo");
  await expect(page.locator("#public-data-cards")).toContainText("AEMET");
  await expect(page.locator("#public-data-cards")).toContainText("espesor total del manto nivoso");
  await expect(page.locator("#public-data-cards")).toContainText("67 cm");
  await expect(page.locator("#public-data-cards")).toContainText("25 cm");
  await expect(page.locator("#public-data-cards")).not.toContainText("nieve fresca en las 24 h previas");
  await expect(page.locator("#public-data-cards")).toContainText("SAIH Ebro");
  await expect(page.locator("#public-data-cards")).toContainText("ERHIN");
  await expect(page.locator("#public-data-cards")).toContainText("VAFN nacional histórico");
  await expect(page.locator("#public-data-cards")).toContainText(/2\.?654,3 hm³/);
  await expect(page.locator("#public-data-cards")).toContainText("cuatro sistemas montañosos");
  await expect(page.locator("#public-data-cards")).toContainText("Anayet");
  await expect(page.locator("#public-data-cards")).toContainText("VAFN modelado");
  await expect(page.locator("#public-data-cards")).toContainText("Aramón");
  await expect(page.locator("#public-data-cards")).toContainText("Meteorología reportada por cota");
  await expect(page.locator("#public-data-cards")).toContainText("TS. SALLENT");
  await expect(page.locator("#public-data-cards")).toContainText("ANAYET");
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
  await page.locator("#aemet-open-data-discover").click();
  await expect(page.locator("#aemet-open-data-results")).toContainText("FORMIGAL_TEST");
  await expect(page.locator("#aemet-open-data-results")).toContainText("PANTICOSA_TEST");
  await expect(page.locator("#aemet-open-data-results")).not.toContainText("UNRELATED");
  await page.locator("#mapa-archive-discover").click();
  await expect(page.locator("#mapa-archive-results")).toContainText("Hipsometría mediciones nivales Ebro");
  await expect(page.locator("#mapa-archive-results")).toContainText("PDFs descargados: 0");
  await page.locator("#erhin-basin-historicals").click();
  await expect(page.locator("#erhin-basin-historical-results")).toContainText("VAFN modelado: 264,6 hm³");
  await page.locator("#miteco-erhin-weekly").click();
  await expect(page.locator("#miteco-erhin-weekly-results")).toContainText("VAFN ASTER: 43,83 hm³");
  await page.locator("#miteco-erhin-gis-inventory").click();
  await expect(page.locator("#miteco-erhin-gis-inventory-results")).toContainText("113");
  await expect(page.locator("#miteco-erhin-gis-inventory-results")).toContainText("11");
  await page.locator("#miteco-legacy-archive").click();
  await expect(page.locator("#miteco-legacy-archive-results")).toContainText("Gallego En Embalse De Bubal");
  await expect(page.locator("#miteco-legacy-archive-results")).toContainText("Informe ERHIN 2013");
  await page.locator("#icearagon-services-discover").click();
  await expect(page.locator("#icearagon-services-results")).toContainText("Modelo Digital del Terreno 5 m");
  await expect(page.locator("#icearagon-services-results")).toContainText("CATALOGUE_ONLY");
  await page.locator("#icearagon-wfs-catalogue").click();
  await expect(page.locator("#icearagon-wfs-catalogue-results")).toContainText("ski:Pistas_esqui");
  await expect(page.locator("#icearagon-wfs-catalogue-results")).toContainText("CANDIDATE_REQUIRES_SCHEMA_AND_GEOMETRY_REVIEW");
  await page.locator("#clms-catalogue-discover").click();
  await expect(page.locator("#clms-catalogue-results")).toContainText("FSC 20 m CSV catalogue");
  await expect(page.locator("#clms-catalogue-results")).toContainText("LISTA_SIN_CLAVE");
  await page.locator("#sentinel2-public-snow-cover").click();
  await expect(page.locator("#sentinel2-public-snow-cover-results")).toContainText("S2A_FORMIGAL_FIXTURE");
  await expect(page.locator("#sentinel2-public-snow-cover-results")).toContainText("62%");
  await expect(page.locator("#sentinel2-public-snow-cover-results")).toContainText("58%");

  if (test.info().project.name === "chromium-mobile") {
    await page.screenshot({ path: test.info().outputPath("public-data-panel.png"), fullPage: true });
  }
});
