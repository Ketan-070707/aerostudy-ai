"""Check the Python implementation against the committed, independent Node results."""

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.grades.engine import Grade, calculate, classify, parse_score
from aerostudy.grades.rules import GradeError, Rules, ipsa_s1

DATA = json.loads((Path(__file__).parents[1] / "fixtures/auriga_s1.json").read_bytes())
RULES = ipsa_s1()


def check_mean(actual: float | None, expected: float | None) -> None:
    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected, abs=1e-12, rel=0)


@pytest.mark.parametrize("case", DATA["cases"], ids=[c["id"] for c in DATA["cases"]])
def test_javascript(case: dict[str, Any]) -> None:
    grades = [Grade(n["libelle"], n["type"], n["note"]) for n in case["notes"]]
    report = calculate(RULES, grades, overrides=case["overrides"])
    expected = case["expected"]
    assert list(report.assignments) == expected["assignments"]
    assert report.subjects.keys() == expected["subjects"].keys()
    for code, result in report.subjects.items():
        check_mean(result, expected["subjects"][code])
    assert report.units.keys() == expected["units"].keys()
    for code, unit in report.units.items():
        check_mean(unit.mean, expected["units"][code]["mean"])
        assert unit.complete is expected["units"][code]["complete"]
    assert report.credits == expected["ectsPris"]
    check_mean(report.mean, expected["generale"])


def test_preset_and_custom_rules() -> None:
    assert RULES.name == DATA["preset"]
    assert DATA["source"]["commit"] in RULES.source
    assert RULES.indicative
    assert Rules.from_json(RULES.to_json()) == RULES
    config = json.loads(RULES.to_json())
    config["units"] = [
        {
            "code": "U",
            "name": "Unit",
            "ects": 4,
            "subjects": [
                {"code": "X", "name": "Example", "weight": 1},
                {"code": "Y", "name": "Other", "weight": 3},
            ],
        }
    ]
    config["weights"] = {"A": 1, "B": 3}
    config["matcher"] = "exact"
    custom = Rules.from_json(json.dumps(config))
    result = calculate(custom, [Grade("X", "A", 4), Grade("Example", "B", 12), Grade("Y", "A", 20)])
    assert result.mean == 17.5 and result.credits == 4
    assert not result.provisional
    assert RULES.units[0].code == "PSF 21"


def test_labels_and_missing() -> None:
    grades = [
        Grade("Grand projet Python", "TP", 10),
        Grade("Python II", "TP", 11),
        Grade("RDM", "TP", None),
        Grade("RDM", "TP", 0),
    ]
    report = calculate(RULES, grades)
    assert report.assignments == ("Gp211", None, "Mé213", "Mé213")
    assert report.subjects["Mé213"] == 0
    assert report.provisional
    assert classify("DS 1") == "Devoir sur table"
    assert classify("Contrôle continu") == "Contrôle continu"
    assert classify("oral libre") == "Autre"


@pytest.mark.parametrize("bad", [-1, 20.01, float("nan"), float("inf"), True])
def test_bad_marks(bad: float) -> None:
    with pytest.raises(GradeError):
        calculate(RULES, [Grade("RDM", "TP", bad)])


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), True])
def test_bad_weights(bad: float) -> None:
    with pytest.raises(GradeError):
        calculate(RULES, [], overrides={"TP": bad})


def test_invalid_rules() -> None:
    config = json.loads(RULES.to_json())
    config["units"].append(config["units"][0])
    for text in ("{", "[]", "{}", json.dumps(config), '{"schema":1,"schema":1}'):
        with pytest.raises(GradeError):
            Rules.from_json(text)


@given(st.lists(st.integers(0, 20), min_size=1, max_size=30))
def test_permutation(scores: list[int]) -> None:
    grades = [Grade("RDM", "Partiel" if i % 2 else "TP", n) for i, n in enumerate(scores)]
    mean = calculate(RULES, grades).mean
    assert mean is not None and min(scores) - 1e-12 <= mean <= max(scores) + 1e-12
    assert mean == pytest.approx(calculate(RULES, reversed(grades)).mean)


def test_input_and_explicit_assignment() -> None:
    assert parse_score(" 13,20 ") == parse_score("13.2") == 13.2
    assert parse_score(" ") is None and parse_score("0") == 0
    for text in ("abs", "-1", "nan", "21", "1,2.3", "12/20"):
        with pytest.raises(GradeError):
            parse_score(text)
    grades = [Grade("", "Partiel", 12, "Ma211"), Grade("", "Devoir sur table", 15, "Ma211")]
    result = calculate(RULES, grades)
    assert result.mean == 13.2 and result.provisional
    with pytest.raises(GradeError):
        calculate(RULES, [Grade("", "TP", 13, "Unknown")])


@pytest.mark.parametrize("scale", [1e-310, 1.0, 1e307])
def test_weight_scale(scale: float) -> None:
    grades = [Grade("RDM", "A", 12), Grade("RDM", "B", 15)]
    result = calculate(RULES, grades, overrides={"A": 3 * scale, "B": 2 * scale})
    assert result.mean == pytest.approx(13.2)


def test_preset_metadata() -> None:
    assert dict(RULES.weights) == DATA["defaultWeights"]
    assert RULES.name == DATA["preset"]
    for u, source in zip(RULES.units, DATA["units"], strict=True):
        assert (u.code, u.name, u.ects) == (source["code"], source["nom"], source["ects"])
        for m, subject in zip(u.subjects, source["subjects"], strict=True):
            assert (m.code, m.name, m.weight) == (subject["code"], subject["nom"], subject["poids"])


@pytest.mark.parametrize("field,value", [("ects", 0), ("ects", -1), ("ects", False), ("code", "")])
def test_invalid_unit(field: str, value: object) -> None:
    config = json.loads(RULES.to_json())
    config["units"][0][field] = value
    with pytest.raises(GradeError):
        Rules.from_json(json.dumps(config))
