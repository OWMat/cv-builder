import pytest

from cvbuilder.lines import ChangedElsewhere, insert, move, read, remove, replace

CV = """# Jamie

## Work

### Harbour

- one
- two

### Shop

- three

## Skills

**Tools:** SQL
"""


def start(text: str, markdown: str = CV) -> int:
    return next(line.start for line in read(markdown) if line.text == text)


def texts(markdown: str) -> list[str]:
    return [line.text for line in read(markdown)]


def test_a_wrapped_bullet_is_one_line() -> None:
    markdown = "- one\n  goes on\n- two\n"
    assert texts(markdown) == ["one goes on", "two"]
    assert replace(markdown, 0, "one goes on", "new\n text") == "- new text\n- two\n"


def test_replace_and_remove_leave_the_rest_alone() -> None:
    assert replace(CV, start("two"), "two", "2") == CV.replace("- two", "- 2")
    assert remove(CV, start("two"), "two") == CV.replace("- two\n", "")
    assert replace(CV, start("two"), "two", " ") == CV.replace("- two\n", "")


def test_a_line_that_changed_elsewhere_is_not_overwritten() -> None:
    with pytest.raises(ChangedElsewhere):
        replace(CV, start("two"), "something else", "new")


def test_insert_puts_blank_lines_where_markdown_needs_them() -> None:
    assert "- one\n- new\n- two" in insert(CV, start("one"), "one", "bullet", "new")
    assert "### Harbour\n\n- new\n\n- one" in insert(
        CV, start("Harbour"), "Harbour", "bullet", "new"
    )
    assert "- three\n\n## Hobbies\n\n## Skills" in insert(
        CV, start("three"), "three", "section", "Hobbies"
    )
    with pytest.raises(ValueError, match="needs a text"):
        insert(CV, start("one"), "one", "bullet", " ")


def test_move_a_bullet_stays_under_its_heading() -> None:
    assert "- two\n- one" in move(CV, start("two"), "two", -1)
    assert move(CV, start("one"), "one", -1) == CV
    assert move(CV, start("two"), "two", 1) == CV


def test_move_a_heading_takes_its_content_along() -> None:
    moved = move(CV, start("Shop"), "Shop", -1)
    assert texts(moved) == ["Jamie", "Work", "Shop", "three", "Harbour", "one", "two", "Skills"] + [
        "**Tools:** SQL"
    ]
    assert move(moved, start("Shop", moved), "Shop", 1) == CV
    assert texts(move(CV, start("Work"), "Work", 1))[1:3] == ["Skills", "**Tools:** SQL"]
