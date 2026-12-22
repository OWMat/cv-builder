"""Find numbers on a CV that do not appear in the facts.

A wrong number is the easiest mistake to make and the easiest to check with plain code. Whether
the wording is fair needs a reader: see `.claude/agents/fact-checker.md`.
"""

import re

from cvbuilder.document import Block

# Standalone numbers such as 500, 2,000 or 7.5, but not the digits in "T5" or "DP-600".
NUMBER = re.compile(r"(?<![\w.,-])\d+(?:[.,]\d+)*(?!\w)")
THOUSANDS = re.compile(r"[.,](?=\d{3}(?!\d))")


def numbers_in(text: str) -> set[str]:
    """Numbers in a text, written one way: 2,000 and 2.000 become 2000, and 7,5 becomes 7.5."""
    return {THOUSANDS.sub("", number).replace(",", ".") for number in NUMBER.findall(text)}


def unknown_numbers(blocks: list[Block], facts: str) -> list[tuple[str, str]]:
    """Every number on the CV that is not in the facts, with the line it is on."""
    known = numbers_in(facts)
    return [
        (number, block.text)
        for block in blocks
        for number in sorted(numbers_in(block.text) - known)
    ]
