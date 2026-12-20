"""Passages cut inside a unit: size, overlap, boundaries."""

import itertools

import pytest

from aerostudy.rag.chunking import chunk_text


def test_blank_text_gives_no_passage() -> None:
    assert chunk_text("") == []
    assert chunk_text(" \n\n \t") == []


def test_short_text_is_one_passage_with_spaces_collapsed() -> None:
    assert chunk_text("Moment   d'une\nforce.") == ["Moment d'une force."]


def test_long_text_is_cut_with_overlap_and_never_too_long() -> None:
    sentence = "Le moment d'une force mesure sa capacité à faire tourner un solide."
    text = " ".join([sentence] * 40) + "\n\nDernier paragraphe : le bras de levier."
    chunks = chunk_text(text, size=300, overlap=60)
    assert len(chunks) > 5
    assert all(len(c) <= 300 for c in chunks)
    for previous, current in itertools.pairwise(chunks):
        assert current.split(" ")[0] in previous  # starts inside the previous passage
    assert chunks[-1].endswith("le bras de levier.")
    rebuilt = " ".join(chunks)
    assert "Dernier paragraphe" in rebuilt


def test_paragraphs_are_kept_together_when_they_fit() -> None:
    first = "A" * 50 + "."
    second = "Deuxième paragraphe."
    assert chunk_text(f"{first}\n\n{second}", size=200) == [f"{first}\n\n{second}"]
    chunks = chunk_text(f"{'mot ' * 40}\n\n{'autre ' * 30}", size=200, overlap=0)
    assert chunks[0].strip().endswith("mot")  # the first paragraph closes the passage


def test_a_word_longer_than_a_passage_is_split() -> None:
    chunks = chunk_text("x" * 1000, size=300, overlap=0)
    assert [len(c) for c in chunks] == [300, 300, 300, 100]


def test_no_overlap() -> None:
    chunks = chunk_text(" ".join(f"mot{i}" for i in range(200)), size=100, overlap=0)
    words = " ".join(chunks).split()
    assert len(words) == 200 and len(set(words)) == 200


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (100, 100), (100, -1)])
def test_invalid_sizes(size: int, overlap: int) -> None:
    with pytest.raises(ValueError, match="size"):
        chunk_text("texte", size=size, overlap=overlap)
