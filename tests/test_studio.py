from collections.abc import Callable

import pytest

from cvbuilder.assistant import (
    Change,
    Filing,
    Review,
    Suggestion,
    Suggestions,
    Tip,
    new_numbers,
)
from cvbuilder.studio import Studio
from tests.conftest import BULLET, FakeClaude, line, no_answer

Make = Callable[..., Studio]


def wording(*texts: str, guesses: tuple[str, ...] = ()) -> Suggestions:
    options = [Suggestion(text=text, reason="shorter", guesses=list(guesses)) for text in texts]
    return Suggestions(options=options)


def pick(studio: Studio, text: str, new: str) -> None:
    current = line(studio, text)
    option = next((o["id"] for o in current["options"] if o["text"] == new), "")
    studio.change(current["start"], text, new, option)


def suggest(studio: Studio, text: str = BULLET, ask: str = "") -> None:
    studio.suggest(line(studio, text)["start"], text, ask)


def note_change(card: str, body: str, title: str = "Tide Tracker") -> Filing:
    change = Change(card=card, title=title, kind="project", when="", body=body, summary="Added it")
    return Filing(changes=[change], questions=[])


# --- The CV ---------------------------------------------------------------------------------------


def test_the_user_may_write_anything(studio: Studio) -> None:
    pick(studio, BULLET, "Runs at 99 stations")
    assert studio.state()["warnings"] == []
    assert [o["text"] for o in line(studio, "Runs at 99 stations")["options"]] == [
        BULLET,
        "Runs at 99 stations",
    ]


def test_undo_brings_back_the_line(studio: Studio) -> None:
    before = studio.cv_path.read_text(encoding="utf-8")
    pick(studio, BULLET, "Forecasts tides")
    studio.undo()
    assert studio.cv_path.read_text(encoding="utf-8") == before
    assert not studio.state()["canUndo"]


def test_undo_does_not_overwrite_a_change_from_somewhere_else(studio: Studio) -> None:
    pick(studio, BULLET, "Forecasts tides")
    studio.cv_path.write_text("# Someone else\n", encoding="utf-8")
    with pytest.raises(ValueError, match="somewhere else"):
        studio.undo()
    assert studio.cv_path.read_text(encoding="utf-8") == "# Someone else\n"


def test_a_long_cv_gets_a_warning_and_is_still_made(studio: Studio) -> None:
    pick(studio, BULLET, "word " * 3000)
    state = studio.state()
    assert state["pages"] > 1
    assert "One page is usually stronger" in state["warnings"][0]


def test_a_cv_without_a_name_keeps_the_last_good_page(studio: Studio) -> None:
    pages = studio.pages
    pick(studio, "Jamie de Vries", "")
    assert studio.pages == pages
    assert "# Name" in studio.state()["warnings"][0]


def test_options_of_the_first_editor_are_kept(studio: Studio) -> None:
    old = studio.cv_path.with_suffix(".options.json")
    old.write_text(f'[{{"line": "{BULLET}", "options": ["Older"], "note": ""}}]', "utf-8")
    assert [option["text"] for option in line(studio, BULLET)["options"]] == ["Older"]


# --- Suggestions ----------------------------------------------------------------------------------


def test_suggestions_keep_the_cv_as_it_is(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(wording("A", "B")))
    suggest(studio)
    assert [option["text"] for option in line(studio, BULLET)["options"]] == ["A", "B"]


def test_a_failed_question_is_explained_and_changes_nothing(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(no_answer()))
    with pytest.raises(ValueError, match="no credit"):
        suggest(studio)
    assert line(studio, BULLET)["options"] == []


def test_costs_add_up(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(wording("A"), wording("B")))
    suggest(studio)
    suggest(studio)
    assert studio.state()["costs"] == {"questions": 2, "dollars": 0.002, "limit": 10.0}


def test_the_ai_knows_the_cards_the_request_and_what_was_passed_over(make_studio: Make) -> None:
    model = FakeClaude(wording("A"), wording("B"))
    studio = make_studio(model)
    suggest(studio, ask="shorter")
    suggest(studio, ask="mention the test")
    assert "Forecasts for 12 stations." in model.asked[1]
    assert "something else:\nA\n" in model.asked[1]
    assert "shorter\nmention the test" in model.asked[1]


def test_contact_details_do_not_go_to_an_ai(make_studio: Make) -> None:
    model = FakeClaude(wording("A"))
    suggest(make_studio(model))
    assert "jamie@example.com" not in model.asked[0]
    assert "Jamie de Vries" not in model.asked[0]


def test_the_contact_line_itself_is_refused(make_studio: Make) -> None:
    model = FakeClaude(wording("A"))
    studio = make_studio(model)
    contact = next(found["text"] for found in studio.state()["lines"] if "jamie@" in found["text"])
    with pytest.raises(ValueError, match="never sent"):
        suggest(studio, contact)
    assert model.asked == []


def test_guesses_are_marked_also_when_the_ai_forgets_a_number(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(wording("Led 12 stations for 40 towns", guesses=("Led",))))
    suggest(studio)
    pick(studio, BULLET, "Led 12 stations for 40 towns")
    assert line(studio, "Led 12 stations for 40 towns")["unsure"] == ["Led", "40"]


def test_a_confirmed_guess_can_be_remembered(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(wording("Led it", guesses=("Led",))))
    suggest(studio)
    pick(studio, BULLET, "Led it")
    studio.confirm(line(studio, "Led it")["start"], "Led it", remember=True)
    assert line(studio, "Led it")["unsure"] == []
    [note] = studio.inbox.notes()
    assert "Led it" in note.text


def test_options_find_their_line_when_it_changed_in_the_meantime(make_studio: Make) -> None:
    class SlowClaude(FakeClaude):
        def ask(self, background, task, answer, writing):
            pick(studio, BULLET, "Typed while waiting")
            return super().ask(background, task, answer, writing)

    studio = make_studio(SlowClaude(wording("A")))
    suggest(studio)
    assert "A" in [option["text"] for option in line(studio, "Typed while waiting")["options"]]


def test_without_a_key_the_ai_says_what_to_do(studio: Studio) -> None:
    with pytest.raises(ValueError, match="API key"):
        suggest(studio)


def test_review_puts_tips_at_the_lines(make_studio: Make) -> None:
    model = FakeClaude(wording("A"))
    studio = make_studio(model)
    number = [line["text"] for line in studio.state()["lines"]].index(BULLET)
    tips = [Tip(line=number, tip="Say who uses it"), Tip(line=999, tip="No such line")]
    model.answers.insert(0, Review(impression="Solid.", requirements=[], tips=tips))
    studio.review()
    assert studio.state()["review"]["impression"] == "Solid."
    assert line(studio, BULLET)["tip"] == "Say who uses it"
    suggest(studio)  # an empty request follows the tip
    assert "Say who uses it" in model.asked[1]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("almost 2,000 analysts", []),
        ("bijna 2.000 analisten", []),
        ("grade 7,8", []),
        ("T5 and DP-600", []),
        ("from 9 to 2.", ["9", "2"]),
    ],
)
def test_new_numbers(text: str, expected: list[str]) -> None:
    assert new_numbers(text, "2000 analysts, grade 7.8") == expected


def test_the_ai_stops_at_the_monthly_limit(make_studio: Make) -> None:
    ai = FakeClaude(wording("A"))
    studio = make_studio(ai)
    studio.costs.add(studio.limit)
    with pytest.raises(ValueError, match="limit"):
        suggest(studio)
    assert ai.asked == []


# --- Vacancies ------------------------------------------------------------------------------------


def test_a_vacancy_gets_its_own_cv(studio: Studio) -> None:
    studio.add_vacancy("AI Engineer, Acme", "We want Python")
    pick(studio, BULLET, "Python forecasts")
    assert studio.state()["vacancies"] == {"ai-engineer-acme": "AI Engineer, Acme"}
    studio.open("")
    assert line(studio, BULLET)
    studio.open("ai-engineer-acme")
    assert line(studio, "Python forecasts")
    with pytest.raises(ValueError, match="does not exist"):
        studio.open("../..")


def test_the_ai_reads_the_vacancy_only_for_its_own_cv(make_studio: Make) -> None:
    ai = FakeClaude(wording("A"), wording("B"))
    studio = make_studio(ai)
    suggest(studio)
    studio.add_vacancy("AI Engineer", "We want 5 years of Rust")
    suggest(studio)
    assert "Rust" not in ai.asked[0]
    assert "Rust" in ai.asked[1]


def test_numbers_from_a_vacancy_are_still_guesses(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(wording("5 years of Rust")))
    studio.add_vacancy("AI Engineer", "We want 5 years of Rust")
    suggest(studio)
    assert line(studio, BULLET)["options"][0]["guesses"] == ["5"]


def test_options_go_to_the_cv_they_were_made_for(make_studio: Make) -> None:
    class SlowClaude(FakeClaude):
        def ask(self, background, task, answer, writing):
            studio.open("ai-engineer")
            return super().ask(background, task, answer, writing)

    studio = make_studio(SlowClaude(wording("A")))
    studio.add_vacancy("AI Engineer", "Rust")
    studio.open("")
    suggest(studio)
    assert line(studio, BULLET)["options"] == []
    studio.open("")
    assert [option["text"] for option in line(studio, BULLET)["options"]] == ["A"]


# --- Notes ----------------------------------------------------------------------------------------


def test_nothing_changes_until_a_proposal_is_accepted(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("tide-tracker", "Now 15 stations.")))
    note = studio.inbox.add("uh it is 15 stations now", "phone")
    studio.sort_note(note.id)
    assert studio.knowledge.get("tide-tracker").body == "Forecasts for 12 stations."
    studio.accept(note.id, 0, {"body": "Now 15 stations!"})
    assert studio.knowledge.get("tide-tracker").body == "Now 15 stations!"
    assert studio.inbox.notes() == []


def test_a_new_subject_becomes_a_new_card(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("", "I gave a talk.", "Talk")))
    note = studio.inbox.add("I gave a talk", "typed")
    studio.sort_note(note.id)
    studio.accept(note.id, 0, {})
    assert studio.knowledge.get("talk").body == "I gave a talk."


def test_a_card_that_changed_in_the_meantime_is_not_overwritten(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("tide-tracker", "Now 15.")))
    note = studio.inbox.add("15 now", "typed")
    studio.sort_note(note.id)
    studio.knowledge.save("Tide Tracker", "project", "My own edit", card_id="tide-tracker")
    with pytest.raises(ValueError, match="sort the note again"):
        studio.accept(note.id, 0, {})
    assert studio.knowledge.get("tide-tracker").body == "My own edit"


def test_the_ai_cannot_change_a_private_card(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("secret", "New text", "Secret")))
    studio.knowledge.save("Secret", "work", "Old text", private=True)
    note = studio.inbox.add("about the secret", "typed")
    studio.sort_note(note.id)
    studio.accept(note.id, 0, {})
    assert studio.knowledge.get("secret").body == "Old text"


def test_skipping_the_last_proposal_finishes_the_note(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("", "x")))
    note = studio.inbox.add("something", "typed")
    studio.sort_note(note.id)
    studio.skip(note.id, 0)
    assert studio.inbox.notes() == []
