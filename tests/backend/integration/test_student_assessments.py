import pytest
from datetime import timedelta
from models import AssessmentAttempt


def test_schedule_and_publication_guard(world):
    w = world.draft(scheduled_date="2032-01-16")
    w.call("alice",w.student+"/start","POST",409)
    w.publish()
    item, = w.call("alice","/api/student/assessments")["assessments"]
    assert item["availability"] == "Scheduled" and "questions" not in item
    w.call("alice",w.student+"/start","POST",409)
    with w.app.app_context():
        assert AssessmentAttempt.query.count() == 0
    w.clock.now += timedelta(days=1)
    assert w.start()["revision"] == 0


def test_resume_clear_and_revision_conflict(active):
    w = active
    initial = w.start()
    answers = {str(w.a):["A"],str(w.b):["B","A"]}
    payload = dict(answers=answers,marked=[w.b],revision=0)
    assert w.call("alice",w.student+"/save","POST",json=payload)["revision"] == 1
    restored = w.start()
    assert restored["attempt_id"] == initial["attempt_id"]
    assert restored["answers"] == answers and restored["marked"] == [w.b]
    stale = w.call("alice",w.student+"/save","POST",409,json=dict(payload,answers={}))
    assert stale["error"] == "stale_answers" and stale["answers"] == answers
    w.call("alice",w.student+"/submit","POST",json=dict(revision=1,answers={},marked=[]))
    for path in ("start","save","submit"):
        w.call("alice",w.student+"/"+path,"POST",409,json=payload)
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        assert (row.answers,row.marked,row.score,row.answer_revision) == ({},[],0,2)


@pytest.mark.parametrize("bad", [dict(revision=True),dict(revision=-1),dict(answers={"999":["A"]}),
    dict(marked=[999]),dict(marked=[True]),dict(answers={"1":["A","B"]}),
    dict(answers={"2":["A","A"]}),dict(answers={"2":["X"]})])
def test_invalid_save_is_atomic(started,bad):
    w = started
    w.call("alice",w.student+"/save","POST",400,json=dict({"revision":0,"answers":{}},**bad))
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        assert (row.answer_revision,row.answers,row.marked)==(0,{},[])
