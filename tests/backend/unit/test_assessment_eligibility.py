from types import SimpleNamespace as Obj
from datetime import timedelta
import pytest
from lab import NOW
from services.assessment_service import can_shortlist, can_reject, release_time, qualification


@pytest.mark.parametrize("minutes,ready", [(4,False),(5,True),(6,True)])
def test_zero_score_release_boundary(clock,minutes,ready):
    exam = Obj(id=1, drive_id=2, delay_minutes=5, state="Completed")
    row = Obj(drive_id=2, status="Applied", attempt=None)
    assert qualification(exam,None) == "Missed"
    assert not can_reject(row,exam)
    row.attempt = Obj(status="Completed",assessment_id=1,submitted_at=NOW,score=0)
    assert release_time(exam,row.attempt) == NOW+timedelta(minutes=5)
    clock.now += timedelta(minutes=minutes)
    assert can_shortlist(row,exam) is ready
    assert can_reject(row,exam) is ready
