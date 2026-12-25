"""Tests for feature property extraction."""

from __future__ import annotations

from types import SimpleNamespace

from nspd_mcp.infrastructure.feature_extractor import extract_feature, human_properties


class _Options:
    def __init__(self, data: dict, human: dict | None = None) -> None:
        self._data = data
        self._human = human if human is not None else {}

    def model_dump(self) -> dict:
        return dict(self._data)

    def model_dump_human_readable(self) -> dict:
        return dict(self._human)


def _feature(
    *,
    options: _Options,
    category_name: str = "Земельные участки ЕГРН",
    geometry_type: str = "Polygon",
    cast_to=None,
):
    feat = SimpleNamespace(
        properties=SimpleNamespace(options=options, category_name=category_name),
        geometry=SimpleNamespace(
            type=geometry_type,
            model_dump=lambda: {"coordinates": [[[37.62, 55.75]]]},
        ),
    )
    if cast_to is not None:
        feat.cast = lambda: cast_to
    return feat


def test_generic_search_feature_keeps_identity_with_human_readable() -> None:
    typed = _feature(
        options=_Options(
            {
                "cad_num": "77:01:0001001:1018",
                "readable_address": "Красная площадь, участок 1Д",
                "specified_area": 35216,
                "area": None,
            },
            human={
                "Кадастровый номер": "77:01:0001001:1018",
                "Адрес": "Красная площадь, участок 1Д",
                "Площадь уточненная (кв. м)": 35216,
                "Площадь (кв. м)": None,
            },
        )
    )
    generic = _feature(
        options=_Options(
            {
                "cad_num": "77:01:0001001:1018",
                "readable_address": "Красная площадь, участок 1Д",
                "specified_area": 35216,
                "area": None,
            },
            human={},
        ),
        cast_to=typed,
    )

    result = extract_feature(generic, human_readable=True)

    assert result["cadastral_number"] == "77:01:0001001:1018"
    assert result["address"] == "Красная площадь, участок 1Д"
    assert result["area"] == 35216.0
    assert result["additional_props"]["Кадастровый номер"] == "77:01:0001001:1018"


def test_machine_readable_extracts_address_and_area() -> None:
    feat = _feature(
        options=_Options(
            {
                "cad_number": "77:01:0001008:2916",
                "readable_address": "г. Москва, Красная пл., д. 1",
                "area": 152.2,
            }
        ),
        category_name="Помещения",
        geometry_type="Point",
    )

    result = extract_feature(feat, human_readable=False)

    assert result["cadastral_number"] == "77:01:0001008:2916"
    assert result["address"] == "г. Москва, Красная пл., д. 1"
    assert result["area"] == 152.2


def test_human_properties_falls_back_to_machine_dump() -> None:
    feat = _feature(options=_Options({"cad_num": "77:01:0001001:1018"}, human={}))
    props = human_properties(feat)
    assert props["cad_num"] == "77:01:0001001:1018"


def test_quarter_number_is_accepted() -> None:
    feat = _feature(
        options=_Options({"cad_num": "77:01:0001001", "readable_address": "квартал"}),
        category_name="Кадастровые кварталы",
    )
    result = extract_feature(feat, human_readable=False)
    assert result["cadastral_number"] == "77:01:0001001"
