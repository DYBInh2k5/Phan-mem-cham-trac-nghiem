import io
from pathlib import Path

from app.models.audit import AuditLog
from app.models.classroom import Classroom
from app.models.exam import Exam
from app.models.submission import Submission
from app.omr import list_available_templates
from app.services import compute_exam_analytics, generate_omr_pdf
from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    render_template,
    send_file,
    send_from_directory,
)

main_bp = Blueprint("main", __name__)


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


@main_bp.route("/")
@main_bp.route("/dashboard")
def dashboard():
    exams = Exam.query.order_by(Exam.created_at.desc()).all()
    classes = Classroom.query.order_by(Classroom.name.asc()).all()
    templates = list_available_templates()

    total_submissions = Submission.query.count()
    needs_review_list = (
        Submission.query.filter_by(status="NEEDS_REVIEW")
        .order_by(Submission.graded_at.desc())
        .limit(8)
        .all()
    )
    ok_count = Submission.query.filter_by(status="OK").count()
    clean_rate = round((ok_count / total_submissions) * 100, 1) if total_submissions else 100.0
    recent_audits = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(6).all()

    return render_template(
        "dashboard.html",
        exams=exams,
        classes=classes,
        templates=templates,
        stats={
            "exam_count": len(exams),
            "class_count": len(classes),
            "total_submissions": total_submissions,
            "needs_review_count": Submission.query.filter_by(status="NEEDS_REVIEW").count(),
            "clean_rate": clean_rate,
        },
        needs_review_list=needs_review_list,
        recent_audits=recent_audits,
    )


@main_bp.route("/classes")
def classes_page():
    classes = Classroom.query.order_by(Classroom.created_at.desc()).all()
    return render_template("classes.html", classes=classes)


@main_bp.route("/exams/<int:exam_id>")
def exam_detail(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    analytics = compute_exam_analytics(exam)
    audits = (
        AuditLog.query.filter_by(target_type="submission")
        .order_by(AuditLog.created_at.desc())
        .limit(15)
        .all()
    )
    return render_template("exam_detail.html", exam=exam, analytics=analytics, audits=audits)


@main_bp.route("/exams/<int:exam_id>/template/download")
def download_template(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    pdf_bytes = generate_omr_pdf(exam.template_code, exam_title=exam.title)
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"phieu_trac_nghiem_{exam.template_code}.pdf",
    )


@main_bp.route("/templates/preview/<template_code>")
def download_blank_template(template_code: str):
    pdf_bytes = generate_omr_pdf(template_code)
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"phieu_trac_nghiem_{template_code}.pdf",
    )


@main_bp.route("/submissions/<int:submission_id>/review")
def review_submission(submission_id: int):
    submission = Submission.query.get_or_404(submission_id)
    sibling_ids = [
        s.id
        for s in Submission.query.filter_by(exam_id=submission.exam_id)
        .order_by(Submission.id.asc())
        .all()
    ]
    idx = sibling_ids.index(submission.id) if submission.id in sibling_ids else -1
    prev_id = sibling_ids[idx - 1] if idx > 0 else None
    next_id = sibling_ids[idx + 1] if 0 <= idx < len(sibling_ids) - 1 else None

    return render_template(
        "review.html",
        submission=submission,
        exam=submission.exam,
        prev_id=prev_id,
        next_id=next_id,
    )


@main_bp.route("/storage/<path:filename>")
def serve_storage(filename: str):
    storage_dir = Path(current_app.config["STORAGE_DIR"])
    target = (storage_dir / filename).resolve()
    if not str(target).startswith(str(storage_dir.resolve())) or not target.exists():
        abort(404)
    return send_from_directory(storage_dir, filename)
