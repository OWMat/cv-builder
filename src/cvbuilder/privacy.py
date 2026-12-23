"""Privacy guard: keep personal data and API keys out of the public repository.

The search terms are the lines of `personal/privacy.txt`, plus the contact details and names found
in the Markdown files in `personal/`. Without any terms the guard refuses, instead of passing.
"""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

PERSONAL_DIR = Path("personal")
MIN_TERM_LENGTH = 4  # shorter terms cause too many false alarms
DOCUMENTS = (".pdf", ".docx")
IMAGES = (".png", ".jpg", ".jpeg")

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
LINKEDIN = re.compile(r"linkedin\.com/in/[\w-]+")
PHONE = re.compile(r"(?<!\d)(?:\+31|0031|0)[ -]?\d(?:[ -]?\d){8}(?!\d)")
API_KEY = re.compile(r"\b(?:sk-[\w-]{20,}|AIza[\w-]{30,}|AQ\.[\w-]{30,})")
CV_NAME = re.compile(r"^# (.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Violation:
    path: str
    reason: str


def _normalise(text: str) -> str:
    """Lowercase, with every run of whitespace as one space, so line breaks hide nothing."""
    return " ".join(text.lower().split())


def terms_in(markdown: str) -> set[str]:
    """Contact details in a personal file. A phone number becomes its last 8 digits."""
    phones = {re.sub(r"\D", "", phone)[-8:] for phone in PHONE.findall(markdown)}
    return {*EMAIL.findall(markdown), *LINKEDIN.findall(markdown), *phones}


def load_terms(personal_dir: Path = PERSONAL_DIR) -> set[str]:
    """All text that may not be published, normalised."""
    terms: set[str] = set()
    listed = personal_dir / "privacy.txt"
    if listed.exists():
        lines = listed.read_text(encoding="utf-8").splitlines()
        terms |= {line for line in lines if not line.startswith("#")}
    for path in personal_dir.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        terms |= terms_in(text)
        if path.name.startswith("cv"):
            terms |= set(CV_NAME.findall(text))
    return {term for raw in terms if len(term := _normalise(raw)) >= MIN_TERM_LENGTH}


def find_violations(path: str, content: str, terms: set[str]) -> list[Violation]:
    """Check the path and the text of one file."""
    if path.startswith(f"{PERSONAL_DIR.as_posix()}/"):
        return [Violation(path, "file lives in personal/")]
    if path.lower().endswith(DOCUMENTS):
        return [Violation(path, "document (could be a real CV)")]
    if path.rpartition("/")[2] == ".env" or API_KEY.search(content):
        return [Violation(path, "contains an API key")]
    text = _normalise(f"{path}\n{content}")
    digits = re.sub(r"[ -]", "", text)  # finds a phone number however it is spaced
    return [
        Violation(path, f"contains personal term '{term}'")
        for term in sorted(terms)
        if term in (digits if term.isdigit() else text)
    ]


def _git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="ignore")


def check_staged(terms: set[str]) -> list[Violation]:
    """Check the files that are about to be committed."""
    violations: list[Violation] = []
    names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    for path in filter(None, names.split("\0")):
        if path.lower().endswith(IMAGES):
            violations.append(Violation(path, "image (cannot be searched for personal data)"))
        else:
            violations += find_violations(path, _git("show", f":{path}"), terms)
    return violations


def check_history(terms: set[str]) -> list[Violation]:
    """Check every version of every file and every commit message: a push publishes them all."""
    violations: list[Violation] = []
    seen: set[str] = set()
    for line in _git("rev-list", "--objects", "--branches", "--tags").splitlines():
        sha, _, path = line.partition(" ")
        if path and sha not in seen and _git("cat-file", "-t", sha).strip() == "blob":
            seen.add(sha)
            violations += find_violations(path, _git("cat-file", "blob", sha), terms)
    messages = _git("log", "--branches", "--tags", "--format=%an %ae %cn %ce %B")
    return violations + find_violations("commit messages", messages, terms)
