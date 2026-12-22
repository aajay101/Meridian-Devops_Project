
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone_number = db.Column(db.String(10), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    student_profile = db.relationship(
        "StudentProfile",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )

    company_profile = db.relationship(
        "CompanyProfile",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        unique=True,
        nullable=False,
    )
    name = db.Column(db.String(120), nullable=False)
    branch = db.Column(db.String(80), nullable=False)
    cgpa = db.Column(db.Float, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    resume_path = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    user = db.relationship("User", back_populates="student_profile")

    applications = db.relationship(
        "Application",
        back_populates="student_profile",
        cascade="all, delete-orphan",
    )


class CompanyProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        unique=True,
        nullable=False,
    )
    company_name = db.Column(db.String(120), nullable=False)
    hr_contact = db.Column(db.String(120), nullable=False)
    website = db.Column(db.String(255), nullable=True)
    approval_status = db.Column(
        db.String(30),
        default="Pending",
        nullable=False,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    user = db.relationship("User", back_populates="company_profile")

    placement_drives = db.relationship(
        "PlacementDrive",
        back_populates="company_profile",
        cascade="all, delete-orphan",
    )


class PlacementDrive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("company_profile.id"),
        nullable=False,
    )

    job_title = db.Column(db.String(120), nullable=False)
    job_description = db.Column(db.Text, nullable=False)

    eligibility_branches = db.Column(
        db.Text,
        nullable=False,
        default="[]",
    )

    eligibility_branch = db.Column(
        db.String(80),
        nullable=False,
    )  # Deprecated: use eligibility_branches

    eligibility_cgpa = db.Column(db.Float, nullable=False)
    eligibility_year = db.Column(db.Integer, nullable=False)

    eligibility_year_mode = db.Column(
        db.String(10),
        nullable=False,
        default="exact",
    )

    application_deadline = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    status = db.Column(
        db.String(30),
        default="Pending",
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    company_profile = db.relationship(
        "CompanyProfile",
        back_populates="placement_drives",
    )

    applications = db.relationship(
        "Application",
        back_populates="drive",
        cascade="all, delete-orphan",
    )


class Application(db.Model):
    __table_args__ = (
        db.UniqueConstraint(
            "student_profile_id",
            "drive_id",
            name="uq_student_drive",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profile.id"),
        nullable=False,
    )

    drive_id = db.Column(
        db.Integer,
        db.ForeignKey("placement_drive.id"),
        nullable=False,
    )

    application_date = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    status = db.Column(
        db.String(30),
        default="Applied",
        nullable=False,
    )

    resume_path = db.Column(db.String(255), nullable=True)
    interview_datetime = db.Column(db.DateTime(timezone=True), nullable=True)
    interview_location = db.Column(db.String(255), nullable=True)
    remarks = db.Column(db.Text, nullable=True)

    selection_date = db.Column(db.DateTime(timezone=True), nullable=True)

    offer_status = db.Column(
        db.String(20),
        nullable=True,
    )  # NULL, Pending, Accepted, Declined, Auto Declined

    student_profile = db.relationship(
        "StudentProfile",
        back_populates="applications",
    )

    drive = db.relationship(
        "PlacementDrive",
        back_populates="applications",
    )

    @property
    def has_rejection_reason(self):
        return self.status == "Rejected" and bool((self.remarks or "").strip())


class ExportJob(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    task_id = db.Column(
        db.String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profile.id"),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class ReminderRun(db.Model):
    """Durable idempotency record for the daily reminder batch."""

    run_date = db.Column(db.Date, primary_key=True)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="running",
    )

    started_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )


class Assessment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    drive_id = db.Column(db.ForeignKey("placement_drive.id", ondelete="RESTRICT"),
                         nullable=False, unique=True)
    title = db.Column(db.String(120), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    question_count = db.Column(db.Integer, nullable=False)
    maximum = db.Column(db.Numeric(14, 4), nullable=False)
    passing_mark = db.Column(db.Numeric(14, 4))
    delay_minutes = db.Column(db.Integer, nullable=False)
    state = db.Column(db.String(16), nullable=False, default="Draft")
    scheduled_date = db.Column(db.Date)
    starts_at = db.Column(db.DateTime(timezone=True))
    ends_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    drive = db.relationship("PlacementDrive", backref=db.backref(
        "assessment", uselist=False, passive_deletes="all"))
    questions = db.relationship("AssessmentQuestion", order_by="AssessmentQuestion.position")
    __table_args__ = (db.Index("ix_assessment_expiry", "state", "ends_at"),)


class AssessmentQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.ForeignKey("assessment.id"), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    question_type = db.Column(db.String(3), nullable=False)
    question = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)
    correct_answers = db.Column(db.JSON, nullable=False)
    marks = db.Column(db.Numeric(14, 4), nullable=False, server_default=db.text("1"))
    __table_args__ = (db.UniqueConstraint("assessment_id", "position"),
                      db.CheckConstraint("marks >= 0", name="ck_question_marks_nonnegative"))


class AssessmentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.ForeignKey("assessment.id"), nullable=False, index=True)
    application_id = db.Column(db.ForeignKey("application.id", ondelete="RESTRICT"),
                               nullable=False, unique=True)
    answers = db.Column(db.JSON, nullable=False, default=dict)
    marked = db.Column(db.JSON, nullable=False, default=list, server_default=db.text("'[]'"))
    deadline = db.Column(db.DateTime(timezone=True), index=True)
    answer_revision = db.Column(db.Integer, nullable=False, server_default=db.text("0"))
    score = db.Column(db.Numeric(14, 4))
    maximum = db.Column(db.Numeric(14, 4), nullable=False)
    percentage = db.Column(db.Numeric(5, 2))
    status = db.Column(db.String(20), default="In Progress", nullable=False)
    started_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    submitted_at = db.Column(db.DateTime(timezone=True))
    focus_losses = db.Column(db.Integer, nullable=False, default=0)
    away = db.Column(db.Boolean, nullable=False, default=False)

    application = db.relationship("Application", backref=db.backref(
        "attempt", uselist=False, passive_deletes="all"))


class AssessmentEvent(db.Model):
    __table_args__ = (db.UniqueConstraint("attempt_id", "event_id", name="uq_attempt_event"),)
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(32), nullable=True)
    attempt_id = db.Column(db.ForeignKey("assessment_attempt.id"), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)
    recorded_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
