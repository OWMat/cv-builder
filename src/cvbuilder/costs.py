"""What the AI cost per month, in a small file."""

import json
import threading
from datetime import date
from pathlib import Path


class Costs:
    """The questions and dollars per month."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def _load(self) -> dict[str, dict[str, float]]:
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def add(self, amount: float) -> None:
        """Count one question."""
        with self.lock:
            months = self._load()
            total = months.setdefault(f"{date.today():%Y-%m}", {"questions": 0, "dollars": 0.0})
            total["questions"] += 1
            total["dollars"] += amount
            text = json.dumps(months, indent=2) + "\n"
            self.path.write_text(text, encoding="utf-8", newline="\n")

    def this_month(self) -> dict[str, float]:
        """The total of this month."""
        return self._load().get(f"{date.today():%Y-%m}", {"questions": 0, "dollars": 0.0})
