import io
import uuid
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, jsonify, request, send_file

from app.extensions import db
from app.models.exam import Exam
from app.models.submission import Submission
from app.omr import load_template_config
from app.services import (
    compute_exam_analytics,
    export_exam_results,
    grade_csv_dataframe,
    grade_omr_files,
    parse_answer_key_dataframe,
    save_answer_key,
    update_submission_manual,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/exams", methods=["POST"])
def create_exam():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify({"error": "Tên kỳ thi không được để trống"}), 400

    template_code = str(data.get("template_code", "sheet_50q")).strip()
    try:
        cfg = load_template_config(template_code)
    except FileNotFoundError:
        return jsonify({"error": f"Mẫu phiếu '{template_code}' không tồn tại"}), 400

    total_questions = int(data.get("total_questions") or cfg["questions"]["total"])
    max_score = float(data.get("max_score") or 10.0)

    exam = Exam(
        title=title,
        subject=str(data.get("subject", "")).strip(),
        template_code=template_code,
        total_questions=total_questions,
        max_score=max_score,
    )
    db.session.add(exam)
    db.session.commit()
    return jsonify(exam.to_dict()), 201


@api_bp.route("/exams/<int:exam_id>", methods=["PATCH"])
def update_exam(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    data = request.get_json(silent=True) or {}
    if "title" in data and str(data["title"]).strip():
        exam.title = str(data["title"]).strip()
    if "subject" in data:
        exam.subject = str(data["subject"]).strip()
    if "max_score" in data and data["max_score"] is not None:
        exam.max_score = float(data["max_score"])
    db.session.commit()
    return jsonify(exam.to_dict())


@api_bp.route("/exams/<int:exam_id>", methods=["DELETE"])
def delete_exam(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    db.session.delete(exam)
    db.session.commit()
    return jsonify({"deleted": exam_id})


@api_bp.route("/exams/<int:exam_id>/answer-keys", methods=["POST"])
def upsert_answer_keys(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)

    if "file" in request.files:
        f = request.files["file"]
        ext = Path(f.filename or "").suffix.lower()
        if ext not in current_app.config["ALLOWED_CSV_EXTENSIONS"]:
            return jsonify({"error": "Chỉ hỗ trợ file .csv hoặc .xlsx"}), 400
        try:
            df = pd.read_csv(f) if ext == ".csv" else pd.read_excel(f)
            keys_map = parse_answer_key_dataframe(df)
        except Exception as exc:
            return jsonify({"error": f"Lỗi đọc file đáp án: {exc}"}), 400

        saved = []
        for p_code, ans_map in keys_map.items():
            ak = save_answer_key(exam, p_code, ans_map)
            saved.append(ak.paper_code)
        return jsonify({"saved_paper_codes": saved})

    data = request.get_json(silent=True) or {}
    paper_code = str(data.get("paper_code", "DEFAULT")).strip()
    answers = data.get("answers") or {}
    if not isinstance(answers, dict) or not answers:
        return jsonify({"error": "Danh sách đáp án không hợp lệ"}), 400

    ak = save_answer_key(exam, paper_code, answers)
    return jsonify(ak.to_dict())


@api_bp.route("/exams/<int:exam_id>/grade-omr", methods=["POST"])
def grade_omr_endpoint(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "Vui lòng chọn ít nhất 1 file ảnh hoặc PDF"}), 400

    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / f"exam_{exam.id}"
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in allowed:
            return jsonify({"error": f"Định dạng không hỗ trợ: {f.filename}"}), 400
        dest = upload_dir / f"{uuid.uuid4().hex}{ext}"
        f.save(dest)
        saved_paths.append(dest)

    submissions = grade_omr_files(exam, saved_paths)
    return jsonify(
        {
            "processed": len(submissions),
            "ok_count": sum(1 for s in submissions if s.status == "OK"),
            "review_count": sum(1 for s in submissions if s.status == "NEEDS_REVIEW"),
            "error_count": sum(1 for s in submissions if s.status == "ERROR"),
            "submissions": [s.to_dict() for s in submissions],
        }
    )


@api_bp.route("/exams/<int:exam_id>/grade-csv", methods=["POST"])
def grade_csv_endpoint(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "Vui lòng chọn file CSV hoặc Excel"}), 400

    ext = Path(f.filename or "").suffix.lower()
    if ext not in current_app.config["ALLOWED_CSV_EXTENSIONS"]:
        return jsonify({"error": "Chỉ hỗ trợ file .csv hoặc .xlsx"}), 400

    try:
        df = pd.read_csv(f) if ext == ".csv" else pd.read_excel(f)
        submissions = grade_csv_dataframe(exam, df)
    except Exception as exc:
        return jsonify({"error": f"Lỗi xử lý file bài làm: {exc}"}), 400

    return jsonify(
        {
            "processed": len(submissions),
            "submissions": [s.to_dict() for s in submissions],
        }
    )


@api_bp.route("/submissions/<int:submission_id>", methods=["PATCH"])
def patch_submission(submission_id: int):
    sub = Submission.query.get_or_404(submission_id)
    data = request.get_json(silent=True) or {}

    updated = update_submission_manual(
        sub,
        student_code=data.get("student_code"),
        student_name=data.get("student_name"),
        paper_code=data.get("paper_code"),
        answers_patch=data.get("answers"),
    )
    return jsonify(updated.to_dict())


@api_bp.route("/submissions/<int:submission_id>", methods=["DELETE"])
def delete_submission(submission_id: int):
    sub = Submission.query.get_or_404(submission_id)
    db.session.delete(sub)
    db.session.commit()
    return jsonify({"deleted": submission_id})


@api_bp.route("/exams/<int:exam_id>/analytics", methods=["GET"])
def exam_analytics(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    return jsonify(compute_exam_analytics(exam))


@api_bp.route("/exams/<int:exam_id>/export", methods=["GET"])
def export_exam(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    fmt = request.args.get("format", "xlsx").lower()
    if fmt not in ("xlsx", "csv"):
        fmt = "xlsx"

    content, mimetype, filename = export_exam_results(exam, fmt=fmt)
    return send_file(
        io.BytesIO(content),
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
    )


@api_bp.route("/exams/<int:exam_id>/sample-csv", methods=["GET"])
def download_sample_csv(exam_id: int):
    exam = Exam.query.get_or_404(exam_id)
    kind = request.args.get("type", "student").lower()
    q_cols = [f"Q{i}" for i in range(1, exam.total_questions + 1)]
    sample_opts = ["A", "B", "C", "D"]

    if kind == "key":
        cols = ["paper_code"] + q_cols
        row = ["101"] + [sample_opts[i % 4] for i in range(exam.total_questions)]
        df = pd.DataFrame([row], columns=cols)
        filename = f"mau_dap_an_{exam.total_questions}cau.csv"
    else:
        cols = ["sbd", "name", "paper_code"] + q_cols
        row = ["000001", "Nguyen Van A", "101"] + [
            sample_opts[i % 4] for i in range(exam.total_questions)
        ]
        df = pd.DataFrame([row], columns=cols)
        filename = f"mau_bai_lam_{exam.total_questions}cau.csv"

    data = df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
    return send_file(
        io.BytesIO(data),
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name=filename,
    )
