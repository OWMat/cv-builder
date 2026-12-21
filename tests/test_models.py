import pytest
from pydantic import ValidationError

from cvbuilder.models import FactBase


def minimal_facts(**overrides: object) -> dict:
    facts = {
        "person": {"name": "Jamie de Vries"},
        "experience": [
            {
                "id": "acme-analyst",
                "org": "Acme",
                "role": "Data Analyst",
                "start": "2024-01",
                "achievements": [{"id": "acme-dashboard", "text": "Built a dashboard."}],
            }
        ],
    }
    return facts | overrides


def test_valid_fact_base_loads_and_indexes_achievements() -> None:
    facts = FactBase.model_validate(minimal_facts())
    assert facts.experience[0].end is None  # current role
    assert set(facts.achievements()) == {"acme-dashboard"}


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        FactBase.model_validate(minimal_facts(hobbys=["chess"]))


@pytest.mark.parametrize("bad_date", ["2024-13", "2024/01", "Jan 2024"])
def test_bad_date_is_rejected(bad_date: str) -> None:
    facts = minimal_facts()
    facts["experience"][0]["start"] = bad_date
    with pytest.raises(ValidationError):
        FactBase.model_validate(facts)


def test_end_before_start_is_rejected() -> None:
    facts = minimal_facts()
    facts["experience"][0]["end"] = "2023-06"
    with pytest.raises(ValidationError, match="before start"):
        FactBase.model_validate(facts)


def test_duplicate_ids_are_rejected() -> None:
    facts = minimal_facts()
    facts["experience"][0]["achievements"].append({"id": "acme-dashboard", "text": "Again."})
    with pytest.raises(ValidationError, match="duplicate IDs"):
        FactBase.model_validate(facts)
