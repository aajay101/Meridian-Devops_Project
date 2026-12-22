from pathlib import Path
import pytest
from alembic import command
from flask_migrate import upgrade
from sqlalchemy import text
from lab import isolated, seed
from models import db

DIRECTORY = str(Path(__file__).resolve().parents[3]/"src/backend/migrations")
HEAD = "d38bc2fa7e61"
OLD = "b146ff39ad72"


def test_fresh_schema_reaches_head():
    with isolated(schema_only=True) as app, app.app_context():
        upgrade(directory=DIRECTORY)
        assert db.session.scalar(text("SELECT version_num FROM alembic_version")) == HEAD
        assert db.session.scalar(text("SELECT count(marks) FROM assessment_question")) == 0


def test_upgrade_preserves_legacy_and_guards_downgrade():
    with isolated(schema_only=True) as app, app.app_context():
        upgrade(directory=DIRECTORY,revision=OLD)
        ids = seed(app)
        with db.engine.begin() as c:
            c.execute(text("""INSERT INTO assessment
                (drive_id,title,duration_minutes,question_count,delay_minutes,state,created_at)
                VALUES (:id,'Legacy',30,1,0,'Completed',now())"""),dict(id=ids.Closed))
            c.execute(text("""INSERT INTO assessment_question
                (assessment_id,position,question_type,question,options,correct_answers)
                VALUES (1,1,'MCQ','Q','{}','["A"]')"""))
            c.execute(text("""INSERT INTO assessment_attempt
                (assessment_id,application_id,answers,answer_revision,score,maximum,percentage,status,
                 started_at,submitted_at,focus_losses,away)
                VALUES (1,:id,'{}',7,1,1,100,'Completed',now(),now(),1,false)"""),dict(id=ids.alice_app))
            c.execute(text("""INSERT INTO assessment_event (attempt_id,kind,recorded_at,event_id)
                VALUES (1,'blur',now(),'legacy')"""))
        upgrade(directory=DIRECTORY)
        with db.engine.begin() as c:
            assert tuple(c.execute(text("""SELECT q.marks,e.maximum,a.score,a.maximum,a.percentage,
                a.answer_revision,v.event_id FROM assessment e JOIN assessment_question q ON e.id=q.assessment_id
                JOIN assessment_attempt a ON e.id=a.assessment_id JOIN assessment_event v ON v.attempt_id=a.id""")).one()) == (1,1,1,1,100,7,"legacy")
            c.execute(text("UPDATE assessment_attempt SET score=0.5"))
        # Use Flask-Migrate's configuration without its CLI exit handler.
        config = app.extensions["migrate"].migrate.get_config(DIRECTORY)
        with pytest.raises(RuntimeError, match=r"^Downgrade would lose question weights or fractional marks\.$"):
            command.downgrade(config, OLD)
        assert db.session.scalar(text("SELECT version_num FROM alembic_version")) == HEAD
        assert db.session.execute(text("SELECT id, score FROM assessment_attempt")).one() == (1, 0.5)
