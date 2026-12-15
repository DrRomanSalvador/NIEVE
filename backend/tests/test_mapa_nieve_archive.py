from app.mapa_nieve_archive import parse_mapa_archive_page, parse_mapa_article_pdf_url, _robots_allowed


def test_mapa_archive_page_finds_only_ebro_snow_articles():
    html = """
    <a href="art_datos.asp?articuloid=7&amp;codrevista=IMC">Hipsometría mediciones nivales Ebro : 12/03/2012</a>
    <a href="art_datos.asp?articuloid=8&amp;codrevista=IMC">Hipsometría mediciones nivales Ebro : 02/05/2012</a>
    <a href="art_datos.asp?articuloid=9&amp;codrevista=IMC">Hipsometría mediciones nivales Duero : 12/03/2012</a>
    <a href="art_datos.asp?articuloid=10&amp;codrevista=HTE">Hipsometría teledetección Ebro : 03/01/2012</a>
    """
    result = parse_mapa_archive_page(html, 56)
    assert len(result) == 3
    assert {item["report_type"] for item in result} == {"FIELD_MEASUREMENTS", "REMOTE_SENSING"}
    assert result[0]["page_found"] == 56
    assert any(item["report_date"] == "2012-03-12" for item in result)


def test_mapa_article_page_resolves_only_mapa_pdf_links():
    html = """
    <a href="/ministerio/pags/Biblioteca/Revistas/pdf_IMC/IMCG_2012_1Ebro.pdf">Artículo en PDF</a>
    <a href="https://example.com/other.pdf">Other PDF</a>
    """
    result = parse_mapa_article_pdf_url(html, "https://www.mapa.gob.es/biblioteca/articulos/art_datos.asp?articuloid=7&codrevista=IMC")
    assert result == "https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_IMC/IMCG_2012_1Ebro.pdf"


def test_mapa_robots_parser_honors_disallow():
    robots = "User-agent: *\nDisallow: /biblioteca/articulos/"
    assert _robots_allowed(robots, "https://www.mapa.gob.es/biblioteca/articulos/art_lista.asp") is False


def test_mapa_archive_parser_resolves_relative_article_links_to_library_path():
    html = '<a href="art_datos.asp?articuloid=7&amp;codrevista=IMC">Hipsometría mediciones nivales Ebro : 12/03/2012</a>'
    result = parse_mapa_archive_page(html, 56)
    assert result[0]["article_url"].startswith("https://www.mapa.gob.es/biblioteca/articulos/art_datos.asp")
