import random
from pathlib import Path

from cvbuilder.compare import Change, changes, write_blind
from cvbuilder.spec import CvSpec


def cv(*bullets: tuple[str, str]) -> CvSpec:
    """A CV with one project; each bullet is (text, source)."""
    items = [{"text": text, "sources": [source]} for text, source in bullets]
    return CvSpec.model_validate(
        {
            "language": "en",
            "sections": ["projects"],
            "projects": [{"ref": "tides", "bullets": items}],
        }
    )


def test_lines_about_the_same_facts_are_paired() -> None:
    old = cv(("Same", "a"), ("Old model line", "model"), ("Dropped", "b"))
    new = cv(("New model line", "model"), ("Same", "a"), ("Added", "c"))
    assert changes(old, new) == [
        Change("tides", "Old model line", "New model line"),
        Change("tides", None, "Added"),
        Change("tides", "Dropped", None),
    ]


def test_identical_cvs_have_no_changes() -> None:
    assert changes(cv(("Same", "a")), cv(("Same", "a"))) == []


def test_blind_key_matches_the_images(tmp_path: Path) -> None:
    orders = set()
    for seed in range(10):
        write_blind(b"old", b"new", tmp_path, random.Random(seed))
        key = (tmp_path / "key.txt").read_text(encoding="utf-8")
        for line in key.splitlines():
            letter, name = line.split(" = ")
            assert (tmp_path / f"{letter}.png").read_bytes().decode() == name
        orders.add(key)
    assert len(orders) == 2  # both orders occur, so the position gives nothing away
