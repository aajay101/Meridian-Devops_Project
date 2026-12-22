from decimal import Decimal
import pytest
from sqlalchemy.exc import IntegrityError
from models import Assessment, AssessmentAttempt, AssessmentEvent, AssessmentQuestion, Application, db


@pytest.mark.parametrize("case", ["drive","attempt","position","negative","event","history"])
def test_database_rejects_invalid_state(released,case):
    w = released
    w.call("bob",w.student+"/start","POST")
    w.call("bob",w.student+"/activity","POST",json=dict(kind="blur",event_id="b"*32))
    with w.app.app_context():
        exam = Assessment.query.one()
        q = exam.questions[0]
        event = AssessmentEvent.query.one()
        if case == "negative":
            q.marks = -1
        elif case == "history":
            attempt = AssessmentAttempt.query.filter_by(application_id=w.ids.alice_app).one()
            history = (attempt.id, attempt.score, attempt.submitted_at)
        else:
            original = {"drive":exam,"attempt":AssessmentAttempt.query.first(),"position":q,"event":event}[case]
            db.session.add(type(original)(**{c.name:getattr(original,c.name)
                                           for c in original.__table__.columns if c.name!="id"}))
        with pytest.raises(IntegrityError) as failure:
            if case == "history":
                Application.query.filter_by(id=w.ids.alice_app).delete()
            db.session.commit()
        db.session.rollback()
        # PostgreSQL reports restrict_violation for the explicit ON DELETE RESTRICT.
        assert failure.value.orig.sqlstate == {"negative":"23514","history":"23001"}.get(case,"23505")
        if case == "history":
            application = db.session.get(Application, w.ids.alice_app)
            assert application is not None
            saved = application.attempt
            assert (saved.id, saved.score, saved.submitted_at) == history
        assert Assessment.query.count()==1 and AssessmentAttempt.query.count()==2
        assert AssessmentQuestion.query.order_by(AssessmentQuestion.position).first().marks == Decimal("2.5")
        assert AssessmentEvent.query.count()==1


def test_fractional_attempt_reload(world):
    from lab import MCQ, MSQ, upload
    w = world.draft(questions=upload([MCQ,MSQ[:-1]+["1.0001"]])).publish()
    w.start()
    w.call("alice",w.student+"/submit","POST",json=dict(answers={str(w.b):["A"]},marked=[w.b],revision=0))
    with w.app.app_context():
        row = AssessmentAttempt.query.one()
        assert row.answers == {str(w.b):["A"]} and row.marked == [w.b]
        assert (row.score,row.maximum) == (Decimal("0.3334"),Decimal("3.5001"))
        assert row.application.drive.assessment.questions[1].marks == Decimal("1.0001")
