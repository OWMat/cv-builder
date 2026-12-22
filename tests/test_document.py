import pytest

from cvbuilder.document import Span, name_of, parse, parse_inline


def test_blocks_get_their_kind() -> None:
    blocks = parse("# Jamie\n\nRotterdam\n\n## Work\n### Harbour\n#### Analyst\n- Built it")
    assert [block.kind for block in blocks] == [
        "name",
        "text",
        "section",
        "entry",
        "role",
        "bullet",
    ]


def test_text_after_double_bar_goes_to_the_right() -> None:
    [block] = parse("### Harbour | *SQL* || 2025 – Present")
    assert block.left == [Span("Harbour | "), Span("SQL", italic=True)]
    assert block.right == [Span("2025 – Present")]
    assert block.text == "Harbour | SQL 2025 – Present"


def test_wrapped_lines_are_joined_until_a_blank_line() -> None:
    blocks = parse("- one\n  two\n\nthree\nfour")
    assert [block.text for block in blocks] == ["one two", "three four"]


def test_comments_are_left_out() -> None:
    assert [block.text for block in parse("<!-- not\nfinal -->\n- one")] == ["one"]


def test_inline_styles_can_be_nested() -> None:
    assert parse_inline("a **b [c](https://d.e)**") == [
        Span("a "),
        Span("b ", bold=True),
        Span("c", bold=True, url="https://d.e"),
    ]


def test_cv_without_a_name_is_refused() -> None:
    with pytest.raises(ValueError, match="# Name"):
        name_of(parse("## Work"))
