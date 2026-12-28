import base64
from collections.abc import Callable

import pytest

from cvbuilder.assistant import (
    Addition,
    Change,
    Filing,
    Letter,
    LikelyQuestion,
    OldCV,
    OldLine,
    Preparation,
    Review,
    Suggestion,
    Suggestions,
    Tip,
    new_numbers,
)
from cvbuilder.studio import Studio
from tests.conftest import BULLET, FakeClaude, line, no_answer

Make = Callable[..., Studio]
# The smallest picture that counts as a JPG: one grey dot.
PHOTO = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCgsOCwkJ"
    "DRENDg8QEBEQCgwSExIQEw8QEBD/yQALCAABAAEBAREA/8wABgAQEAX/2gAIAQEAAD8A0s8g/9k="
)


def wording(*texts: str, guesses: tuple[str, ...] = ()) -> Suggestions:
    about = {"angle": "Shorter", "reason": "It is shorter", "guesses": list(guesses)}
    about["cards"] = []
    return Suggestions(options=[Suggestion(text=text, **about) for text in texts])


def reviewed(*additions: Addition, tips: tuple[Tip, ...] = ()) -> Review:
    return Review(impression="Solid.", requirements=[], additions=list(additions), tips=list(tips))


def number_of(studio: Studio, text: str) -> int:
    return [line["text"] for line in studio.state()["lines"]].index(text)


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


def test_undo_still_works_after_a_look_at_another_cv(studio: Studio) -> None:
    studio.change(line(studio, BULLET)["start"], BULLET, "General")
    studio.add_vacancy("AI Engineer", "Rust")
    assert not studio.state()["canUndo"]
    studio.change(line(studio, "General")["start"], "General", "For this job")
    studio.open("")
    studio.undo()
    assert line(studio, BULLET)
    studio.open("ai-engineer")
    studio.undo()
    assert line(studio, "General")


def test_a_new_vacancy_cannot_undo_what_an_old_one_did(studio: Studio) -> None:
    studio.add_vacancy("AI Engineer", "Rust")
    studio.change(line(studio, BULLET)["start"], BULLET, "Old")
    studio.remove_vacancy("ai-engineer")
    studio.add_vacancy("AI Engineer", "Rust")
    assert not studio.state()["canUndo"]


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
    assert studio.state()["costs"] == {"questions": 2, "dollars": 0.04, "limit": 10.0}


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
        def _send(self, *question):
            if not self.asked:
                pick(studio, BULLET, "Typed while waiting")
            return super()._send(*question)

    studio = make_studio(SlowClaude(wording("A")))
    suggest(studio)
    assert "A" in [option["text"] for option in line(studio, "Typed while waiting")["options"]]


def test_without_a_key_the_ai_says_what_to_do(studio: Studio) -> None:
    with pytest.raises(ValueError, match="API key"):
        suggest(studio)


def test_review_puts_tips_at_the_lines(make_studio: Make) -> None:
    model = FakeClaude(wording("A"))
    studio = make_studio(model)
    number = number_of(studio, BULLET)
    tips = (Tip(line=number, tip="Say who uses it"), Tip(line=999, tip="No such line"))
    model.answers.insert(0, reviewed(tips=tips))
    studio.review()
    assert studio.state()["review"]["impression"] == "Solid."
    assert line(studio, BULLET)["tip"] == "Say who uses it"
    pick(studio, BULLET, "My own words")
    studio.undo()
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
    studio.ai.costs.add(studio.ai.limit)
    with pytest.raises(ValueError, match="limit"):
        suggest(studio)
    assert ai.asked == []


# --- Vacancies ------------------------------------------------------------------------------------


def test_a_vacancy_gets_its_own_cv(studio: Studio) -> None:
    studio.add_vacancy("AI Engineer, Acme", "We want Python")
    pick(studio, BULLET, "Python forecasts")
    [vacancy] = studio.state()["vacancies"]
    assert (vacancy["id"], vacancy["title"]) == ("ai-engineer-acme", "AI Engineer, Acme")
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
        def _send(self, *question):
            studio.open("ai-engineer")
            return super()._send(*question)

    studio = make_studio(SlowClaude(wording("A")))
    studio.add_vacancy("AI Engineer", "Rust")
    studio.open("")
    suggest(studio)
    assert line(studio, BULLET)["options"] == []
    studio.open("")
    assert [option["text"] for option in line(studio, BULLET)["options"]] == ["A"]


def test_a_vacancy_has_a_status_and_can_be_put_away(studio: Studio) -> None:
    studio.add_vacancy("AI Engineer", "Rust")
    studio.vacancies.set_status("ai-engineer", "sent")
    assert studio.state()["vacancies"][0]["status"] == "sent"
    with pytest.raises(ValueError, match="status"):
        studio.vacancies.set_status("ai-engineer", "hired")
    studio.remove_vacancy("ai-engineer")
    assert studio.state()["vacancies"] == []
    assert studio.state()["vacancy"] == ""
    assert (studio.vacancies.folder / "deleted" / "ai-engineer" / "cv.md").exists()


def test_a_removed_vacancy_can_be_put_back(studio: Studio) -> None:
    studio.add_vacancy("AI Engineer", "Rust")
    deleted = studio.remove_vacancy("ai-engineer")
    studio.vacancies.restore(deleted, "ai-engineer")
    assert [vacancy["id"] for vacancy in studio.state()["vacancies"]] == ["ai-engineer"]
    with pytest.raises(ValueError, match="does not exist"):
        studio.vacancies.restore("../ai-engineer", "ai-engineer")


def test_guesses_stay_marked_in_the_cv_for_a_vacancy(studio: Studio) -> None:
    start = line(studio, BULLET)["start"]
    studio.change(start, BULLET, "Forecasts 14 stations", guesses=["14"])
    studio.add_vacancy("AI Engineer", "Rust")
    assert line(studio, "Forecasts 14 stations")["unsure"] == ["14"]
    studio.confirm(start, "Forecasts 14 stations", remember=False)
    assert line(studio, "Forecasts 14 stations")["unsure"] == []
    studio.open("")
    assert line(studio, "Forecasts 14 stations")["unsure"] == ["14"]


def test_the_pdf_of_a_sent_cv_only_changes_with_that_cv(studio: Studio) -> None:
    studio.set_photo(PHOTO)
    studio.add_vacancy("AI Engineer", "Rust")
    studio.save_letter("Hello")
    studio.set_status("ai-engineer", "sent")
    cv, letter = studio.pdf_path, studio.letter_path
    for path in (cv, letter):
        path.write_bytes(b"what was sent")
    studio.open("")
    studio.remove_photo()
    studio.open("ai-engineer")
    assert (cv.read_bytes(), letter.read_bytes()) == (b"what was sent", b"what was sent")
    assert studio.cv_path.with_name("photo.jpg").read_bytes() == PHOTO
    studio.change(line(studio, BULLET)["start"], BULLET, "Changed after all")
    assert cv.read_bytes().startswith(b"%PDF")
    studio.set_status("ai-engineer", "writing")  # and then it follows the general photo again
    assert not studio.cv_path.with_name("photo.jpg").exists()


def test_a_vacancy_starts_with_the_look_of_the_general_cv(studio: Studio) -> None:
    studio.redesign(template="modern", color="#1f4e79")
    studio.add_vacancy("AI Engineer", "Rust")
    studio.redesign(color="#0b6157")
    assert studio.state()["design"]["template"] == "modern"
    studio.open("")
    assert studio.state()["design"]["color"] == "#1f4e79"


# --- New lines ------------------------------------------------------------------------------------


def addition(below: int, instead_of: int = -1, text: str = "Beats the baseline by 18%") -> Addition:
    about = {"reason": "Proof", "guesses": [], "cards": []}
    return Addition(below=below, instead_of=instead_of, text=text, **about)


def test_a_proposed_line_goes_below_its_heading(make_studio: Make) -> None:
    ai = FakeClaude()
    studio = make_studio(ai)
    ai.answers = [reviewed(addition(number_of(studio, BULLET)))]
    studio.review()
    [idea] = studio.state()["review"]["additions"]
    assert idea["guesses"] == ["18"]  # the number is not in the cards, so code marks it
    studio.use_addition(idea["id"])
    assert f"- {BULLET}\n- Beats the baseline by 18%\n" in studio.cv_path.read_text("utf-8")
    assert line(studio, "Beats the baseline by 18%")["unsure"] == ["18"]
    assert studio.state()["review"]["additions"] == []
    studio.undo()  # and the idea is there again
    assert len(studio.state()["review"]["additions"]) == 1


def test_a_proposed_line_can_replace_a_weaker_one(make_studio: Make) -> None:
    ai = FakeClaude()
    studio = make_studio(ai)
    number = number_of(studio, BULLET)
    ai.answers = [reviewed(addition(number, instead_of=number))]
    studio.review()
    studio.use_addition(studio.state()["review"]["additions"][0]["id"])
    new = line(studio, "Beats the baseline by 18%")
    assert BULLET in [option["text"] for option in new["options"]]
    assert new["unsure"] == ["18"]
    assert BULLET not in studio.cv_path.read_text(encoding="utf-8")


def test_an_idea_cannot_point_at_the_contact_details(make_studio: Make) -> None:
    ai = FakeClaude()
    studio = make_studio(ai)
    number = number_of(studio, BULLET)
    ai.answers = [reviewed(addition(1), addition(999), addition(number, instead_of=0))]
    studio.review()
    [idea] = studio.state()["review"]["additions"]
    assert idea["instead"] == ""
    studio.skip_addition(idea["id"])
    assert studio.state()["review"]["additions"] == []


# --- The look -------------------------------------------------------------------------------------


def test_every_line_can_be_found_on_the_page(studio: Studio) -> None:
    for template in studio.state()["templates"]:
        studio.redesign(template=template)
        state = studio.state()
        assert state["warnings"] == []
        for found in state["lines"]:
            assert len(found["places"]) == 1, (template, found["text"])


def test_a_change_in_another_program_shows_up(studio: Studio) -> None:
    text = studio.cv_path.read_text(encoding="utf-8")
    version = studio.state()["version"]
    studio.cv_path.write_text(text.replace("12 stations", "15 stations"), encoding="utf-8")
    assert studio.state()["version"] == version + 1
    assert studio.state()["version"] == version + 1


# --- Letters --------------------------------------------------------------------------------------


def test_a_letter_gets_the_name_without_telling_the_ai(make_studio: Make) -> None:
    text = "I built it.\n\nKind regards,"
    ai = FakeClaude(Letter(text=text, guesses=["built"]), Letter(text="Shorter.", guesses=[]))
    studio = make_studio(ai)
    with pytest.raises(ValueError, match="vacancy"):
        studio.write_letter("")
    studio.add_vacancy("AI Engineer", "We want Rust")
    studio.write_letter("")
    letter = studio.state()["letter"]
    assert letter["text"].endswith("Kind regards,\n\nJamie de Vries\n")
    assert (letter["pages"], letter["guesses"]) == (1, ["built"])
    studio.write_letter("shorter")
    assert "I built it." in ai.asked[1]
    assert not any("Jamie de Vries" in asked or "jamie@" in asked for asked in ai.asked)


def test_a_letter_you_change_while_the_ai_writes_is_kept(make_studio: Make) -> None:
    class SlowClaude(FakeClaude):
        def _send(self, *question):
            studio.save_letter("Mine")
            return super()._send(*question)

    studio = make_studio(SlowClaude(Letter(text="Theirs", guesses=[])))
    studio.add_vacancy("AI Engineer", "Rust")
    with pytest.raises(ValueError, match="yours stays"):
        studio.write_letter("")
    assert studio.state()["letter"]["text"] == "Mine\n"


# --- The interview --------------------------------------------------------------------------------


def test_questions_for_the_interview_point_at_real_cards(make_studio: Make) -> None:
    about = {"why": "Doubt", "weak_point": True, "guesses": []}
    answers = [("tide-tracker", "Tell about 40 users"), ("secret", "Be honest"), ("", "Think")]
    ai = FakeClaude(
        Preparation(
            questions=[
                LikelyQuestion(question="Why?", card=card, answer=answer, **about)
                for card, answer in answers
            ]
        )
    )
    studio = make_studio(ai)
    studio.knowledge.save("Secret", "work", "I was ill", private=True)
    with pytest.raises(ValueError, match="open a vacancy"):
        studio.prepare()
    studio.add_vacancy("AI Engineer", "We want Rust")
    studio.prepare()
    found = studio.state()["preparation"]["questions"]
    assert [question["card"] for question in found] == ["tide-tracker", "", ""]
    assert found[0]["guesses"] == ["40"]
    assert "Rust" in ai.asked[0]
    assert "I was ill" not in ai.asked[0]
    assert "Jamie" not in ai.asked[0]


# --- An old CV ------------------------------------------------------------------------------------

OLD_CV = """SAM  JANSEN
sam@example.org, +31 6 00 00 00 00, linkedin.com/in/samjansen
Baker, 2019 - 2022
Baked 300 loaves a day"""


def test_an_old_cv_becomes_the_cv_without_sending_contact_details(make_studio: Make) -> None:
    old = OldCV(
        lines=[
            OldLine(kind="section", text="Work", right=""),
            OldLine(kind="role", text="**Baker**", right="2019 - 2022"),
            OldLine(kind="bullet", text="- Baked 300 loaves a day", right=""),
        ]
    )
    ai = FakeClaude(old)
    studio = make_studio(ai)
    before = studio.cv_path.read_text(encoding="utf-8")
    note = studio.import_cv("Sam Jansen", "old.txt", OLD_CV.encode())
    assert "2019 - 2022" in ai.asked[0]
    for secret in ("jansen", "example.org", "00 00"):
        assert secret not in ai.asked[0].lower()
    assert studio.cv_path.read_text(encoding="utf-8") == (
        "# Sam Jansen\n\n+31 6 00 00 00 00 | [sam@example.org](mailto:sam@example.org) | "
        "[linkedin.com/in/samjansen](https://www.linkedin.com/in/samjansen)\n\n"
        "## Work\n\n#### **Baker** || 2019 - 2022\n\n- Baked 300 loaves a day\n"
    )
    assert note in studio.inbox.notes()
    studio.undo()
    assert studio.cv_path.read_text(encoding="utf-8") == before


# --- Notes ----------------------------------------------------------------------------------------


def test_nothing_changes_until_a_proposal_is_accepted(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("tide-tracker", "Now 15 stations.")))
    note = studio.inbox.add("uh it is 15 stations now", "phone")
    studio.career.sort_note(note.id, "Jamie de Vries")
    assert studio.knowledge.get("tide-tracker").body == "Forecasts for 12 stations."
    studio.career.accept(note.id, 0, {"body": "Now 15 stations!"})
    assert studio.knowledge.get("tide-tracker").body == "Now 15 stations!"
    assert studio.inbox.notes() == []


def test_a_new_subject_becomes_a_new_card(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("", "I gave a talk.", "Talk")))
    note = studio.inbox.add("I gave a talk", "typed")
    studio.career.sort_note(note.id, "Jamie de Vries")
    studio.career.accept(note.id, 0, {})
    assert studio.knowledge.get("talk").body == "I gave a talk."


def test_a_card_that_changed_in_the_meantime_is_not_overwritten(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("tide-tracker", "Now 15.")))
    note = studio.inbox.add("15 now", "typed")
    studio.career.sort_note(note.id, "Jamie de Vries")
    studio.knowledge.save("Tide Tracker", "project", "My own edit", card_id="tide-tracker")
    with pytest.raises(ValueError, match="sort the note again"):
        studio.career.accept(note.id, 0, {})
    assert studio.knowledge.get("tide-tracker").body == "My own edit"


def test_the_ai_cannot_change_a_private_card(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("secret", "New text", "Secret")))
    studio.knowledge.save("Secret", "work", "Old text", private=True)
    note = studio.inbox.add("about the secret", "typed")
    studio.career.sort_note(note.id, "Jamie de Vries")
    studio.career.accept(note.id, 0, {})
    assert studio.knowledge.get("secret").body == "Old text"


def test_skipping_the_last_proposal_finishes_the_note(make_studio: Make) -> None:
    studio = make_studio(FakeClaude(note_change("", "x")))
    note = studio.inbox.add("something", "typed")
    studio.career.sort_note(note.id, "Jamie de Vries")
    studio.career.skip(note.id, 0)
    assert studio.inbox.notes() == []


def test_contact_details_in_a_note_do_not_go_to_an_ai(make_studio: Make) -> None:
    """Someone can add an old CV as a note."""
    ai = FakeClaude(note_change("", "A baker"))
    studio = make_studio(ai)
    note = studio.inbox.add("Jamie de Vries, jamie@example.com, 06 00000000. Baker.", "file cv.pdf")
    studio.career.sort_note(note.id, studio.owner())
    assert "[name], [email], [phone]. Baker." in ai.asked[0]


def test_all_proposals_can_be_accepted_at_once(make_studio: Make) -> None:
    filing = note_change("tide-tracker", "15 stations")
    filing.changes += note_change("", "I gave a talk", "Talk").changes
    studio = make_studio(FakeClaude(filing))
    note = studio.inbox.add("a lot", "typed")
    studio.career.sort_note(note.id, "")
    studio.career.accept_all(note.id)
    assert studio.knowledge.get("tide-tracker").body == "15 stations"
    assert studio.knowledge.get("talk").body == "I gave a talk"
    assert studio.inbox.notes() == []


def test_a_proposal_says_when_its_card_has_changed(make_studio: Make) -> None:
    ai = FakeClaude(note_change("tide-tracker", "Forecasts for 12 stations. Used by 40 people."))
    studio = make_studio(ai)
    note = studio.inbox.add("40 people use it", "interview")
    studio.career.sort_note(note.id, "")
    assert studio.career.state()["notes"][0]["changes"][0]["stale"] is False
    studio.knowledge.save("Tide Tracker", "project", "Something else", card_id="tide-tracker")
    assert studio.career.state()["notes"][0]["changes"][0]["stale"] is True
