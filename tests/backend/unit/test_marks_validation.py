from decimal import Decimal
import pytest
from lab import form, MCQ, upload
from models import Assessment
from services.assessment_service import configure_draft, parse_marks


@pytest.mark.parametrize("value", ["0","1","0.5","2.5","0.0001","9999999999.9999"])
def test_marks_exact(value):
    assert parse_marks(value, "marks") == Decimal(value)


@pytest.mark.parametrize("value", ["-1","","x","NaN","Infinity","1.23456","10000000000","1e2","1..2"])
def test_marks_invalid(value):
    with pytest.raises(ValueError):
        parse_marks(value, "marks")


@pytest.mark.parametrize("cutoff", [None,"5.5","0.25"])
def test_weighted_maximum_and_optional_cutoff(app_context, clock, cutoff):
    exam = Assessment()
    data = form(passing_mark=cutoff)
    configure_draft(exam, data, data.pop("questions"))
    assert exam.maximum == Decimal("5.5")
    assert exam.passing_mark == (Decimal(cutoff) if cutoff else None)
    if cutoff is None:
        zero = form(passing_mark=None, questions=upload([MCQ[:-1]+["0"]]))
        paper = Assessment()
        configure_draft(paper, zero, zero.pop("questions"))
        assert paper.maximum == 0 and paper.passing_mark is None


@pytest.mark.parametrize("change", [dict(title=" "),dict(title="a"*121),dict(duration_minutes="0"),
    dict(duration_minutes="1441"),dict(delay_minutes="-1"),dict(delay_minutes="43201"),
    dict(scheduled_date="2032-01-14"),dict(passing_mark="5.5001"),
    dict(questions=upload([MCQ[:-1]+["9999999999.9999"],MCQ]))])
def test_invalid_configuration_rejected(app_context, clock, change):
    data = form(**change)
    with pytest.raises(ValueError):
        configure_draft(Assessment(), data, data.pop("questions"))
