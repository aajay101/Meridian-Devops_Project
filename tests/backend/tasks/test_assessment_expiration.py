from datetime import timedelta
from unittest.mock import Mock
from lab import NOW
from services import assessment_service as service
from models import Assessment, AssessmentAttempt


def test_closed_browser_overdue_jobs_idempotent(world):
    w = world.draft(delay_minutes="10").publish()
    w.start()
    w.call("alice",w.student+"/save","POST",json=dict(revision=0,answers={str(w.a):["A"]}))
    w.clock.now += timedelta(minutes=10)
    w.start("bob")
    with w.app.app_context():
        service.expire_due()
        assert AssessmentAttempt.query.filter_by(status="Completed").count()==0
        w.clock.now += timedelta(minutes=20)
        service.expire_due()
        rows = AssessmentAttempt.query.order_by(AssessmentAttempt.id).all()
        assert rows[0].score == 2.5 and rows[1].submitted_at is None
        assert service.release_time(Assessment.query.one(),rows[0]) == NOW+timedelta(minutes=40)
        w.clock.now += timedelta(days=3)
        service.expire_due()
        service.expire_due()
        assert Assessment.query.one().state == "Completed"
        assert [(r.score,r.submitted_at) for r in rows] == [(2.5,NOW+timedelta(minutes=30)),(0,NOW+timedelta(minutes=40))]


def test_multiple_papers_keep_manual_submission(released):
    w = released
    w.call("alice",f"/api/student/drives/{w.ids.Approved}/apply","POST",201,json={})
    w.call("company",f"/api/company/drives/{w.ids.Approved}/close","POST")
    w.company = f"/api/company/drives/{w.ids.Approved}/assessment"
    w.draft().publish().start()
    w.clock.now += timedelta(days=2)
    with w.app.app_context():
        service.expire_due()
        assert Assessment.query.filter_by(state="Completed").count()==2
        assert AssessmentAttempt.query.filter_by(submitted_at=NOW).one().score == 3.5
        assert AssessmentAttempt.query.filter_by(status="Completed").count()==2


def test_celery_task_delegates(monkeypatch):
    from celery_worker import expire_assessments
    spy = Mock()
    monkeypatch.setattr(service,"expire_due",spy)
    expire_assessments.run()
    spy.assert_called_once_with()
