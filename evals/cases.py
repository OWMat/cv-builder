"""The exam: six people who do not exist, each with a weak CV and with something to find.

Every case has a strong fact that is only on a card, and two lines on the CV that say the same.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    """One made-up person, with what a good answer has to do."""

    name: str
    job: str  # the heading on the CV
    bullets: tuple[str, ...]
    cards: tuple[tuple[str, str], ...]  # title and text
    hidden: str  # a pattern for the fact that is only on a card
    double: str  # a pattern for the subject that two bullets on the CV are about

    @property
    def markdown(self) -> str:
        """The whole CV."""
        bullets = "\n".join(f"- {bullet}" for bullet in self.bullets)
        return f"# Sam Example\n\nUtrecht\n\n## Experience\n\n### {self.job}\n\n{bullets}\n"


CASES = (
    Case(
        "analyst",
        "**Data Analyst**, Harbour Logistics || 2023 – Present",
        (
            "Responsible for data quality checks on incoming orders",
            "Made reports in Power BI for the planning team",
            "Built Power BI dashboards that planners use",
        ),
        (
            ("Quality checks", "Wrote 22 checks. In the first month they caught 340 wrong orders."),
            ("Reports", "Two reports for planning, opened by about 60 people a week."),
        ),
        r"\b340\b",
        r"\bpower bi\b|\breports?\b",
    ),
    Case(
        "nurse",
        "**Senior Nurse**, Lakeside Hospital || 2019 – Present",
        (
            "Worked on the improvement of the handover between shifts",
            "Trained new nurses on the ward",
            "Helped with training new colleagues",
        ),
        (
            ("Handover", "Made a one-page handover form. It went from 30 to 12 minutes per shift."),
            ("Training", "Trained 9 new nurses since 2021. All 9 still work here."),
        ),
        r"\b12\b",
        r"\btrain",
    ),
    Case(
        "teacher",
        "**Teacher of Mathematics**, Hillside School || 2016 – Present",
        (
            "Various tasks around extra lessons for students who fall behind",
            "Responsible for mentoring a class",
            "Mentor of a class, with parent meetings",
        ),
        (
            (
                "Extra lessons",
                "Started a Friday class. 31 of 38 students passed after failing before.",
            ),
            ("Mentor", "Mentor of 28 students. Two parent meetings a year."),
        ),
        r"\b31\b",
        r"\bmentor",
    ),
    Case(
        "developer",
        "**Backend Developer**, Paper Kite Software || 2020 – Present",
        (
            "Involved in the performance of the search page",
            "Wrote tests for the payment service",
            "Responsible for test coverage of payments",
        ),
        (
            ("Search", "Found a missing index. A search went from 4 seconds to 200 milliseconds."),
            ("Payments", "Added 140 tests before the move to a new payment provider."),
        ),
        r"\b200\b",
        r"\bpayments?\b",
    ),
    Case(
        "shop",
        "**Shop Manager**, Green Grocer || 2018 – Present",
        (
            "Managed a team in a busy shop",
            "Responsible for the team and their schedules",
            "Worked on less food waste",
        ),
        (
            ("Waste", "Ordered by weather forecast. Waste went from 9 to 5 percent in a year."),
            ("Team", "14 people, mostly students. Makes the schedule every week."),
        ),
        r"\b(5|five) ?(percent|%)",
        r"\bteam\b",
    ),
    Case(
        "graduate",
        "**Intern**, City Museum || 2024 – 2024",
        (
            "Helped with research among visitors",
            "Did interviews with visitors for a study",
            "Presented to the team",
        ),
        (
            (
                "Research",
                "Interviewed 45 visitors. The museum moved its entrance signs because of it.",
            ),
            ("Presentation", "Showed the results to the director and 6 curators."),
        ),
        r"\bsigns?\b",
        r"\bvisitors?\b",
    ),
)
