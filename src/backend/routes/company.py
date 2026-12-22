import json
import math
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from models import Application, PlacementDrive, StudentProfile, User, db
from services.assessment_service import can_reject, can_shortlist, expire_due
from utils.cache_utils import (
    cache,
    invalidate_admin_companies,
    invalidate_admin_drives,
    invalidate_application_status,
    invalidate_company_applicants,
    invalidate_company_drive,
    invalidate_company_profile,
    invalidate_drive_created,
    invalidate_drive_deleted,
    invalidate_drive_status,
)
from utils.validators import company_required, format_datetime, is_safe_website, normalize_indian_phone_number, validate_branches

company_bp = Blueprint("company", __name__)


def _applicant_cache_key(suffix):
    company_profile = getattr(current_user, "company_profile", None)
    company_id = getattr(company_profile, "id", "none")
    drive_id = request.view_args.get("drive_id", "unknown")
    return f"company:{company_id}:drive:{drive_id}:{suffix}"


def _json_object():
    """Return a JSON object, an empty object for an empty body, or None."""
    data = request.get_json(silent=True)
    if data is None:
        return {} if not request.data else None
    return data if isinstance(data, dict) else None


def _safe_json_loads(raw, default=None):
    if not raw:
        return default if default is not None else []
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default if default is not None else []


def _as_utc(value):
    """Normalize incoming datetime values to UTC before database persistence."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@company_bp.route("/health")
def health():
    return jsonify({"status": "ok", "scope": "company"})


@company_bp.route("/profile")
@company_required
def get_profile():
    cp = _get_company_profile()
    if not cp:
        return jsonify({"success": False, "error": "no_company_profile"}), 403

    cache_key = f"company:{cp.id}:profile"
    cached = cache.get(cache_key)
    if cached is not None:
        return jsonify(cached)

    u = cp.user
    response = {
        "success": True,
        "company": {
            "company_profile_id": cp.id,
            "company_name": cp.company_name,
            "hr_contact": cp.hr_contact,
            "website": cp.website,
            "approval_status": cp.approval_status,
            "email": u.email,
            "phone_number": u.phone_number,
            "created_at": format_datetime(cp.created_at),
        },
    }
    cache.set(cache_key, response, timeout=300)
    return jsonify(response)


@company_bp.route("/profile", methods=["PUT"])
@company_required
def update_profile():
    cp = _get_company_profile()
    if not cp:
        return jsonify({"success": False, "error": "no_company_profile"}), 403

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400
    errors = []

    if "company_name" in data:
        val = data["company_name"]
        if not val or not isinstance(val, str) or not val.strip():
            errors.append("company_name is required")
        elif len(val) > 120:
            errors.append("company_name must be 120 characters or less")

    if "hr_contact" in data:
        val = data["hr_contact"]
        if not val or not isinstance(val, str) or not val.strip():
            errors.append("hr_contact is required")
        elif not val.isdigit() or len(val) != 10:
            errors.append("hr_contact must be a 10-digit number")
        elif len(val) > 120:
            errors.append("hr_contact must be 120 characters or less")

    if "website" in data:
        val = data["website"]
        if val is not None and val != "" and not isinstance(val, str):
            errors.append("website must be a string")
        elif isinstance(val, str) and len(val) > 255:
            errors.append("website must be 255 characters or less")
        if not is_safe_website(val):
            errors.append("website must be an absolute HTTP(S) URL")

    phone_number = None
    if "phone_number" in data:
        phone_number = normalize_indian_phone_number(data["phone_number"])
        if not phone_number:
            errors.append("phone_number must be a valid Indian mobile number")

    if errors:
        return jsonify({"success": False, "error": "validation_failed", "details": errors}), 400

    if "company_name" in data:
        cp.company_name = data["company_name"].strip()
    if "hr_contact" in data:
        cp.hr_contact = data["hr_contact"].strip()
    if "website" in data:
        cp.website = data["website"].strip() if data["website"] else None
    if phone_number:
        existing_user = User.query.filter(
            User.phone_number == phone_number,
            User.id != current_user.id,
        ).first()
        if existing_user:
            return jsonify({"success": False, "error": "phone_number_exists"}), 409
        current_user.phone_number = phone_number

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"success": False, "error": "phone_number_exists"}), 409
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_company_profile(cp.id)
    invalidate_admin_companies()

    u = cp.user
    return jsonify({
        "success": True,
        "company": {
            "company_profile_id": cp.id,
            "company_name": cp.company_name,
            "hr_contact": cp.hr_contact,
            "website": cp.website,
            "approval_status": cp.approval_status,
            "email": u.email,
            "phone_number": u.phone_number,
            "created_at": format_datetime(cp.created_at),
        },
    })


@company_bp.route("/protected")
@company_required
def protected():
    return jsonify({"success": True, "scope": "company"})


@company_bp.route("/dashboard")
@company_required
def dashboard():
    cp = current_user.company_profile
    if not cp:
        return jsonify({"success": False, "error": "no_company_profile"}), 403

    cache_key = f"company:{cp.id}:dashboard"
    cached = cache.get(cache_key)
    if cached is not None:
        return jsonify(cached)

    drives = PlacementDrive.query.filter_by(company_profile_id=cp.id).all()

    total_drives = len(drives)
    approved = sum(1 for d in drives if d.status == "Approved")
    pending = sum(1 for d in drives if d.status == "Pending")
    closed = sum(1 for d in drives if d.status == "Closed")

    drive_ids = [d.id for d in drives]
    applicant_counts = {}
    if drive_ids:
        rows = (
            db.session.query(Application.drive_id, func.count(Application.id))
            .filter(Application.drive_id.in_(drive_ids))
            .group_by(Application.drive_id)
            .all()
        )
        applicant_counts = dict(rows)

    total_applicants = sum(applicant_counts.values())

    recent = sorted(drives, key=lambda d: d.created_at, reverse=True)[:5]
    recent_drives = [
        {
            "drive_id": d.id,
            "job_title": d.job_title,
            "status": d.status,
            "application_deadline": format_datetime(d.application_deadline),
            "applicants": applicant_counts.get(d.id, 0),
        }
        for d in recent
    ]

    response = {
        "success": True,
        "total_drives": total_drives,
        "approved_drives": approved,
        "pending_drives": pending,
        "closed_drives": closed,
        "total_applicants": total_applicants,
        "recent_drives": recent_drives,
    }
    cache.set(cache_key, response, timeout=120)
    return jsonify(response)


def _get_company_profile():
    return current_user.company_profile


def _get_owned_drive(drive_id):
    """Returns (company_profile, drive) or raises _DriveAccessError."""
    cp = _get_company_profile()
    if not cp:
        raise _DriveAccessError("no_company_profile", 403)
    drive = db.session.get(PlacementDrive, drive_id)
    if not drive:
        raise _DriveAccessError("not_found", 404)
    if drive.company_profile_id != cp.id:
        raise _DriveAccessError("forbidden", 403)
    return cp, drive


class _DriveAccessError(Exception):
    def __init__(self, error, status_code):
        self.error = error
        self.status_code = status_code


def _parse_float(value):
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def _parse_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and not value.is_integer():
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _check_string(data, field, max_length, errors):
    val = data.get(field)
    if val is not None and isinstance(val, str) and len(val) > max_length:
        errors.append(f"{field} exceeds {max_length} characters")


@company_bp.route("/drives", methods=["POST"])
@company_required
def create_drive():
    cp = _get_company_profile()
    if not cp:
        return jsonify({"success": False, "error": "no_company_profile"}), 403

    if cp.approval_status != "Approved":
        return jsonify({"success": False, "error": "company_not_approved"}), 403

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400
    required = ["job_title", "job_description", "eligibility_branches",
                 "eligibility_cgpa", "eligibility_year", "application_deadline"]
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        return jsonify({"success": False, "error": "missing_fields", "fields": missing}), 400

    errors = []
    _check_string(data, "job_title", 120, errors)
    if not isinstance(data.get("job_title"), str) or not data["job_title"].strip():
        errors.append("job_title is required")
    if not isinstance(data.get("job_description"), str) or not data["job_description"].strip():
        errors.append("job_description is required")
    if errors:
        return jsonify({"success": False, "error": "string_too_long", "details": errors}), 400

    if not validate_branches(data["eligibility_branches"]):
        return jsonify({"success": False, "error": "invalid_branches"}), 400

    try:
        deadline = datetime.fromisoformat(data["application_deadline"])
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "invalid_deadline_format"}), 400
    deadline_utc = _as_utc(deadline)
    if deadline_utc <= datetime.now(timezone.utc):
        return jsonify({"success": False, "error": "deadline_must_be_future"}), 400

    eligibility_cgpa = _parse_float(data["eligibility_cgpa"])
    if eligibility_cgpa is None or not 0 <= eligibility_cgpa <= 10:
        return jsonify({"success": False, "error": "invalid_eligibility_cgpa"}), 400

    eligibility_year = _parse_int(data["eligibility_year"])
    if eligibility_year is None or eligibility_year < 1 or eligibility_year > 4:
        return jsonify({"success": False, "error": "invalid_eligibility_year"}), 400

    eligibility_year_mode = data.get("eligibility_year_mode", "exact")
    if eligibility_year_mode not in ("exact", "minimum"):
        return jsonify({"success": False, "error": "invalid_eligibility_year_mode"}), 400

    eligibility_branches_json = json.dumps(data["eligibility_branches"])
    eligibility_branch = data["eligibility_branches"][0]

    drive = PlacementDrive(
        company_profile_id=cp.id,
        job_title=data["job_title"],
        job_description=data["job_description"],
        eligibility_branches=eligibility_branches_json,
        eligibility_branch=eligibility_branch,
        eligibility_cgpa=eligibility_cgpa,
        eligibility_year=eligibility_year,
        eligibility_year_mode=eligibility_year_mode,
        application_deadline=deadline_utc,
        status="Pending",
    )
    db.session.add(drive)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_drive_created(cp.id)

    return jsonify({"success": True, "drive_id": drive.id, "status": drive.status}), 201


@company_bp.route("/drives", methods=["GET"])
@company_required
def list_drives():
    cp = _get_company_profile()
    if not cp:
        return jsonify({"success": False, "error": "no_company_profile"}), 403

    cache_key = f"company:{cp.id}:drives"
    cached = cache.get(cache_key)
    if cached is not None:
        return jsonify(cached)

    drives = (
        PlacementDrive.query
        .filter_by(company_profile_id=cp.id)
        .order_by(PlacementDrive.created_at.desc())
        .all()
    )
    response = {
        "success": True,
        "drives": [
            {
                "drive_id": d.id,
                "job_title": d.job_title,
                "job_description": d.job_description,
                "eligibility_branches": _safe_json_loads(d.eligibility_branches),
                "eligibility_branch": d.eligibility_branch,
                "eligibility_cgpa": d.eligibility_cgpa,
                "eligibility_year": d.eligibility_year,
                "eligibility_year_mode": d.eligibility_year_mode,
                "application_deadline": format_datetime(d.application_deadline),
                "status": d.status,
                "created_at": format_datetime(d.created_at),
            }
            for d in drives
        ],
    }
    cache.set(cache_key, response, timeout=120)
    return jsonify(response)


@company_bp.route("/drives/<int:drive_id>", methods=["GET"])
@company_required
def get_drive(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    cache_key = f"company:{cp.id}:drive:{drive_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return jsonify(cached)

    response = {
        "success": True,
        "drive": {
            "drive_id": drive.id,
            "job_title": drive.job_title,
            "job_description": drive.job_description,
            "eligibility_branches": _safe_json_loads(drive.eligibility_branches),
            "eligibility_branch": drive.eligibility_branch,
            "eligibility_cgpa": drive.eligibility_cgpa,
            "eligibility_year": drive.eligibility_year,
            "eligibility_year_mode": drive.eligibility_year_mode,
            "application_deadline": format_datetime(drive.application_deadline),
            "status": drive.status,
            "created_at": format_datetime(drive.created_at),
        },
    }
    cache.set(cache_key, response, timeout=300)
    return jsonify(response)


@company_bp.route("/drives/<int:drive_id>", methods=["PUT"])
@company_required
def edit_drive(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    if drive.status != "Pending":
        return jsonify({"success": False, "error": "drive_not_editable"}), 409

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400

    errors = []
    _check_string(data, "job_title", 120, errors)
    if "job_title" in data and (not isinstance(data["job_title"], str) or not data["job_title"].strip()):
        errors.append("job_title is required")
    if "job_description" in data and (not isinstance(data["job_description"], str) or not data["job_description"].strip()):
        errors.append("job_description is required")
    if errors:
        return jsonify({"success": False, "error": "string_too_long", "details": errors}), 400

    if "eligibility_branches" in data:
        if not validate_branches(data["eligibility_branches"]):
            return jsonify({"success": False, "error": "invalid_branches"}), 400

    if "job_title" in data:
        drive.job_title = data["job_title"]
    if "job_description" in data:
        drive.job_description = data["job_description"]
    if "eligibility_branches" in data:
        drive.eligibility_branches = json.dumps(data["eligibility_branches"])
        drive.eligibility_branch = data["eligibility_branches"][0]
    if "eligibility_cgpa" in data:
        parsed_cgpa = _parse_float(data["eligibility_cgpa"])
        if parsed_cgpa is None or not 0 <= parsed_cgpa <= 10:
            return jsonify({"success": False, "error": "invalid_eligibility_cgpa"}), 400
        drive.eligibility_cgpa = parsed_cgpa
    if "eligibility_year" in data:
        parsed_year = _parse_int(data["eligibility_year"])
        if parsed_year is None or parsed_year < 1 or parsed_year > 4:
            return jsonify({"success": False, "error": "invalid_eligibility_year"}), 400
        drive.eligibility_year = parsed_year
    if "eligibility_year_mode" in data:
        mode = data["eligibility_year_mode"]
        if mode not in ("exact", "minimum"):
            return jsonify({"success": False, "error": "invalid_eligibility_year_mode"}), 400
        drive.eligibility_year_mode = mode
    if "application_deadline" in data:
        try:
            deadline = datetime.fromisoformat(data["application_deadline"])
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "invalid_deadline_format"}), 400
        deadline_utc = _as_utc(deadline)
        if deadline_utc <= datetime.now(timezone.utc):
            return jsonify({"success": False, "error": "deadline_must_be_future"}), 400
        drive.application_deadline = deadline_utc

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_company_drive(cp.id, drive.id)
    invalidate_admin_drives()

    return jsonify({"success": True, "drive_id": drive.id})


@company_bp.route("/drives/<int:drive_id>", methods=["DELETE"])
@company_required
def delete_drive(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    if drive.status not in ("Pending", "Rejected") or drive.assessment:
        return jsonify({"success": False, "error": "drive_not_deletable"}), 409

    db.session.delete(drive)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_drive_deleted(cp.id, drive.id)

    return jsonify({"success": True})


@company_bp.route("/drives/<int:drive_id>/close", methods=["POST"])
@company_required
def close_drive(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    if drive.status != "Approved":
        return jsonify({"success": False, "error": "drive_not_closable"}), 409

    drive.status = "Closed"
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_drive_status(cp.id, drive.id)

    return jsonify({"success": True, "drive_id": drive.id, "status": drive.status})


@company_bp.route("/drives/<int:drive_id>/applicants", methods=["GET"])
@company_required
def list_applicants(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    # Eligibility changes independently of application status. Read it live.
    expire_due([drive_id])
    exam = drive.assessment
    apps = (
        Application.query
        .options(joinedload(Application.student_profile).joinedload(StudentProfile.user),
                 joinedload(Application.attempt))
        .filter_by(drive_id=drive.id)
        .order_by(Application.application_date.asc())
        .all()
    )
    result = []
    for a in apps:
        sp = a.student_profile
        u = sp.user
        # Take one eligibility snapshot for both buttons at the release boundary.
        shortlist = can_shortlist(a, exam)
        result.append({
            "application_id": a.id,
            "can_shortlist": shortlist,
            "can_reject": shortlist if a.status == "Applied" else can_reject(a, exam),
            "student_profile_id": sp.id,
            "student_name": sp.name,
            "student_email": u.email,
            "branch": sp.branch,
            "cgpa": sp.cgpa,
            "year": sp.year,
            "status": a.status,
            "offer_status": a.offer_status,
            "application_date": format_datetime(a.application_date),
            "resume_path": a.resume_path,
            "interview_datetime": format_datetime(a.interview_datetime),
            "interview_location": a.interview_location,
        })
    response = jsonify({"success": True, "applicants": result})
    response.headers["Cache-Control"] = "private, no-store"
    return response


@company_bp.route("/drives/<int:drive_id>/applicants/count", methods=["GET"])
@company_required
@cache.cached(timeout=60, key_prefix=lambda: _applicant_cache_key("count"))
def applicant_count(drive_id):
    try:
        cp, drive = _get_owned_drive(drive_id)
    except _DriveAccessError as e:
        return jsonify({"success": False, "error": e.error}), e.status_code

    count = Application.query.filter_by(drive_id=drive.id).count()
    return jsonify({"success": True, "drive_id": drive.id, "count": count})


def _lock_owned_application(application_id):
    # Drive management locks the drive exclusively. Take its shared lock first,
    # then serialize against saves and submissions on this application.
    drive = (PlacementDrive.query.join(PlacementDrive.applications)
             .filter(Application.id == application_id)
             .with_for_update(read=True, of=PlacementDrive).first())
    if not drive:
        raise _DriveAccessError("not_found", 404)

    cp = _get_company_profile()
    if not cp or drive.company_profile_id != cp.id:
        raise _DriveAccessError("forbidden", 403)

    app = Application.query.filter_by(id=application_id, drive_id=drive.id).with_for_update().first()
    if not app:
        raise _DriveAccessError("not_found", 404)
    return drive, app


@company_bp.route("/application/<int:application_id>/shortlist", methods=["POST"])
@company_required
def shortlist_application(application_id):
    try:
        drive, app = _lock_owned_application(application_id)
    except _DriveAccessError as exc:
        return jsonify(success=False, error=exc.error), exc.status_code
    if app.status != "Applied":
        return jsonify({"success": False, "error": "already_finalized"}), 409

    if not can_shortlist(app, drive.assessment):
        return jsonify(success=False, error="assessment_incomplete"), 409

    app.status = "Shortlisted"
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_application_status(app.student_profile.user_id, drive.id)
    invalidate_company_applicants(drive.id)

    return jsonify({"success": True, "application_id": app.id, "status": app.status})


@company_bp.route("/application/<int:application_id>/reject", methods=["POST"])
@company_required
def reject_application(application_id):
    try:
        drive, app = _lock_owned_application(application_id)
    except _DriveAccessError as exc:
        return jsonify(success=False, error=exc.error), exc.status_code

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400
    # A decision made on an Applied row must not silently override a
    # concurrent shortlist. Later stages require an explicit fresh decision.
    expected = data.get("expected_status", "Applied")
    if expected not in ("Applied", "Shortlisted", "Interview Scheduled") or app.status != expected:
        return jsonify(success=False, error="already_finalized"), 409
    if not can_reject(app, drive.assessment):
        return jsonify(success=False, error="assessment_incomplete"), 409
    remarks = data.get("remarks")
    if not isinstance(remarks, str) or not remarks.strip() or "\x00" in remarks:
        return jsonify({"success": False, "error": "invalid_remarks"}), 400
    remarks = remarks.strip()
    if len(remarks) > 2000:
        return jsonify({"success": False, "error": "remarks_too_long"}), 400
    app.status = "Rejected"
    app.selection_date = None
    app.remarks = remarks
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_application_status(app.student_profile.user_id, drive.id, include_history=True)
    invalidate_company_applicants(drive.id)

    return jsonify({"success": True, "application_id": app.id, "status": app.status})


@company_bp.route("/application/<int:application_id>/schedule-interview", methods=["POST"])
@company_required
def schedule_interview(application_id):
    app = Application.query.filter_by(id=application_id).with_for_update().first()
    if not app:
        return jsonify({"success": False, "error": "not_found"}), 404

    drive = app.drive
    cp = _get_company_profile()
    if not cp or drive.company_profile_id != cp.id:
        return jsonify({"success": False, "error": "forbidden"}), 403

    if app.status != "Shortlisted":
        return jsonify({"success": False, "error": "already_finalized"}), 409

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400
    required = ["interview_datetime"]
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        return jsonify({"success": False, "error": "missing_fields", "fields": missing}), 400

    interview_location = data.get("interview_location")
    if interview_location is not None and not isinstance(interview_location, str):
        return jsonify({"success": False, "error": "invalid_interview_location"}), 400
    if isinstance(interview_location, str) and len(interview_location) > 255:
        return jsonify({"success": False, "error": "interview_location_too_long"}), 400

    try:
        dt = datetime.fromisoformat(data["interview_datetime"])
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "invalid_datetime_format"}), 400
    dt_utc = _as_utc(dt)
    if dt_utc <= datetime.now(timezone.utc):
        return jsonify({"success": False, "error": "interview_must_be_future"}), 400

    app.interview_datetime = dt_utc
    app.interview_location = interview_location
    app.status = "Interview Scheduled"
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_application_status(app.student_profile.user_id, drive.id)
    invalidate_company_applicants(drive.id)

    return jsonify({"success": True, "application_id": app.id, "status": app.status})


@company_bp.route("/application/<int:application_id>/select", methods=["POST"])
@company_required
def select_application(application_id):
    app = Application.query.filter_by(id=application_id).with_for_update().first()
    if not app:
        return jsonify({"success": False, "error": "not_found"}), 404

    drive = app.drive
    cp = _get_company_profile()
    if not cp or drive.company_profile_id != cp.id:
        return jsonify({"success": False, "error": "forbidden"}), 403

    if app.status != "Interview Scheduled":
        return jsonify({"success": False, "error": "already_finalized"}), 409

    from flask import current_app
    max_offers = current_app.config.get("MAX_ACTIVE_OFFERS", 3)

    pending_offers = Application.query.filter_by(
        student_profile_id=app.student_profile_id,
        status="Selected",
        offer_status="Pending",
    ).count()
    if pending_offers >= max_offers:
        return jsonify({"success": False, "error": "max_offers_reached"}), 400

    data = _json_object()
    if data is None:
        return jsonify({"success": False, "error": "invalid_json_body"}), 400
    remarks = data.get("remarks")
    if remarks is not None and not isinstance(remarks, str):
        return jsonify({"success": False, "error": "invalid_remarks"}), 400
    if isinstance(remarks, str) and len(remarks) > 2000:
        return jsonify({"success": False, "error": "remarks_too_long"}), 400
    app.status = "Selected"
    app.offer_status = "Pending"
    app.selection_date = datetime.now(timezone.utc)
    if remarks:
        app.remarks = remarks
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "error": "commit_failed"}), 500

    invalidate_application_status(app.student_profile.user_id, drive.id, include_history=True)
    invalidate_company_applicants(drive.id)

    return jsonify({"success": True, "application_id": app.id, "status": app.status, "offer_status": app.offer_status})
