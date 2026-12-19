from app.aemet_daily_history import parse_daily_history_html


def test_parse_aemet_daily_history_keeps_nulls_and_returns_latest_seven_in_chronological_order():
    rows = []
    for day in range(1, 9):
        rows.append(
            "<tr><td>%02d dic. 2026</td><td>2.5(14:00)</td><td>-1.0(06:00)</td>"
            "<td>0.7</td><td>35(15:00)</td><td>22(15:00)</td><td>1.2</td>"
            "<td>0.0</td><td>0.2</td><td>0.5</td><td>0.5</td></tr>" % day
        )
    html = "<html><table><tbody>" + "".join(rows) + "</tbody></table></html>"
    parsed = parse_daily_history_html(html, limit=7)
    assert len(parsed) == 7
    assert parsed[0]["date"] == "2026-12-02"
    assert parsed[-1]["date"] == "2026-12-08"
    assert parsed[-1]["tmax_c"] == 2.5
    assert parsed[-1]["precipitation_00_24_mm"] == 1.2
    assert parsed[-1]["temporal_resolution"] == "daily"


def test_parse_aemet_daily_history_does_not_convert_missing_values_to_zero():
    html = (
        "<table><tr><td>19 dic. 2026</td><td>-</td><td>—</td><td></td>"
        "<td>-</td><td>-</td><td>-</td><td>-</td><td>-</td><td>-</td><td>-</td></tr></table>"
    )
    parsed = parse_daily_history_html(html)
    assert len(parsed) == 1
    assert parsed[0]["tmax_c"] is None
    assert parsed[0]["tmin_c"] is None
    assert parsed[0]["precipitation_00_24_mm"] is None
