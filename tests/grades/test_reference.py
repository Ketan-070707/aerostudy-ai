"""Offline checks for the JavaScript oracle. Python parity belongs to T-091."""

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURE = Path(__file__).parents[1] / "fixtures" / "auriga_s1.json"


@pytest.fixture(scope="module")
def cases() -> dict[str, Any]:
    data = json.loads(FIXTURE.read_bytes())
    assert data["source"]["commit"] == "e771ae7a18426f37de7b209e205b6c41f7929ffa"
    assert data["indicative"] is True
    assert [ue["ects"] for ue in data["units"]] == [7, 6, 7, 7, 3]
    assert sum(len(ue["subjects"]) for ue in data["units"]) == 18
    cases = {case["id"]: case for case in data["cases"]}
    assert len(cases) == len(data["cases"])
    for case in cases.values():
        expected = case["expected"]
        assert len(expected["subjects"]) == 18
        assert len(expected["units"]) == 5
        assert len(expected["assignments"]) == len(case["notes"])
        assert all(0 <= note["note"] <= 20 for note in case["notes"])
    return cases


def test_reference(cases: dict[str, Any]) -> None:
    example = cases["ma211"]
    assert [n["note"] for n in example["notes"]] == [12, 15]
    assert example["expected"]["subjects"]["Ma211"] == 13.2
    assert example["expected"]["units"]["PSF 21"] == {"mean": 13.2, "complete": False}
    assert example["expected"]["ectsPris"] == 7
    assert cases["three_weights"]["expected"]["subjects"]["Ma211"] == 14.5
    assert cases["permuted"]["expected"] == cases["three_weights"]["expected"]
    assert cases["custom"]["expected"]["subjects"]["Ma211"] == 14
    assert cases["fallback"]["expected"]["subjects"]["Ma211"] == 9


def test_boundaries(cases: dict[str, Any]) -> None:
    for key in ("empty", "unmatched", "zero_subject", "zero_type"):
        assert cases[key]["expected"]["generale"] is None
        assert cases[key]["expected"]["ectsPris"] == 0
    assert cases["zero_subject"]["expected"]["subjects"]["Sh212"] == 20
    assert cases["unmatched"]["expected"]["assignments"] == [None, None, None]
    assert cases["limits"]["expected"]["generale"] == pytest.approx((0 * 7 + 20 * 3) / 10)
    assert cases["limits"]["expected"]["subjects"]["Ma211"] == 0
    full = cases["semester"]["expected"]
    assert full["ectsPris"] == 30
    assert all(ue["complete"] for ue in full["units"].values())
    assert all(score is not None for score in full["subjects"].values())
    assert cases["without_voltaire"]["expected"]["generale"] == full["generale"]
    assert cases["without_voltaire"]["expected"]["units"] == full["units"]


def test_precise_weighting(cases: dict[str, Any]) -> None:
    decimal = cases["decimals"]["expected"]
    assert decimal["assignments"] == ["Ma211", "Ma211", "Ma211", "Ma212", "Mé213", None]
    assert decimal["subjects"]["Ma211"] == pytest.approx((13.75 + 7.25 + 15.125 * 3) / 5)
    science = (13.275 * 54 + 10.1 * 46) / 100
    assert decimal["units"]["PSF 21"]["mean"] == pytest.approx(science)
    assert decimal["generale"] == pytest.approx((science * 7 + 11.25 * 6) / 13)
    assert cases["disabled_partial"]["expected"]["subjects"]["Ma211"] == 15
    assert cases["all_types"]["expected"]["subjects"]["Ma211"] == pytest.approx(
        (2 * 3 + 4 * 2 + 6 + 8 + 10 + 12 + 14) / 10
    )
