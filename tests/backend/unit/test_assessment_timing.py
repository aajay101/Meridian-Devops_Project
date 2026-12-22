from datetime import timedelta
import pytest
from lab import NOW, form
from models import Assessment
from services.assessment_service import configure_draft, day_window


@pytest.mark.parametrize("duration,delay,days", [(1,0,0),(1440,43200,1)])
def test_kolkata_window_and_boundaries(app_context, clock, duration, delay, days):
    day = NOW.date()+timedelta(days=days)
    data = form(title="x"*120, scheduled_date=str(day),duration_minutes=str(duration),delay_minutes=str(delay))
    exam = Assessment()
    configure_draft(exam,data,data.pop("questions"))
    assert (exam.duration_minutes, exam.delay_minutes) == (duration, delay)
    midnight = NOW+timedelta(days=days,hours=-10)
    assert day_window(day) == (midnight, midnight+timedelta(days=1))
