"""Synthetic identities and disposable PostgreSQL schemas for backend tests."""
import csv
import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO, StringIO
from types import SimpleNamespace
from uuid import uuid4

os.environ.update(APP_ENV="testing", PYTHON_DOTENV_DISABLED="1",
                  SECRET_KEY=secrets.token_hex(32), CELERY_TIMEZONE="Asia/Kolkata",
                  SESSION_COOKIE_SECURE="false")
if os.getenv("TEST_DB_NAME") != "meridian_test" or os.getenv("DB_HOST") not in {"localhost", "127.0.0.1", "::1"}:
    raise RuntimeError("Explicit loopback meridian_test configuration required")
if not all(os.getenv(key, "").strip() for key in ("TEST_DB_USER", "TEST_DB_PASSWORD", "DB_PORT")):
    raise RuntimeError("Explicit test credentials and database port required")

from sqlalchemy import text
from sqlalchemy.schema import CreateSchema, DropSchema
from werkzeug.datastructures import FileStorage
from werkzeug.security import generate_password_hash
from config import TestConfig
from app import create_app
from models import Application, CompanyProfile, PlacementDrive, StudentProfile, User, db

NOW = datetime(2032, 1, 15, 4, 30, tzinfo=timezone.utc)
HEADER = "question_type,question,option_a,option_b,option_c,option_d,correct_answers,marks"
MCQ = ["MCQ", "Language?", "Python", "Tea", "Milk", "Water", "A", "2.5"]
MSQ = ["MSQ", "Numbers?", "One", "Two", "Three", "Tea", "A|B|C", "3"]
BRANCH = "Computer Science (CSE)"
PASSWORD = "Sample!82"
HASH = generate_password_hash(PASSWORD)


def upload(rows=(MCQ, MSQ), header=HEADER, encoding="utf8"):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(header.split(","))
    writer.writerows(rows)
    return FileStorage(stream=BytesIO(stream.getvalue().encode(encoding)), filename="questions.csv")


def form(**changes):
    return dict(dict(title="Skills", duration_minutes="30", delay_minutes="0",
                     scheduled_date="2032-01-15", passing_mark="3", questions=upload()), **changes)


def verify(app, connection, schema=None):
    if (not app.testing or app.config["DATABASE_ENV"] != "TEST"
            or connection.engine.url.database != "meridian_test"
            or connection.dialect.name != "postgresql"
            or connection.scalar(text("select current_database()")) != "meridian_test"
            or (schema and connection.scalar(text("select current_schema()")) != schema)):
        raise RuntimeError("Unsafe test database")


@contextmanager
def isolated(schema_only=False):
    name = "assessment_test_" + uuid4().hex

    class Sandbox(TestConfig):
        SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {
            "options": f"-csearch_path={name} -ctimezone=UTC -clock_timeout=5000 -cstatement_timeout=15000"}}

    app = create_app(Sandbox)
    with app.app_context():
        engine = db.engine
        if not app.testing or engine.url.database != "meridian_test" or engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("Unsafe connection")
        with engine.begin() as conn:
            verify(app, conn)
            conn.execute(CreateSchema(name))
            verify(app, conn, name)
            if not schema_only:
                db.metadata.create_all(conn)
    try:
        yield app
    finally:
        with app.app_context():
            db.session.remove()
            with engine.begin() as conn:
                verify(app, conn, name)
                conn.execute(DropSchema(name, cascade=True))
            engine.dispose()


def seed(app):
    with app.app_context():
        ids = {}
        for name in ("admin", "company", "other", "pending", "alice", "bob", "low", "outsider"):
            role = "company" if name in ("company", "other", "pending") else "admin" if name == "admin" else "student"
            user = User(email=name+"@example.org", role=role, password_hash=HASH)
            db.session.add(user)
            if role == "student":
                user.student_profile = StudentProfile(name=name, branch=BRANCH, year=4, cgpa=4 if name == "low" else 9)
            if role == "company":
                user.company_profile = CompanyProfile(company_name=name, hr_contact="HR",
                    approval_status="Pending" if name == "pending" else "Approved")
            db.session.flush()
            ids[name] = user.id
        company = db.session.get(User, ids["company"]).company_profile
        for status in ("Closed", "Approved"):
            drive = PlacementDrive(company_profile=company, job_title=status+" Engineer", job_description="Build",
                eligibility_branch=BRANCH, eligibility_branches='["Computer Science (CSE)"]',
                eligibility_cgpa=7, eligibility_year=4, application_deadline=NOW.replace(year=2099), status=status)
            db.session.add(drive)
            db.session.flush()
            ids[status] = drive.id
            if status == "Closed":
                for name in ("alice", "bob"):
                    row = Application(student_profile=db.session.get(User, ids[name]).student_profile, drive=drive)
                    db.session.add(row)
                    db.session.flush()
                    ids[name+"_app"] = row.id
        db.session.commit()
        return SimpleNamespace(**ids)


class World:
    def __init__(self, app, clock):
        self.app, self.clock, self.ids = app, clock, seed(app)
        self.company = f"/api/company/drives/{self.ids.Closed}/assessment"
        self.decision = f"/api/company/application/{self.ids.alice_app}"
        self.reason = f"/api/student/applications/{self.ids.alice_app}/rejection-reason"

    def client(self, name):
        client = self.app.test_client()
        if name:
            with client.session_transaction() as session:
                session.update(_user_id=str(getattr(self.ids, name)), _fresh=True, csrf_token="lab")
        return client

    def call(self, name, path, method="GET", code=200, **kwargs):
        kwargs.setdefault("headers", {"X-CSRF-Token": "lab"})
        response = self.client(name).open(path, method=method, **kwargs)
        assert response.status_code == code, response.get_data(as_text=True)
        body = response.get_json()
        assert body["success"] is (code < 400), body
        if code >= 400:
            assert body["error"]
        return body

    def draft(self, **changes):
        data = self.call("company", self.company, "POST", 201, data=form(**changes))["assessment"]
        self.exam = data["id"]
        self.student = f"/api/student/assessments/{self.exam}"
        return self

    def publish(self):
        self.call("company", self.company+"/start", "POST")
        return self

    def start(self, name="alice"):
        data = self.call(name, self.student+"/start", "POST")
        self.a, self.b = [q["id"] for q in data["questions"]]
        return data

    def submit(self, name="alice", passed=True):
        self.start(name)
        self.call(name, self.student+"/submit", "POST", json={"revision": 0,
            "answers": {str(self.a): ["A"], str(self.b): ["B"] if passed else []}})
        return self
