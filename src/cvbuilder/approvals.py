"""Approved lines: text the user signed off on, which may not change unnoticed.

Approvals live next to the CV spec (`general.en.yaml` -> `general.en.approved.yaml`). A draft
(`general.en.draft.yaml`) is held to the approvals of the CV it is meant to replace.
"""

from pathlib import Path

import yaml

from cvbuilder.spec import CvSpec, Line

Approvals = dict[str, list[str]]  # entry (or "profile") -> approved texts


def approvals_path(spec_path: Path) -> Path:
    name = spec_path.stem.removesuffix(".draft")
    return spec_path.with_name(f"{name}.approved.yaml")


def load(spec_path: Path) -> Approvals:
    path = approvals_path(spec_path)
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {} if path.exists() else {}


def save(spec_path: Path, approvals: Approvals) -> None:
    kept = {where: texts for where, texts in approvals.items() if texts}
    text = yaml.safe_dump(kept, allow_unicode=True, sort_keys=False, width=100)
    approvals_path(spec_path).write_text(text, encoding="utf-8")


def is_approved(line: Line, approvals: Approvals) -> bool:
    return line.text in approvals.get(line.where, [])


def check(spec: CvSpec, approvals: Approvals) -> list[str]:
    """Return every approved text that is no longer on the CV exactly as approved."""
    present = {(line.where, line.text) for line in spec.lines()}
    return [
        f"{where}: approved line was changed or removed: {text!r}"
        for where, texts in approvals.items()
        for text in texts
        if (where, text) not in present
    ]


def approve(spec: CvSpec, approvals: Approvals, addresses: list[str]) -> Approvals:
    """Approve lines by address ("profile", "some-project:2")."""
    lines = {line.address: line for line in spec.lines()}
    if unknown := [address for address in addresses if address not in lines]:
        raise ValueError(f"unknown line: {', '.join(unknown)}")
    result = {where: list(texts) for where, texts in approvals.items()}
    for address in addresses:
        line = lines[address]
        texts = result.setdefault(line.where, [])
        if line.text not in texts:
            texts.append(line.text)
    return result


def release(approvals: Approvals, fragment: str) -> tuple[Approvals, str]:
    """Withdraw the one approval whose text contains `fragment`; also return that text."""
    matches = [
        (where, text) for where, texts in approvals.items() for text in texts if fragment in text
    ]
    if len(matches) != 1:
        raise ValueError(f"{len(matches)} approved lines contain {fragment!r}, expected exactly 1")
    where, released = matches[0]
    remaining = {key: list(texts) for key, texts in approvals.items()}
    remaining[where].remove(released)
    return remaining, released
