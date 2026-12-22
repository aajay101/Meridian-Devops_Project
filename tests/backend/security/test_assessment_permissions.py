import pytest
from models import AssessmentAttempt
from lab import form


@pytest.mark.parametrize("actor,resource,verb,code", [
    (None,"student/start","POST",401),(None,"company","GET",401),
    ("alice","company","POST",403),("company","student/start","POST",403),
    ("other","company","PATCH",403),("other","company/results","GET",403),
    ("other","company/attempts/1/activity","GET",403),("other","decision/reject","POST",403),
    ("outsider","student/start","POST",403),("outsider","student/result","GET",403),
    ("bob","student/result","GET",404),("bob","student/save","POST",409),
    (None,"student/submit","POST",401)])
def test_isolation_forbidden_access(started,actor,resource,verb,code):
    w = started
    root,_,suffix = resource.partition("/")
    path = getattr(w,root)+("/"+suffix if suffix else "")
    body = w.call(actor,path,verb,code,json={"answers":{"1":["A"]},"revision":0,"remarks":"x"})
    assert "correct_answers" not in str(body) and "score" not in body
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        assert row.answers == {} and row.application.status == "Applied" and not row.submitted_at


@pytest.mark.parametrize("headers,code", [({},403),({"X-CSRF-Token":"wrong"},403),
    ({"X-CSRF-Token":"lab","X-Assessment-User":"999"},403),({"X-CSRF-Token":"lab"},400)])
def test_invalid_request_no_write(started,headers,code):
    w = started
    w.call("alice",w.student+"/submit","POST",code,headers=headers,data="{",content_type="application/json")
    with w.app.app_context():
        assert AssessmentAttempt.query.one().answer_revision == 0


def test_student_payload_cannot_override_grade_or_identity(active):
    w = active
    first = w.start()
    forged = dict(answers={},revision=0,score=99,maximum=99,application_id=w.ids.bob_app,
                  deadline="2099-01-01",status="Selected",correct_answers=["B"])
    w.call("alice",w.student+"/submit","POST",json=forged)
    for suffix in ("status","result"):
        response = w.client("alice").get(w.student+"/"+suffix)
        assert response.status_code == 200 and response.cache_control.no_store and response.cache_control.private
        assert response.json["ends_at"] == first["assessment"]["ends_at"]
        assert "correct_answers" not in response.get_data(as_text=True)
    assert "correct_answers" not in str(first)
    result = response.json["result"]
    assert (result["application_id"],result["score"],result["maximum"],result["application_status"]) == (w.ids.alice_app,0,5.5,"Applied")


def test_unapproved_drive_owner_blocked(world):
    from models import PlacementDrive, User, db
    with world.app.app_context():
        db.session.get(PlacementDrive,world.ids.Closed).company_profile = db.session.get(User,world.ids.pending).company_profile
        db.session.commit()
    assert world.call("pending",world.company,"POST",403,data=form())["error"] == "This drive is unavailable."


def test_invalidated_session_cannot_submit(started):
    w = started
    client = w.client("alice")
    headers = {"X-CSRF-Token":"lab"}
    assert client.post("/api/auth/logout",headers=headers).status_code == 200
    response = client.post(w.student+"/submit",headers=headers,json={"revision":0,"answers":{}})
    assert response.status_code == 401 and response.json["error"] == "unauthorized"
    with w.app.app_context():
        assert AssessmentAttempt.query.one().submitted_at is None


def test_nested_student_responses_exclude_keys(active):
    w = active
    def inspect(value):
        if isinstance(value,dict):
            assert not {"correct_answers","correct_answer","answer_key","solutions","is_correct"}.intersection(value)
            for item in value.values():
                inspect(item)
        elif isinstance(value,list):
            for item in value:
                inspect(item)

    inspect(w.call("alice","/api/student/assessments"))
    paper = w.start()
    inspect(paper)
    for question in paper["questions"]:
        assert set(question)=={"id","question","question_type","marks","options"}
    payload = dict(revision=0,answers={str(w.a):["B"]})
    inspect(w.call("alice",w.student+"/save","POST",json=payload))
    conflict = w.call("alice",w.student+"/save","POST",409,json=payload)
    inspect(conflict)
    assert conflict["answers"]==payload["answers"]
    inspect(w.call("alice",w.student+"/submit","POST",json=dict(payload,revision=1)))
    inspect(w.call("alice",w.student+"/result"))
    inspect(w.call("alice","/api/student/assessments"))
