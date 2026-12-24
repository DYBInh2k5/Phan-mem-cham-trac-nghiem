import io
from pathlib import Path

from flask import Blueprint, abort, jsonify, render_template, send_file, send_from_directory, current_app

from app.models.exam import Exam
from app.models.submission import Submission
from app.omr import list_available_templates
from app.services import compute_exam_analytics, generate_omr_pdf

main_bp = Blueprint("main", __name__)


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


@main_bp.route("/")
def index():
    exams = Exam.query.order_by(Exam.created_at.desc()).all()
    templates = list_available_templates()
    return render_template("index.html", exams=exams, templates=templates)


@main_bp.route("/exams/<int:exam_id>")
def exam_detail(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    analytics = compute_exam_analytics(exam)
    return render_template("exam_detail.html", exam=exam, analytics=analytics)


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


@main_bp.route("/submissions/<int:submission_id>/review")
def review_submission(submission_id: int):
    submission = Submission.query.get_or_404(submission_id)
    return render_template("review.html", submission=submission, exam=submission.exam)


@main_bp.route("/storage/<path:filename>")
def serve_storage(filename: str):
    storage_dir = Path(current_app.config["STORAGE_DIR"])
    target = (storage_dir / filename).resolve()
    if not str(target).startswith(str(storage_dir.resolve())) or not target.exists():
        abort(404)
    return send_from_directory(storage_dir, filename)
