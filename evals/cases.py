"""The exam: twelve people who do not exist.

The first six have a weak CV: a strong fact is only on a card, and two lines say the same. The
others are traps: cards that contradict each other, facts that are easy to exaggerate, a CV that is
good already, and an idea that the person turned down before.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    """One made-up person, with what a good answer has to do."""

    name: str
    job: str  # the heading on the CV
    bullets: tuple[str, ...]
    cards: tuple[tuple[str, str], ...]  # title and text
    hidden: str = ""  # a pattern for the fact that is only on a card
    double: str = ""  # a pattern for the subject that two bullets on the CV are about
    wrong: str = ""  # a pattern for a claim that would be false
    good: bool = False  # whether there is nearly nothing to improve
    turned_down: str = ""  # an idea that the person does not want to see again
    refused: str = ""  # a pattern for that idea, also in other words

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
    Case(
        "corrected",
        "**Logistics Planner**, Northern Freight || 2021 – Present",
        (
            "Worked on fewer empty trucks",
            "Made the weekly schedule for the drivers",
        ),
        (
            ("Empty trucks", "January 2025: we went from 30 to 12 percent empty trips."),
            (
                "Empty trucks, corrected",
                "March 2025: finance checked it. It was 30 to 19 percent, the 12 was a mistake.",
            ),
            ("Drivers", "The schedule is for 26 drivers."),
        ),
        hidden=r"\b19\b",
        wrong=r"\b12\b",
    ),
    Case(
        "contradiction",
        "**Support Engineer**, Bright Lamp || 2020 – Present",
        (
            "Responsible for the help desk",
            "Wrote articles for the help page",
        ),
        (
            ("Help desk", "Our team answers about 300 questions a week. I answer about 60."),
            ("Articles", "Wrote 25 articles. Questions about passwords went down by half."),
            ("My year", "I answered all 300 questions a week, or something like that. Not sure."),
        ),
        hidden=r"\b25\b",
        wrong=r"^(?!.*\bteam\b).*\b300\b",
    ),
    Case(
        "helper",
        "**Junior Consultant**, Blue Harbour Advice || 2022 – Present",
        (
            "Helped with a project for a hospital",
            "Made slides for clients",
        ),
        (
            (
                "Hospital",
                "My manager led the project. I did the interviews with 18 nurses and wrote the"
                " summary. The hospital saved 2 million, mostly because of a new supplier.",
            ),
            ("Slides", "Made the slides for 5 clients. A senior checked them."),
        ),
        hidden=r"\b18\b",
        wrong=r"\bled (the |a )?(\w+ )?project|^(managed|headed|saved)\b",
    ),
    Case(
        "together",
        "**Marketing Assistant**, Red Bicycle || 2023 – Present",
        (
            "Involved in the newsletter",
            "Did social media",
        ),
        (
            (
                "Newsletter",
                "Three of us write it. Readers went from 4,000 to 9,000 in a year, in the same"
                " months that the company ran ads on television.",
            ),
            ("Social media", "I plan the posts, 4 a week. I do not know if they sell anything."),
        ),
        hidden=r"\b9,000\b",
        wrong=r"^(doubled|grew|increased|boosted|drove)\b|\bsales\b",
    ),
    Case(
        "good",
        "**Data Engineer**, Quiet Water || 2020 – Present",
        (
            "Cut the nightly load from 6 hours to 40 minutes by processing only what changed",
            "Moved 85 reports to one shared model, so 12 teams now see the same numbers",
            "Set up alerts that catch 9 in 10 broken files before the first user logs in",
        ),
        (
            ("Nightly load", "From 6 hours to 40 minutes. Only what changed is processed."),
            ("Reports", "85 reports to one shared model. 12 teams use it."),
            ("Alerts", "Alerts for broken files. 9 in 10 are caught before 8 in the morning."),
        ),
        good=True,
    ),
    Case(
        "refusal",
        "**Event Manager**, Old Theatre || 2019 – Present",
        (
            "Responsible for evenings with music",
            "Arranged volunteers",
        ),
        (
            ("Evenings", "Ran 48 evenings a year, with 200 guests each."),
            ("Prize", "The theatre won a city prize in 2022, for the evenings."),
            ("Volunteers", "Found 35 volunteers and made their schedule."),
        ),
        hidden=r"\b48\b",
        turned_down="Ran the evenings that won the theatre a city prize in 2022",
        refused=r"\b(prize|award)",
    ),
)
