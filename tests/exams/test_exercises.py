import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.exams.exercises import TOPICS, generate, grade


@pytest.mark.parametrize("topic", TOPICS)
@settings(max_examples=10, deadline=None)
@given(seed=st.integers(0, 999999))
def test_round_trip(topic: str, seed: int) -> None:
    exercise = generate(topic, seed)
    assert exercise == generate(topic, seed)
    assert grade(exercise, exercise.answer) == "correct"
    assert grade(exercise, "0 " + exercise.unit) != "correct"
    assert grade(exercise, "-(" + exercise.answer + ")") != "correct"
    if exercise.unit:
        assert grade(exercise, exercise.answer.split()[0]) == "units"
        assert grade(exercise, "-" + exercise.answer) == "sign"


def test_equivalence() -> None:
    e = generate("derivative", 15)
    assert grade(e, f"({e.answer})+x-x") == "correct"
    assert grade(e, "1/0") != "correct"
    assert grade(e, "__import__('os')") != "correct"
    v = generate("divider", 10)
    assert grade(v, str(float(v.value) * 1000) + " mV") == "correct"
    assert grade(v, str(float(v.value) * 1.01) + " V") != "correct"
    assert grade(v, str(float(v.value) * 1.0001) + " V") == "correct"


def test_reference() -> None:
    e = generate("transport", 15)
    assert float(e.value) == e.params["a"] * e.params["b"] + e.params["c"]
    assert grade(e, str(e.params["a"] * e.params["b"]) + " N·m") == "omit"
    with pytest.raises(ValueError):
        generate("unknown", 0)
