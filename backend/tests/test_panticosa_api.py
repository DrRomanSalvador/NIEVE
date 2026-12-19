from app import main


def test_panticosa_is_exposed_as_a_supported_resort_and_catalogue():
    stations = main.stations()
    assert {item["id"] for item in stations} == {"formigal", "panticosa"}
    assert main._piste("pan-102").resort == "panticosa"
    assert main._piste("pan-147").resort == "panticosa"
