"""Privacy guard: keep personal data out of the public repository.

Sensitive strings (name, contact details, employers, schools) are read from the
personal fact base, plus any extra terms listed in ``personal/privacy.txt``. Files
about to be committed are then scanned for those strings.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

PERSONAL_DIR = Path("personal")
MIN_TERM_LENGTH = 4  # shorter strings cause too many false alarms
# A city is not identifying on its own; the GitHub account is where the repo itself lives.
CONTACT_KEYS_TO_SKIP = {"city", "github"}
ALLOWED_PDF_DIR = "examples/"


@dataclass(frozen=True)
class Violation:
    path: str
    reason: str


def _contact_variants(value: str) -> set[str]:
    """Return a value plus its URL without scheme or 'www.', so either form is caught."""
    variants = {value}
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) >= 8 and len(digits) >= len(value) - 4:  # looks like a phone number
        variants.add(digits)
    stripped = value.removeprefix("https://").removeprefix("http://").removeprefix("www.")
    variants.add(stripped.rstrip("/"))
    return variants


def _date_variants(iso_date: str) -> set[str]:
    """'1990-01-31' also as '31-01-1990' and '31/01/1990', the common Dutch notations."""
    year, month, day = iso_date.split("-")
    return {iso_date, f"{day}-{month}-{year}", f"{day}/{month}/{year}"}


def terms_from_facts(facts: dict) -> set[str]:
    """Collect sensitive strings from a parsed fact base."""
    terms: set[str] = set()
    person = facts.get("person") or {}
    for key in ("name", "full_name"):
        if name := person.get(key):
            terms.add(name)
            terms.add(name.split()[-1])  # surname alone
    if birth_date := person.get("birth_date"):
        terms |= _date_variants(str(birth_date))
    for key, value in (person.get("contact") or {}).items():
        if key not in CONTACT_KEYS_TO_SKIP and isinstance(value, str):
            terms |= _contact_variants(value)
    for entry in facts.get("experience") or []:
        if entry.get("org"):
            terms.add(entry["org"])
    for entry in facts.get("education") or []:
        if entry.get("school"):
            terms.add(entry["school"])
    return terms


def load_terms(personal_dir: Path = PERSONAL_DIR) -> set[str]:
    """Load all sensitive terms; an empty set when there is no personal data."""
    terms: set[str] = set()
    facts_path = personal_dir / "facts.yaml"
    if facts_path.exists():
        terms |= terms_from_facts(yaml.safe_load(facts_path.read_text(encoding="utf-8")) or {})
    extra_path = personal_dir / "privacy.txt"
    if extra_path.exists():
        lines = extra_path.read_text(encoding="utf-8").splitlines()
        terms |= {line.strip() for line in lines if line.strip() and not line.startswith("#")}
    return {term for term in terms if len(term) >= MIN_TERM_LENGTH}


def find_violations(path: str, content: str, terms: set[str]) -> list[Violation]:
    """Check one file's path and text content against the sensitive terms."""
    if path.startswith(f"{PERSONAL_DIR.as_posix()}/"):
        return [Violation(path, "file lives in personal/")]
    if path.lower().endswith(".pdf") and not path.startswith(ALLOWED_PDF_DIR):
        return [Violation(path, f"PDF outside {ALLOWED_PDF_DIR} (could be a real CV)")]
    lowered = content.lower()
    return [
        Violation(path, f"contains personal term '{term}'")
        for term in sorted(terms)
        if term.lower() in lowered
    ]


def staged_files() -> list[str]:
    """Paths of files added, copied, modified or renamed in the git index."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def staged_content(path: str) -> str:
    """The staged version of a file (what will be committed, not the working copy)."""
    result = subprocess.run(["git", "show", f":{path}"], capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="ignore")


def check_history(terms: set[str]) -> list[Violation]:
    """Check every version of every file and every commit message: a push publishes them all."""

    def git(*args: str) -> str:
        result = subprocess.run(["git", *args], capture_output=True, check=True)
        return result.stdout.decode("utf-8", errors="ignore")

    violations: list[Violation] = []
    for line in git("rev-list", "--objects", "--all").splitlines():
        sha, _, path = line.partition(" ")
        if path and git("cat-file", "-t", sha).strip() == "blob":
            violations += find_violations(path, git("cat-file", "blob", sha), terms)
    messages = git("log", "--all", "--format=%an %ae %cn %ce %B")
    return violations + find_violations("commit messages", messages, terms)


def check_staged(terms: set[str]) -> list[Violation]:
    violations: list[Violation] = []
    for path in staged_files():
        violations += find_violations(path, staged_content(path), terms)
    return violations
