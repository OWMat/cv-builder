"""CVs that belong together: copies for a vacancy, and the translation."""

from collections.abc import Callable

import pytest

from cvbuilder.assistant import Translated, TranslatedLine
from cvbuilder.lines import read
from cvbuilder.studio import Studio
from cvbuilder.versions import TRANSLATION
from tests.conftest import BULLET, FakeClaude, line

Make = Callable[..., Studio]
STOCK = "Built the central stock report with one colleague; "
STOCK += "6 warehouses and 120 weekly users rely on it"


def change(studio: Studio, old: str, new: str) -> None:
    studio.change(line(studio, old)["start"], old, new)


def updates(studio: Studio) -> list[tuple[str, str]]:
    return [(u["before"], u["after"]) for u in studio.state()["versions"]["updates"]]


def differences(studio: Studio) -> list[tuple[str, str, str, str | None]]:
    found = studio.state()["versions"]["translation"]["differences"]
    return [(d["kind"], d["other"], d["here"], d["idea"]) for d in found]


def use_first(studio: Studio, action: str = "use") -> None:
    first = studio.state()["versions"]["translation"]["differences"][0]["id"]
    getattr(studio.versions, f"{action}_difference")(first)


# --- From the general CV to the copies ------------------------------------------------------------


@pytest.fixture
def copied(studio: Studio) -> Studio:
    """A studio with one vacancy, and the general CV open."""
    studio.add_vacancy("AI Engineer", "We want Python")
    studio.open("")
    return studio


def test_a_changed_line_is_offered_to_the_copy(copied: Studio) -> None:
    change(copied, BULLET, "Forecasts tides at 14 stations")
    [waiting] = copied.state()["versions"]["waiting"]
    assert (waiting["id"], waiting["count"], waiting["fromHere"]) == ("ai-engineer", 1, True)
    copied.open("ai-engineer")
    assert updates(copied) == [(BULLET, "Forecasts tides at 14 stations")]
    assert line(copied, BULLET)  # nothing changed yet
    copied.versions.use_all_updates()
    assert line(copied, "Forecasts tides at 14 stations")
    assert updates(copied) == []
    copied.undo()
    assert updates(copied) == [(BULLET, "Forecasts tides at 14 stations")]


def test_a_line_that_was_rewritten_for_the_vacancy_is_left_alone(copied: Studio) -> None:
    copied.open("ai-engineer")
    change(copied, BULLET, "Python forecasts")
    copied.open("")
    change(copied, BULLET, "Forecasts tides")
    assert copied.state()["versions"]["waiting"] == []


def test_new_lines_are_offered_in_their_order(copied: Studio) -> None:
    copied.add(line(copied, BULLET)["start"], BULLET, "bullet", "First new line")
    start = line(copied, "First new line")["start"]
    copied.add(start, "First new line", "bullet", "Second new line", guesses=["Second"])
    copied.open("ai-engineer")
    assert updates(copied) == [("", "First new line"), ("", "Second new line")]
    copied.versions.use_all_updates()
    texts = [found["text"] for found in copied.state()["lines"]]
    place = texts.index(BULLET)
    assert texts[place + 1 : place + 3] == ["First new line", "Second new line"]
    assert line(copied, "Second new line")["unsure"] == ["Second"]


def test_a_line_that_was_removed_from_the_copy_is_not_offered_again(copied: Studio) -> None:
    copied.open("ai-engineer")
    change(copied, BULLET, "")
    copied.open("")
    change(copied, BULLET, "Forecasts tides")
    assert copied.state()["versions"]["waiting"] == []


def test_a_skipped_change_does_not_come_back(copied: Studio) -> None:
    change(copied, BULLET, "Forecasts tides")
    copied.open("ai-engineer")
    [update] = copied.state()["versions"]["updates"]
    copied.versions.skip_update(update["id"])
    assert updates(copied) == []
    with pytest.raises(ValueError, match="not there any more"):
        copied.versions.use_update(update["id"])
    copied.open("")
    change(copied, "Forecasts tides", "Forecasts tides better")
    copied.open("ai-engineer")
    assert updates(copied) == [(BULLET, "Forecasts tides better")]


def test_a_cv_that_was_sent_stays_what_it_was(copied: Studio) -> None:
    change(copied, BULLET, "Forecasts tides")
    copied.vacancies.set_status("ai-engineer", "sent")
    assert copied.state()["versions"]["waiting"] == []


# --- The translation ------------------------------------------------------------------------------


def in_dutch(*texts: str) -> Translated:
    return Translated(lines=[TranslatedLine(line=n, text=text) for n, text in enumerate(texts)])


@pytest.fixture
def translated(make_studio: Make) -> Studio:
    """A studio with a Dutch version, in which every line starts with NL."""
    ai = FakeClaude()
    studio = make_studio(ai)
    found = read(studio.cv_path.read_text(encoding="utf-8"))
    ai.answers = [in_dutch(*(f"NL {x.text}" for x in found[2:]))]
    studio.versions.translate()
    return studio


def test_the_translation_is_a_cv_of_its_own(translated: Studio) -> None:
    state = translated.state()
    assert state["open"] == TRANSLATION
    assert state["vacancy"] == ""
    assert state["versions"]["translation"]["language"] == "Dutch"
    texts = [found["text"] for found in state["lines"]]
    assert texts[0] == "Jamie de Vries"
    assert f"NL {BULLET}" in texts
    assert differences(translated) == []
    assert state["pages"] == 1
    translated.open("")
    assert line(translated, BULLET)
    assert differences(translated) == []


def test_contact_details_are_not_sent_to_be_translated(translated: Studio) -> None:
    [asked] = translated.ai.asked
    assert "Jamie" not in asked
    assert "06 00000000" not in asked
    translated.open("")
    contact = translated.state()["lines"][1]
    translated.change(contact["start"], contact["text"], "Delft | jamie@example.com")
    translated.open(TRANSLATION)
    # The new contact line can be taken over without an AI.
    assert differences(translated) == [
        ("changed", "Delft | jamie@example.com", contact["text"], "Delft | jamie@example.com")
    ]
    translated.versions.translate_changes()
    assert len(translated.ai.asked) == 1
    use_first(translated)
    assert translated.state()["lines"][1]["text"] == "Delft | jamie@example.com"
    assert differences(translated) == []


def test_a_change_shows_in_the_other_version(translated: Studio) -> None:
    translated.open("")
    change(translated, BULLET, "Forecasts 14 stations")
    assert differences(translated) == []
    translated.open(TRANSLATION)
    assert differences(translated) == [
        ("changed", "Forecasts 14 stations", f"NL {BULLET}", None),
    ]
    with pytest.raises(ValueError, match="not translated"):
        use_first(translated)
    translated.ai.answers = [in_dutch("Voorspelt 15 stations")]
    translated.versions.translate_changes()
    assert line(translated, f"NL {BULLET}")  # still only a proposal
    use_first(translated)
    assert line(translated, "Voorspelt 15 stations")["unsure"] == ["15"]
    assert differences(translated) == []
    translated.open("")
    assert differences(translated) == []


def test_undo_also_brings_the_difference_back(translated: Studio) -> None:
    translated.open("")
    change(translated, BULLET, "Forecasts 14 stations")
    translated.open(TRANSLATION)
    translated.ai.answers = [in_dutch("Voorspelt 14 stations")]
    translated.versions.translate_changes()
    before = differences(translated)
    use_first(translated)
    translated.undo()
    assert differences(translated) == before


def test_a_new_translation_forgets_its_undo(translated: Studio) -> None:
    change(translated, f"NL {BULLET}", "NL iets anders")
    count = len(translated.state()["lines"]) - 2
    translated.ai.answers = [in_dutch(*(f"NL2 {n}" for n in range(count)))]
    translated.versions.translate()
    assert not translated.state()["canUndo"]


def test_it_also_works_from_the_translation_to_the_original(translated: Studio) -> None:
    change(translated, f"NL {BULLET}", "Voorspelt waterstanden")
    translated.open("")
    assert differences(translated) == [("changed", "Voorspelt waterstanden", BULLET, None)]
    use_first(translated, "keep")
    assert differences(translated) == []
    translated.open(TRANSLATION)
    assert differences(translated) == []


def test_new_and_removed_lines_show_up(translated: Studio) -> None:
    translated.open("")
    translated.add(line(translated, BULLET)["start"], BULLET, "bullet", "Won a prize")
    change(translated, STOCK, "")
    translated.open(TRANSLATION)
    assert differences(translated) == [
        ("new", "Won a prize", "", None),
        ("gone", "", f"NL {STOCK}", ""),
    ]
    translated.ai.answers = [in_dutch("Won een prijs")]
    translated.versions.translate_changes()
    use_first(translated)
    texts = [found["text"] for found in translated.state()["lines"]]
    assert texts.index("Won een prijs") == texts.index(f"NL {BULLET}") + 1
    use_first(translated, "keep")
    assert differences(translated) == []
    translated.open("")
    assert differences(translated) == []


def test_a_line_the_ai_skipped_is_pointed_out(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(in_dutch("Ervaring")))
    studio.versions.translate()
    assert line(studio, "Ervaring")["tip"] == ""
    assert "not translated" in line(studio, BULLET)["tip"]


def test_two_lines_with_the_same_text_keep_their_own_pair(translated: Studio) -> None:
    translated.open("")
    start = line(translated, BULLET)["start"]
    translated.add(start, BULLET, "bullet", STOCK)  # the same text twice
    change(translated, STOCK, "Another report")
    translated.open(TRANSLATION)
    kinds = [difference[0] for difference in differences(translated)]
    assert kinds == ["changed"]
    use_first(translated, "keep")
    assert differences(translated) == []


def test_a_vacancy_can_start_from_the_translation(translated: Studio) -> None:
    translated.add_vacancy("Data-analist", "Wij zoeken iemand", TRANSLATION)
    assert line(translated, f"NL {BULLET}")
    translated.open("")
    change(translated, BULLET, "Forecasts tides")
    assert translated.state()["versions"]["waiting"] == []
    translated.open(TRANSLATION)
    change(translated, f"NL {BULLET}", "Voorspelt waterstanden")
    [waiting] = translated.state()["versions"]["waiting"]
    assert (waiting["id"], waiting["fromHere"]) == ("data-analist", True)


def test_translating_again_keeps_the_old_text(translated: Studio) -> None:
    change(translated, f"NL {BULLET}", "Mijn eigen zin")
    translated.ai.answers = [in_dutch("Ervaring")]
    translated.versions.translate()
    before = translated.versions.translated_cv.with_name("cv-before.md")
    assert "Mijn eigen zin" in before.read_text(encoding="utf-8")
    assert not translated.state()["canUndo"]


def test_without_a_translation_there_is_nothing_to_open(studio: Studio) -> None:
    with pytest.raises(ValueError, match="no translation"):
        studio.open(TRANSLATION)
    with pytest.raises(ValueError, match="not there any more"):
        studio.versions.keep_difference("x")
