import pytest
from datetime import timedelta
from models import Application, db


@pytest.mark.parametrize("state", ["draft","absent","running","missed","pending"])
def test_decisions_blocked_until_release(world,state):
    w = world.draft(delay_minutes="5")
    if state != "draft":
        w.publish()
    if state == "running":
        w.start()
    if state == "pending":
        w.submit()
    if state == "missed":
        w.clock.now += timedelta(days=1)
    rows = w.call("company",f"/api/company/drives/{w.ids.Closed}/applicants")["applicants"]
    assert len(rows)==2 and all(not r["can_shortlist"] and not r["can_reject"] for r in rows)
    for action in ("shortlist","reject"):
        assert w.call("company",w.decision+"/"+action,"POST",409,json={"remarks":"Reason"})["error"] == "assessment_incomplete"
    with w.app.app_context():
        assert db.session.get(Application,w.ids.alice_app).status == "Applied"


@pytest.mark.parametrize("note", [None,"","   ",45,"x"*2001])
def test_rejection_requires_note(released,note):
    w = released
    w.call("company",w.decision+"/reject","POST",400,json={"remarks":note})
    with w.app.app_context():
        row = db.session.get(Application,w.ids.alice_app)
        assert row.status == "Applied" and row.remarks is None


@pytest.mark.parametrize("action",["shortlist","reject"])
def test_both_actions_available_at_release(delayed,action):
    w = delayed
    w.clock.now += timedelta(minutes=5)
    rows = w.call("company",f"/api/company/drives/{w.ids.Closed}/applicants")["applicants"]
    alice = next(row for row in rows if row["application_id"] == w.ids.alice_app)
    assert alice["can_shortlist"] and alice["can_reject"]
    w.call("company",w.decision+"/"+action,"POST",json={"remarks":"Note"})
    with w.app.app_context():
        assert db.session.get(Application,w.ids.alice_app).status == ("Rejected" if action=="reject" else "Shortlisted")
