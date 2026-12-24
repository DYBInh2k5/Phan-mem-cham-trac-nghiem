import io
import uuid
from pathlib import Path

import pandas as pd
from app.extensions import db
from app.models.classroom import Classroom, Student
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
from flask import Blueprint, current_app, g, jsonify, request, send_file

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
    try:
        max_score = float(data.get("max_score") or 10.0)
    except (TypeError, ValueError):
        return jsonify({"error": "Thang điểm không hợp lệ"}), 400
    if max_score <= 0:
        return jsonify({"error": "Thang điểm phải lớn hơn 0"}), 400
    class_id = int(data["class_id"]) if data.get("class_id") else None

    exam = Exam(
        title=title,
        subject=str(data.get("subject", "")).strip(),
        class_id=class_id,
        created_by=g.current_user.id if g.get("current_user") else None,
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
    actor = g.current_user.email if g.get("current_user") else "teacher"

    updated = update_submission_manual(
        sub,
        student_code=data.get("student_code"),
        student_name=data.get("student_name"),
        paper_code=data.get("paper_code"),
        answers_patch=data.get("answers"),
        actor_email=actor,
    )
    return jsonify(updated.to_dict())


@api_bp.route("/submissions/<int:submission_id>", methods=["DELETE"])
def delete_submission(submission_id: int):
    sub = Submission.query.get_or_404(submission_id)
    storage_dir = Path(current_app.config["STORAGE_DIR"])
    for rel in (sub.original_image_path, sub.overlay_image_path):
        if rel:
            p = storage_dir / rel
            if p.exists():
                p.unlink(missing_ok=True)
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


@api_bp.route("/classes", methods=["POST"])
def create_classroom():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify({"error": "Tên lớp không được để trống"}), 400
    cls = Classroom(
        name=name,
        academic_year=str(data.get("academic_year", "2026-2027")).strip() or "2026-2027",
    )
    db.session.add(cls)
    db.session.commit()
    return jsonify(cls.to_dict()), 201


@api_bp.route("/classes/<int:class_id>", methods=["DELETE"])
def delete_classroom(class_id: int):
    cls = Classroom.query.get_or_404(class_id)
    db.session.delete(cls)
    db.session.commit()
    return jsonify({"deleted": class_id})


@api_bp.route("/classes/<int:class_id>/students", methods=["POST"])
def add_student(class_id: int):
    cls = Classroom.query.get_or_404(class_id)
    if "file" in request.files:
        f = request.files["file"]
        ext = Path(f.filename or "").suffix.lower()
        if ext not in current_app.config["ALLOWED_CSV_EXTENSIONS"]:
            return jsonify({"error": "Chỉ hỗ trợ file .csv hoặc .xlsx"}), 400
        df = pd.read_csv(f) if ext == ".csv" else pd.read_excel(f)
        df.columns = [str(c).strip().lower() for c in df.columns]
        code_col = next((c for c in df.columns if c in ("sbd", "student_code", "ma_sv")), None)
        name_col = next((c for c in df.columns if c in ("full_name", "name", "ho_ten")), None)
        if not code_col or not name_col:
            return jsonify({"error": "File cần có cột sbd/student_code và ho_ten/name"}), 400
        added = 0
        for _, row in df.iterrows():
            code = str(row[code_col]).strip()
            name = str(row[name_col]).strip()
            if not code or not name or code.lower() == "nan":
                continue
            existing = Student.query.filter_by(class_id=cls.id, student_code=code).first()
            if existing:
                existing.full_name = name
            else:
                db.session.add(Student(class_id=cls.id, student_code=code, full_name=name))
                added += 1
        db.session.commit()
        return jsonify({"added": added, "total": len(cls.students)})

    data = request.get_json(silent=True) or {}
    code = str(data.get("student_code", "")).strip()
    name = str(data.get("full_name", "")).strip()
    if not code or not name:
        return jsonify({"error": "SBD và Họ tên không được để trống"}), 400
    existing = Student.query.filter_by(class_id=cls.id, student_code=code).first()
    if existing:
        return jsonify({"error": f"SBD '{code}' đã tồn tại trong lớp {cls.name}"}), 409
    stu = Student(class_id=cls.id, student_code=code, full_name=name, email=str(data.get("email", "")).strip())
    db.session.add(stu)
    db.session.commit()
    return jsonify(stu.to_dict()), 201
