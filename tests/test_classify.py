import pytest

from piano.classify import classify, matches


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Piano", "solo"),
        ("piano", "solo"),
        ("Harpsichord", "solo"),
        ("Piano 4 Hands", "4hands"),
        ("Piano, four hands", "4hands"),
        ("Piano duet", "4hands"),
        ("2 Pianos", "2pianos"),
        ("violin, piano", "with:violin"),
        ("Cello and Piano", "with:cello"),
        ("Violin or Cello and Piano", "with:violin cello"),
        ("String Quartet: Two Violins, Viola, 'Cello", "other"),
        ("Guitar", "other"),
        ("Flöte und Klavier", "with:flöte und"),
    ],
)
def test_classify(raw, expected):
    assert classify(raw) == expected


def test_matches():
    assert matches("solo", None)
    assert not matches("other", None)
    assert matches(None, "4hands")
    assert matches("with:violin cello", "with:cello")
    assert not matches("with:violin", "with:cello")
    assert not matches("solo", "4hands")
