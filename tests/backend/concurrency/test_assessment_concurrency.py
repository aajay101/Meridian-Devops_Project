from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
import pytest
from lab import form, upload, MCQ
from models import Assessment, AssessmentAttempt, AssessmentEvent, Application, db
from services.assessment_service import expire_due


def race(*jobs):
    gate = Barrier(len(jobs), timeout=10)
    def run(job):
        gate.wait()
        return job()
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = [pool.submit(run,job) for job in jobs]
        return [f.result(timeout=25) for f in futures]


def request(w, actor, path, method="POST", **kwargs):
    def send():
        response = w.client(actor).open(path, method=method, headers={"X-CSRF-Token":"lab"}, **kwargs)
        assert response.json["success"] is (response.status_code == 200)
        return response
    return send


@pytest.mark.parametrize("second,count", [("alice",1),("bob",2)])
def test_parallel_start_unique(active,second,count):
    w = active
    replies = race(*(request(w,name,w.student+"/start") for name in ("alice",second)))
    assert all(r.status_code==200 for r in replies)
    assert len({r.json["attempt_id"] for r in replies}) == count
    with w.app.app_context():
        assert AssessmentAttempt.query.count()==count


@pytest.mark.parametrize("action", ["submit","save","activity"])
def test_duplicate_writes_serialized(started,action):
    w = started
    jobs = [request(w,"alice",w.student+"/"+action,json=dict(revision=0,answers={str(w.a):[option]},
                    kind="blur",event_id="a"*32)) for option in ("A","B")]
    replies = race(*jobs)
    assert sorted(r.status_code for r in replies) == ([200,200] if action=="activity" else [200,409])
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        if action=="activity":
            assert row.focus_losses == AssessmentEvent.query.count() == 1
        else:
            winner = "A" if replies[0].status_code == 200 else "B"
            assert row.answers == {str(w.a):[winner]} and row.answer_revision==1
            if action=="submit":
                assert row.score == (2.5 if winner=="A" else 0)
            else:
                assert next(r for r in replies if r.status_code==409).json["error"]=="stale_answers"


def test_concurrent_decisions_single_winner(released):
    w = released
    replies = race(*(request(w,"company",w.decision+"/"+action,json={"remarks":"note"})
                     for action in ("shortlist","reject")))
    assert sorted(r.status_code for r in replies)==[200,409]
    with w.app.app_context():
        row = db.session.get(Application,w.ids.alice_app)
        assert (row.status,row.remarks) == (("Shortlisted",None) if replies[0].status_code==200 else ("Rejected","note"))


@pytest.mark.parametrize("replace",[False,True])
def test_publish_versus_edit_atomic(world,replace):
    w = world.draft()
    publish = request(w,"company",w.company+"/start")
    other = request(w,"company",w.company,"PATCH",data=form(questions=upload([MCQ]),passing_mark="1")) if replace else publish
    first,second = race(publish,other)
    if replace:
        assert first.status_code==200 and second.status_code in (200,409)
    else:
        assert sorted([first.status_code,second.status_code])==[200,409]
    with w.app.app_context():
        exam = Assessment.query.one()
        assert exam.state=="Active"
        assert (exam.maximum,len(exam.questions))==((2.5,1) if replace and second.status_code==200 else (5.5,2))


@pytest.mark.parametrize("action",["save","submit"])
def test_deadline_rejects_concurrent_write(started,action):
    w = started
    w.call("alice",w.student+"/save","POST",json=dict(revision=0,answers={str(w.a):["A"]}))
    w.clock.now += timedelta(minutes=30)
    def sweep():
        with w.app.app_context():
            expire_due()
    response,_ = race(request(w,"alice",w.student+"/"+action,json=dict(revision=1,answers={})),sweep)
    assert response.status_code==409 and response.json["expired"]
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        assert row.score==2.5 and row.submitted_at==w.clock.now and row.answer_revision==1
