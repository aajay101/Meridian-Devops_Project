from datetime import timedelta
import pytest
from models import AssessmentAttempt


def test_independent_timers_and_midnight(active):
    w = active
    w.call("alice","/api/student/assessments")
    with w.app.app_context():
        assert AssessmentAttempt.query.count() == 0
    assert w.start()["assessment"]["ends_at"] == "2032-01-15T05:00:00Z"
    w.clock.now += timedelta(minutes=9)
    assert w.start()["assessment"]["ends_at"] == "2032-01-15T05:00:00Z"
    w.clock.now += timedelta(minutes=231)
    assert w.start("bob")["assessment"]["ends_at"] == "2032-01-15T09:00:00Z"
    w.call("alice",w.student+"/start","POST",409)


def test_late_start_saved_review_and_activity(active):
    w = active
    w.clock.now += timedelta(hours=13,minutes=50)
    assert w.start()["assessment"]["ends_at"] == "2032-01-15T18:30:00Z"
    w.call("alice",w.student+"/activity","POST",json=dict(kind="blur",event_id="a"*32))
    w.call("alice",w.student+"/save","POST",json=dict(answers={str(w.b):["A","B","C"]},marked=[w.b],revision=0))
    w.clock.now += timedelta(minutes=10)
    w.call("alice",w.student+"/submit","POST",409,json=dict(answers={},revision=1))
    w.call("bob",w.student+"/start","POST",409)
    assert w.call("bob","/api/student/assessments")["assessments"][0]["status"] == "Missed"
    assert w.call("alice",w.student+"/result")["result"]["score"] == 3
    assert w.call("company",w.company+"/results")["assessment"]["results"][0]["focus_losses"] == 1


@pytest.mark.parametrize("passed", [True,False])
@pytest.mark.parametrize("action,status", [("reject","Rejected"),("shortlist","Shortlisted")])
def test_manual_decision_preserves_grade(active,passed,action,status):
    w = active.submit(passed=passed)
    result = w.student+"/result"
    before = w.call("alice",result)["result"]
    assert before["application_status"] == "Applied"
    assert before["qualification"] == ("Qualified" if passed else "Below Cutoff")
    assert w.call("company",w.decision+"/"+action,"POST",json={"remarks":" Note "})["status"] == status
    if action == "reject":
        for other in ("reject","shortlist","schedule-interview","select"):
            w.call("company",w.decision+"/"+other,"POST",409,json={"remarks":"Changed"})
        assert w.call("alice",w.reason)["reason"] == "Note"
        w.call("alice",f"/api/student/drives/{w.ids.Approved}/apply","POST",201,json={})
    after = w.call("alice",result)["result"]
    assert after["application_status"] == status
    assert (after["qualification"],after["score"]) == (before["qualification"],before["score"])
