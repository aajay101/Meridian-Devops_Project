from datetime import timedelta

from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy.orm import joinedload

from models import (Application, Assessment, AssessmentAttempt, AssessmentEvent,
                    PlacementDrive, db, utc_now)
from routes.company import _get_owned_drive, _DriveAccessError
from services.assessment_service import (
    AnswerConflict, activate_exam, activation_problem, can_shortlist, configure_draft, expire_due,
    assessment_zone, attempt_deadline, average_score, expire_attempt, qualification, record_activity,
    release_time, remove_questions, update_answers,
)
from utils.validators import company_required, format_datetime, student_required

assessments_bp = Blueprint("assessments", __name__)
COMPANY_PATH = "/company/drives/<int:drive_id>/assessment"


@assessments_bp.before_request
def check_tab_account():
    # The session cookie can change in another tab. Never apply a draft from
    # the previous account to the new session, even on the same assessment.
    expected = request.headers.get("X-Assessment-User")
    if expected and current_user.is_authenticated and expected != str(current_user.id):
        return error("account_changed", 403)


@assessments_bp.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


def error(message, code=400):
    return jsonify(success=False, error=message), code


@assessments_bp.errorhandler(_DriveAccessError)
def drive_error(exc):
    return error(exc.error, exc.status_code)


def metadata(exam):
    now = utc_now()
    availability = exam.state
    if exam.state == "Active":
        availability = "Scheduled" if now < exam.starts_at else "Open" if now < exam.ends_at else "Completed"
    return dict(id=exam.id, title=exam.title, question_count=exam.question_count,
                maximum=float(exam.maximum),
                scheduled_date=exam.scheduled_date.isoformat() if exam.scheduled_date else None,
                timezone=assessment_zone().key, availability=availability,
                duration_minutes=exam.duration_minutes, state=exam.state,
                starts_at=format_datetime(exam.starts_at), ends_at=format_datetime(exam.ends_at))


def student_questions(exam):
    return [dict(id=q.id, question=q.question, question_type=q.question_type,
                 marks=float(q.marks), options=q.options) for q in exam.questions]


def company_questions(exam):
    return [dict(id=q.id, question=q.question, question_type=q.question_type,
                 marks=float(q.marks), options=q.options, correct_answers=q.correct_answers) for q in exam.questions]


def result(exam, application, *, company=False):
    attempt = application.attempt
    if attempt and attempt.assessment_id != exam.id:
        raise _DriveAccessError("Invalid assessment association.", 409)
    absent = "Missed" if exam.state == "Completed" else "Not Started"
    release = release_time(exam, attempt)
    pending = bool(release and not company and utc_now() < release)
    data = dict(status=attempt.status if attempt else absent, application_status=application.status,
                application_id=application.id, maximum=float(attempt.maximum if attempt else exam.maximum),
                submitted_at=format_datetime(attempt.submitted_at) if attempt else None,
                release_at=format_datetime(release), pending=pending,
                qualification="Pending" if pending else qualification(exam, attempt))
    if release and not pending and attempt.score is not None:
        data.update(score=float(attempt.score), percentage=float(attempt.percentage) if attempt.percentage is not None else None)
    if company:
        data.update(student=application.student_profile.name,
                    can_shortlist=can_shortlist(application, exam),
                    attempt_id=attempt.id if attempt else None,
                    focus_losses=attempt.focus_losses if attempt else 0)
    else:
        data["has_rejection_reason"] = application.has_rejection_reason
    return data


def student_metadata(exam, attempt=None):
    drive = exam.drive
    return {**metadata(exam), "company": drive.company_profile.company_name, "drive": drive.job_title,
            "closes_at": format_datetime(exam.ends_at),
            "ends_at": format_datetime(attempt_deadline(exam, attempt))}


@assessments_bp.errorhandler(413)
def upload_too_large(exc):
    return error("The CSV must be at most 1 MiB.", 413)


@assessments_bp.get(COMPANY_PATH)
@assessments_bp.get(COMPANY_PATH + "/results", defaults={"results_only": True})
@company_required
def company_assessment(drive_id, results_only=False):
    _, drive = _get_owned_drive(drive_id)
    expire_due([drive_id])
    exam = drive.assessment
    if not exam:
        return jsonify(success=True, assessment=None, timezone=assessment_zone().key,
                       server_time=format_datetime(utc_now()))
    applications = Application.query.filter_by(drive_id=drive_id)
    data = dict(**metadata(exam), passing_mark=float(exam.passing_mark) if exam.passing_mark is not None else None,
                delay_minutes=exam.delay_minutes)
    if not results_only:
        data["questions"] = company_questions(exam)
    if exam.state == "Draft":
        if results_only:
            return error("Assessment has not started.", 409)
        data["applicant_count"] = applications.count()
        data["activation_problem"] = activation_problem(drive, exam, data["applicant_count"])
        data["deadline"] = format_datetime(drive.application_deadline)
    else:
        rows = applications.options(
            joinedload(Application.student_profile), joinedload(Application.attempt).defer(AssessmentAttempt.answers)
        ).order_by(Application.id).all()
        data["results"] = [result(exam, a, company=True) for a in rows]
        data["average_score"] = average_score(a.attempt for a in rows)
    return jsonify(success=True, assessment=data, server_time=format_datetime(utc_now()))


@assessments_bp.route(COMPANY_PATH, methods=["POST", "PATCH", "DELETE"])
@assessments_bp.post(COMPANY_PATH + "/start", defaults={"starting": True})
@company_required
def manage_assessment(drive_id, starting=False):
    company, drive = _get_owned_drive(drive_id)
    # Reload after waiting for concurrent applications or drive closure.
    db.session.refresh(drive, with_for_update=True)
    if company.approval_status != "Approved" or drive.status not in ("Approved", "Closed"):
        return error("This drive is unavailable.", 403)
    exam = Assessment.query.filter_by(drive_id=drive_id).with_for_update().first()
    creating = request.method == "POST" and not starting
    if creating and exam:
        return error("This drive already has an assessment.", 409)
    if not creating and not exam:
        return error("Assessment not found.", 404)
    if exam and exam.state != "Draft":
        return error("Only drafts can be changed or started.", 409)
    if request.method == "DELETE":
        remove_questions(exam)
        db.session.delete(exam)
        db.session.commit()
        return jsonify(success=True)
    try:
        if starting:
            activate_exam(drive, exam)
        else:
            request.max_content_length = 2 * 1024 * 1024
            allowed = {"title", "duration_minutes", "delay_minutes", "passing_mark", "scheduled_date"}
            if set(request.form) - allowed or set(request.files) - {"questions"}:
                return error("Unexpected assessment fields.")
            if not request.form and not request.files:
                return error("Supply assessment form fields or a question CSV.")
            if creating:
                exam = Assessment(drive_id=drive_id)
            configure_draft(exam, request.form, request.files.get("questions"))
            db.session.add(exam)
    except ValueError as exc:
        db.session.rollback()
        return error(str(exc), 409 if starting else 400)
    db.session.commit()
    return jsonify(success=True, assessment=metadata(exam)), 201 if creating else 200


@assessments_bp.get(COMPANY_PATH + "/attempts/<int:attempt_id>/activity")
@company_required
def activity_history(drive_id, attempt_id):
    _, drive = _get_owned_drive(drive_id)
    expire_due([drive_id])
    exam = drive.assessment
    if not exam:
        return error("Assessment not found.", 404)
    attempt = AssessmentAttempt.query.join(AssessmentAttempt.application).filter(
        AssessmentAttempt.id == attempt_id, AssessmentAttempt.assessment_id == exam.id,
        Application.drive_id == drive_id,
    ).first()
    if not attempt:
        return error("Attempt not found.", 404)
    events = AssessmentEvent.query.filter_by(attempt_id=attempt.id).order_by(
        AssessmentEvent.recorded_at, AssessmentEvent.id
    )
    return jsonify(success=True, student=attempt.application.student_profile.name,
                   title=exam.title, starts_at=format_datetime(exam.starts_at),
                   started_at=format_datetime(attempt.started_at),
                   submitted_at=format_datetime(attempt.submitted_at),
                   focus_losses=attempt.focus_losses,
                   events=[dict(kind=e.kind, at=format_datetime(e.recorded_at)) for e in events])


@assessments_bp.get("/student/assessments/<int:exam_id>/result")
@assessments_bp.get("/student/assessments/<int:exam_id>/status", defaults={"status_only": True})
@student_required
def student_result(exam_id, status_only=False):
    student = current_user.student_profile
    if not student:
        return error("No student profile.", 403)
    application = Application.query.join(Assessment, Assessment.drive_id == Application.drive_id).filter(
        Assessment.id == exam_id, Application.student_profile_id == student.id
    ).first()
    if not application:
        return error("Application required.", 403)
    expire_due([application.drive_id])
    # Use the same lock order as save/submit. The deadline can pass while
    # waiting for an in-flight write, even after the general expiry sweep.
    exam = Assessment.query.filter_by(id=exam_id).with_for_update(read=True).first()
    db.session.refresh(application, with_for_update=True)
    if not exam or exam.state == "Draft":
        return error("This assessment has not been published yet.", 409)
    now = utc_now()
    if now < exam.starts_at:
        return error(f"This assessment opens on {exam.scheduled_date} ({assessment_zone().key}).", 409)
    attempt = application.attempt
    if not attempt or attempt.assessment_id != exam.id:
        return error("This assessment has ended." if now >= exam.ends_at else "No attempt found.", 404)
    finalized = expire_attempt(exam, attempt, now)
    timing = dict(assessment_id=exam.id, attempt_id=attempt.id, state=exam.state,
                  status=attempt.status, submitted_at=format_datetime(attempt.submitted_at),
                  ends_at=format_datetime(attempt_deadline(exam, attempt)), server_time=format_datetime(now))
    if finalized:
        db.session.commit()
    if status_only:
        return jsonify(success=True, **timing)
    if not attempt.submitted_at:
        return jsonify(success=False, error="attempt_in_progress", **timing), 409
    return jsonify(success=True, **timing,
                   result={**student_metadata(exam, attempt), **result(exam, application)})


@assessments_bp.get("/student/assessments")
@student_required
def dashboard():
    student = current_user.student_profile
    if not student:
        return error("No student profile.", 403)
    mine = Application.query.filter_by(student_profile_id=student.id)
    expire_due(mine.with_entities(Application.drive_id).statement)
    rows = mine.join(Assessment, Assessment.drive_id == Application.drive_id).options(
        joinedload(Application.attempt),
        joinedload(Application.drive).joinedload(PlacementDrive.company_profile),
        joinedload(Application.drive).joinedload(PlacementDrive.assessment),
    ).order_by(Assessment.created_at.desc())
    items = []
    for application in rows:
        drive = application.drive
        exam = drive.assessment
        items.append({**student_metadata(exam, application.attempt), **result(exam, application)})
    return jsonify(success=True, assessments=items, server_time=format_datetime(utc_now()))


@assessments_bp.post("/student/assessments/<int:exam_id>/<action>")
@student_required
def take_assessment(exam_id, action):
    student = current_user.student_profile
    if not student or action not in ("start", "save", "submit", "activity"):
        return error("Unavailable.", 404)
    payload = request.get_json(silent=True)
    if action != "start" and not isinstance(payload, dict):
        return error("Expected JSON.")
    # Shared exam lock permits simultaneous applicants. Serialize each student's
    # requests on their application, including the first attempt creation.
    exam = Assessment.query.filter_by(id=exam_id).with_for_update(read=True).first()
    if not exam:
        return error("Unavailable.", 404)
    application = Application.query.filter_by(
        student_profile_id=student.id, drive_id=exam.drive_id
    ).with_for_update().first()
    if not application:
        return error("Application required.", 403)
    attempt = application.attempt
    if attempt and attempt.assessment_id != exam.id:
        return error("Attempt unavailable.", 409)
    now = utc_now()
    if exam.state == "Draft":
        return error("This assessment has not been published yet.", 409)
    if now < exam.starts_at:
        return error(f"This assessment opens on {exam.scheduled_date} ({assessment_zone().key}).", 409)
    deadline = attempt_deadline(exam, attempt)
    finalized = expire_attempt(exam, attempt, now)
    if exam.state != "Active" or now >= deadline or (attempt and attempt.submitted_at):
        response = jsonify(success=False, error="This assessment has ended." if now >= deadline else "Already submitted.",
                       has_attempt=bool(attempt),
                       submitted=bool(attempt and attempt.submitted_at),
                       submitted_at=format_datetime(attempt.submitted_at) if attempt else None,
                       ends_at=format_datetime(deadline), expired=now >= deadline)
        if finalized:
            db.session.commit()
        return response, 409
    if action == "start":
        questions = student_questions(exam)
        if not attempt:
            # Start the timer only once the paper is ready. A slow question
            # load must not consume the student's duration or cross midnight.
            now = utc_now()
            if now >= exam.ends_at:
                return error("This assessment has ended.", 409)
            attempt = AssessmentAttempt(application_id=application.id, assessment_id=exam.id,
                                        maximum=exam.maximum, started_at=now)
            if exam.scheduled_date:
                attempt.deadline = min(exam.ends_at, now + timedelta(minutes=exam.duration_minutes))
            db.session.add(attempt)
            db.session.flush()
        response = dict(assessment=student_metadata(exam, attempt), revision=attempt.answer_revision,
                        attempt_id=attempt.id, user_id=current_user.id,
                        questions=questions,
                        answers=attempt.answers, marked=attempt.marked, server_time=format_datetime(utc_now()))
        if utc_now() >= attempt_deadline(exam, attempt):
            db.session.rollback()
            return error("The assessment window has ended. Check your dashboard.", 409)
        db.session.commit()
        return jsonify(success=True, **response)
    if not attempt:
        return error("Start the test first.", 409)
    try:
        if action == "activity":
            record_activity(attempt, payload.get("kind"), now, payload.get("event_id"))
        else:
            update_answers(exam, attempt, payload, action == "submit", now)
    except AnswerConflict:
        return jsonify(success=False, error="stale_answers", answers=attempt.answers, marked=attempt.marked,
                       revision=attempt.answer_revision, server_time=format_datetime(utc_now())), 409
    except ValueError as exc:
        return error(str(exc))
    revision = attempt.answer_revision
    db.session.commit()
    return jsonify(success=True, revision=revision, server_time=format_datetime(utc_now()))
