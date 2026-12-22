import csv
import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from io import StringIO
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import or_

from models import Application, Assessment, AssessmentAttempt, AssessmentEvent, AssessmentQuestion, db, utc_now

HEADER = "question_type,question,option_a,option_b,option_c,option_d,correct_answers,marks"
MARK_UNIT = Decimal("0.0001")
MAX_MARKS = Decimal("9999999999.9999")
LABELS = tuple("ABCD")
MAX_BYTES = 1024 * 1024
MAX_QUESTIONS = 250


class AnswerConflict(Exception):
    """A different version of this attempt was saved first."""


def result_available(application, exam):
    """A cutoff describes qualification, never the company's decision."""
    if exam is None:
        return True
    attempt = application.attempt
    return bool(
        exam.drive_id == application.drive_id and exam.state in ("Active", "Completed")
        and attempt and attempt.assessment_id == exam.id
        and attempt.status == "Completed" and attempt.submitted_at is not None
        and attempt.score is not None and utc_now() >= release_time(exam, attempt)
    )


def can_shortlist(application, exam):
    return application.status == "Applied" and result_available(application, exam)


def can_reject(application, exam):
    return (application.status in ("Applied", "Shortlisted", "Interview Scheduled")
            and result_available(application, exam))


def parse_marks(value, label):
    # Plain decimal notation only. Never silently truncate a company's weights.
    raw = str(value).strip()
    if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]{1,4})?|\.[0-9]{1,4})", raw):
        raise ValueError(f"{label} must be a non-negative number with up to four decimal places.")
    amount = Decimal(raw)
    if amount > MAX_MARKS:
        raise ValueError(f"{label} cannot exceed {MAX_MARKS}.")
    return amount


def valid_selection(question, choices, *, key=False):
    if not isinstance(choices, list) or len(choices) > 4:
        return False
    if any(label not in LABELS for label in choices) or len(set(choices)) != len(choices):
        return False
    if question.question_type == "MCQ":
        return len(choices) == 1 if key else len(choices) <= 1
    return question.question_type == "MSQ" and (not key or len(choices) >= 2)


def question_error(q):
    if q.question_type not in ("MCQ", "MSQ"):
        return "Use MCQ or MSQ."
    if not q.question.strip():
        return "Question text is required."
    if set(q.options) != set(LABELS) or not all(v.strip() for v in q.options.values()):
        return "Provide four non-empty options."
    if len({v.strip() for v in q.options.values()}) != 4:
        return "Options must be distinct."
    if any(v not in LABELS for v in q.correct_answers):
        return "Use labels A through D separated by |."
    if len(set(q.correct_answers)) != len(q.correct_answers):
        return "Do not repeat answer labels."
    if not valid_selection(q, q.correct_answers, key=True):
        return ("MCQ requires exactly one answer." if q.question_type == "MCQ"
                else "MSQ requires at least two answers.")
    return None


def parse_questions(upload):
    if not upload:
        raise ValueError("Choose a CSV file.")
    raw = upload.stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("The CSV must be at most 1 MiB.")
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        line = raw[:exc.start].count(b"\n") + 1
        raise ValueError(f"Row {line}: use UTF-8 encoding.") from exc
    if not content.strip():
        raise ValueError("The CSV is empty.")
    rows = csv.reader(StringIO(content, newline=""), strict=True)
    questions = []
    try:
        if [v.strip() for v in next(rows, [])] != HEADER.split(","):
            raise ValueError("Row 1: expected " + HEADER)
        for position, row in enumerate(rows, 1):
            if position > MAX_QUESTIONS:
                raise ValueError(f"Row {rows.line_num}: maximum 250 questions.")
            if len(row) != 8 or any("\0" in v for v in row):
                raise ValueError(f"Row {rows.line_num}: expected eight valid columns including marks.")
            kind, text, *options, answers, marks = [v.strip() for v in row]
            q = AssessmentQuestion(
                position=position, question_type=kind, question=text,
                marks=parse_marks(marks, f"Row {rows.line_num}: marks"),
                options=dict(zip(LABELS, options)), correct_answers=answers.split("|"),
            )
            problem = question_error(q)
            if problem:
                raise ValueError(f"Row {rows.line_num}: {problem}")
            questions.append(q)
    except csv.Error as exc:
        raise ValueError(f"Row {rows.line_num}: malformed CSV.") from exc
    if not questions:
        raise ValueError("Include at least one question.")
    return questions


def assessment_zone():
    return ZoneInfo(current_app.config.get("CELERY_TIMEZONE", "Asia/Kolkata"))


def day_window(day):
    # Convert each midnight independently. Local days need not last 24 hours.
    zone = assessment_zone()
    try:
        start = datetime.combine(day, time.min, zone).astimezone(timezone.utc)
        end = datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(timezone.utc)
    except OverflowError as exc:
        raise ValueError("Choose a valid assessment date.") from exc
    if end <= start or end <= utc_now():
        raise ValueError("Choose today or a future assessment date.")
    return start, end


def configure_draft(exam, form, upload):
    day = exam.scheduled_date
    if "scheduled_date" in form:
        try:
            day = date.fromisoformat(form["scheduled_date"])
        except ValueError as exc:
            raise ValueError("Choose a valid assessment date.") from exc
    if not day:
        raise ValueError("Choose the assessment date.")
    day_window(day)
    title = form.get("title", exam.title or "").strip()
    if not title or len(title) > 120 or "\0" in title:
        raise ValueError("Use a title of 1 to 120 characters.")
    questions = parse_questions(upload) if upload is not None or not exam.id else None
    maximum = sum(q.marks for q in (questions or exam.questions))
    if maximum > MAX_MARKS:
        raise ValueError(f"Total marks cannot exceed {MAX_MARKS}.")
    mark = form.get("passing_mark", exam.passing_mark)
    passing = parse_marks(mark, "Passing mark") if mark not in (None, "") else None
    try:
        duration = int(form.get("duration_minutes", exam.duration_minutes or ""))
        delay = int(form.get("delay_minutes", exam.delay_minutes or 0))
    except ValueError as exc:
        raise ValueError("Use whole numbers for minutes.") from exc
    if not 1 <= duration <= 1440 or not 0 <= delay <= 43200:
        raise ValueError("Choose 1 to 1440 minutes and a delay of 0 to 43200 minutes.")
    if passing is not None and passing > maximum:
        raise ValueError(f"Passing mark must be between zero and {maximum}.")

    # Only release the old unique positions once the entire replacement is valid.
    if questions:
        if exam.id:
            remove_questions(exam)
        exam.questions = questions
        exam.question_count = len(questions)
    exam.maximum = maximum
    exam.title = title
    exam.scheduled_date = day
    exam.duration_minutes = duration
    exam.delay_minutes = delay
    exam.passing_mark = passing


def remove_questions(exam):
    for question in exam.questions:
        db.session.delete(question)
    db.session.flush()
    db.session.expire(exam, ["questions"])


def activation_problem(drive, exam, applicant_count):
    if exam.state != "Draft":
        return "Assessment has already started."
    if not exam.scheduled_date:
        return "Edit this draft to choose an assessment date."
    try:
        day_window(exam.scheduled_date)
    except ValueError as exc:
        return str(exc)
    if drive.company_profile.approval_status != "Approved" or drive.status not in ("Approved", "Closed"):
        return "This drive is unavailable."
    if drive.status != "Closed" and (not drive.application_deadline or utc_now() <= drive.application_deadline):
        return "Close applications or wait until the application deadline before starting this assessment."
    if not applicant_count:
        return "At least one applicant is required."
    if not exam.questions or len(exam.questions) != exam.question_count:
        return "Replace the question CSV before starting."
    for q in exam.questions:
        problem = question_error(q)
        if problem:
            return f"Question {q.position}: {problem}"
    return None


def activate_exam(drive, exam):
    count = Application.query.filter_by(drive_id=drive.id).count()
    problem = activation_problem(drive, exam, count)
    if problem:
        raise ValueError(problem)
    exam.starts_at, exam.ends_at = day_window(exam.scheduled_date)
    exam.state = "Active"


def update_answers(exam, attempt, payload, submit, now):
    answers = payload.get("answers")
    revision = payload.get("revision")
    if type(revision) is not int or revision < 0:
        raise ValueError("An answer revision is required.")
    if revision != attempt.answer_revision:
        raise AnswerConflict()
    questions = {str(q.id): q for q in exam.questions}
    if not isinstance(answers, dict) or len(answers) > len(questions) or any(
        key not in questions or not valid_selection(questions[key], choices)
        for key, choices in answers.items()
    ):
        raise ValueError("Invalid question or selection.")
    marked = payload.get("marked", attempt.marked)
    if (not isinstance(marked, list) or len(marked) > len(questions)
            or any(type(qid) is not int or str(qid) not in questions for qid in marked)
            or len(set(marked)) != len(marked)):
        raise ValueError("Invalid review questions.")
    attempt.marked = marked
    attempt.answers = answers
    attempt.answer_revision += 1
    if submit:
        finalize(exam, attempt, now)


def record_activity(attempt, kind, now, event_id):
    if kind not in ("blur", "focus", "hidden", "visible"):
        raise ValueError("Invalid activity.")
    if (not isinstance(event_id, str) or len(event_id) != 32
            or any(c not in "0123456789abcdef" for c in event_id)):
        raise ValueError("Invalid activity identifier.")
    # The route holds the application row lock through commit. Check retries
    # before changing either the counter or the current focus state.
    previous = AssessmentEvent.query.filter_by(attempt_id=attempt.id, event_id=event_id).first()
    if previous:
        if previous.kind != kind:
            raise ValueError("Activity identifier already used for a different event.")
        return
    away = kind in ("blur", "hidden")
    if away and not attempt.away:
        attempt.focus_losses += 1
    attempt.away = away
    db.session.add(AssessmentEvent(attempt_id=attempt.id, event_id=event_id,
                                   kind=kind, recorded_at=now))


def question_credit(question, answers):
    selected = set(answers.get(str(question.id), []))
    correct = set(question.correct_answers)
    if not selected or not selected.issubset(correct):
        return Fraction(0)
    if question.question_type == "MCQ":
        return Fraction(question.marks) if selected == correct else Fraction(0)
    return Fraction(question.marks) * len(selected) / len(correct)


def rounded(value, unit=MARK_UNIT):
    """Round once after summing exact credits, with ties rounded up."""
    return (Decimal(value.numerator) / value.denominator).quantize(unit, rounding=ROUND_HALF_UP)


def average_score(attempts):
    scores = [Fraction(a.score) for a in attempts if a and a.submitted_at and a.score is not None]
    return float(rounded(sum(scores) / len(scores))) if scores else None


def finalize(exam, attempt, submitted_at):
    total = sum((question_credit(q, attempt.answers) for q in exam.questions), Fraction(0))
    # Compare the stored four-place score with the cutoff. Calculate percentage
    # from exact credit to avoid compounding rounding on small question weights.
    attempt.score = rounded(total)
    attempt.percentage = (rounded(total * 100 / Fraction(attempt.maximum), Decimal("0.01"))
                          if attempt.maximum else Decimal(0))
    attempt.status = "Completed"
    attempt.submitted_at = submitted_at


def attempt_deadline(exam, attempt):
    if attempt and attempt.deadline:
        return min(attempt.deadline, exam.ends_at)
    return exam.ends_at


def expire_attempt(exam, attempt, now):
    if attempt and not attempt.submitted_at and now >= attempt_deadline(exam, attempt):
        finalize(exam, attempt, attempt_deadline(exam, attempt))
        return True
    return False


def expire_due(drive_ids=None):
    # Exclusive lock waits for in-flight saves holding shared assessment locks.
    now = utc_now()
    individual = AssessmentAttempt.query.filter(
        AssessmentAttempt.assessment_id == Assessment.id,
        AssessmentAttempt.status == "In Progress", AssessmentAttempt.deadline <= now
    ).exists()
    due = Assessment.query.filter(Assessment.state == "Active", or_(Assessment.ends_at <= now, individual))
    if drive_ids is not None:
        due = due.filter(Assessment.drive_id.in_(drive_ids))
    exams = due.order_by(Assessment.id).populate_existing().with_for_update().all()
    for exam in exams:
        now = utc_now()
        attempts = AssessmentAttempt.query.filter_by(assessment_id=exam.id, status="In Progress")
        if now < exam.ends_at:
            attempts = attempts.filter(AssessmentAttempt.deadline <= now)
        for attempt in attempts.populate_existing():
            expire_attempt(exam, attempt, now)
        if now >= exam.ends_at:
            exam.state = "Completed"
    if exams:
        db.session.commit()


def release_time(exam, attempt):
    if attempt and attempt.submitted_at:
        return attempt.submitted_at + timedelta(minutes=exam.delay_minutes)
    return None


def qualification(exam, attempt):
    if not attempt and exam.state == "Completed":
        return "Missed"
    if not attempt or not attempt.submitted_at or attempt.score is None:
        return "Pending"
    if exam.passing_mark is None:
        return "No Cutoff"
    return "Qualified" if attempt.score >= exam.passing_mark else "Below Cutoff"
