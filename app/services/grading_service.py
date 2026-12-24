import uuid
from pathlib import Path

import cv2
import fitz  # PyMuPDF
import numpy as np
import pandas as pd
from flask import current_app

from app.extensions import db
from app.models.audit import AuditLog
from app.models.classroom import Student
from app.models.exam import AnswerKey, Exam
from app.models.submission import Submission, SubmissionAnswer
from app.omr import AnchorNotFoundError, detect_omr_sheet, draw_debug_overlay


def record_audit_log(
    user_email: str, action: str, target_type: str, target_id: str, details: dict = None
) -> None:
    db.session.add(
        AuditLog(
            user_email=user_email or "system",
            action=action,
            target_type=target_type,
            target_id=str(target_id),
            details_json=details or {},
        )
    )


def _match_student_by_code(exam: Exam, student_code: str):
    code = (student_code or "").strip()
    if not code or "?" in code:
        return None
    if exam.class_id:
        stu = Student.query.filter_by(class_id=exam.class_id, student_code=code).first()
        if stu:
            return stu
    return Student.query.filter_by(student_code=code).first()


def _calc_score(correct_count: int, total_questions: int, max_score: float) -> float:
    if total_questions <= 0:
        return 0.0
    return round((correct_count / float(total_questions)) * max_score, 2)


def _normalize_option(val) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "BLANK"
    s = str(val).strip().upper()
    if s in ("", "NAN", "NONE", "NULL"):
        return "BLANK"
    return s


def save_answer_key(exam: Exam, paper_code: str, answers: dict[str, str]) -> AnswerKey:
    paper_code = (paper_code or "DEFAULT").strip().upper() or "DEFAULT"
    clean_answers = {
        str(k).strip(): _normalize_option(v) for k, v in answers.items()
    }

    key = AnswerKey.query.filter_by(exam_id=exam.id, paper_code=paper_code).first()
    if key is None:
        key = AnswerKey(
            exam_id=exam.id, paper_code=paper_code, answers_json=clean_answers
        )
        db.session.add(key)
    else:
        key.answers_json = clean_answers

    db.session.commit()
    return key


def parse_answer_key_dataframe(df: pd.DataFrame) -> dict[str, dict[str, str]]:
    """
    Parse answer key CSV/Excel.
    Supports either:
    - Columns Q1, Q2, ... (optional paper_code column; defaults to 'DEFAULT')
    - Multiple rows if paper_code is provided (one row per paper_code).
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    paper_col = None
    for candidate in ("paper_code", "ma_de", "made"):
        for col in df.columns:
            if col.lower() == candidate:
                paper_col = col
                break
        if paper_col:
            break

    q_cols = [c for c in df.columns if c.upper().startswith("Q") and c[1:].isdigit()]
    if not q_cols:
        raise ValueError("File đáp án phải có các cột dạng Q1, Q2, ...")

    keys_by_paper: dict[str, dict[str, str]] = {}
    for _, row in df.iterrows():
        p_code = (
            str(row[paper_col]).strip().upper()
            if paper_col and pd.notna(row[paper_col])
            else "DEFAULT"
        )
        ans_map = {}
        for qc in q_cols:
            q_no = qc[1:]
            ans_map[q_no] = _normalize_option(row[qc])
        keys_by_paper[p_code] = ans_map

    return keys_by_paper


def _load_images_from_file(file_path: Path) -> list[tuple[str, np.ndarray]]:
    """Load BGR images from a JPG/PNG or multi-page PDF."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        images = []
        doc = fitz.open(str(file_path))
        for page_idx, page in enumerate(doc):
            pix = page.get_pixmap(dpi=200)
            img_arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )
            if pix.n == 4:
                bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGBA2BGR)
            elif pix.n == 3:
                bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)
            else:
                bgr = cv2.cvtColor(img_arr, cv2.COLOR_GRAY2BGR)
            images.append((f"{file_path.name}#page{page_idx + 1}", bgr))
        doc.close()
        return images

    bgr = cv2.imread(str(file_path))
    if bgr is None:
        raise ValueError(f"Không thể đọc file ảnh: {file_path.name}")
    return [(file_path.name, bgr)]


def grade_omr_files(exam: Exam, saved_paths: list[Path]) -> list[Submission]:
    """Process uploaded OMR images/PDFs, grade them against exam answer keys, and persist."""
    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    overlay_root = Path(current_app.config["OVERLAY_FOLDER"])
    overlay_root.mkdir(parents=True, exist_ok=True)

    fill_high = float(current_app.config.get("OMR_FILL_THRESHOLD_HIGH", 0.48))
    fill_low = float(current_app.config.get("OMR_FILL_THRESHOLD_LOW", 0.25))
    code_thresh = float(current_app.config.get("OMR_CODE_THRESHOLD", 0.45))

    answer_keys = {
        ak.paper_code: ak.answers_json
        for ak in AnswerKey.query.filter_by(exam_id=exam.id).all()
    }

    created_submissions: list[Submission] = []

    for path in saved_paths:
        try:
            pages = _load_images_from_file(path)
        except Exception as exc:
            sub = Submission(
                exam_id=exam.id,
                source_type="OMR_IMAGE",
                status="ERROR",
                flags_json=[str(exc)],
                original_image_path=str(path.relative_to(upload_root.parent)),
            )
            db.session.add(sub)
            created_submissions.append(sub)
            continue

        for label, bgr in pages:
            try:
                det = detect_omr_sheet(
                    bgr,
                    exam.template_code,
                    fill_high=fill_high,
                    fill_low=fill_low,
                    code_threshold=code_thresh,
                )
                flags = list(det.flags)

                # Resolve answer key by paper_code, fallback to DEFAULT if single key exists
                key_map = answer_keys.get(det.paper_code)
                if key_map is None:
                    if "DEFAULT" in answer_keys:
                        key_map = answer_keys["DEFAULT"]
                        flags.append(
                            f"Không tìm thấy mã đề '{det.paper_code}', tạm chấm theo đáp án DEFAULT"
                        )
                    elif len(answer_keys) == 1:
                        only_code, key_map = next(iter(answer_keys.items()))
                        flags.append(
                            f"Không khớp mã đề '{det.paper_code}', tạm chấm theo mã đề {only_code}"
                        )
                    else:
                        key_map = {}
                        flags.append(
                            f"Không tìm thấy đáp án cho mã đề '{det.paper_code}'"
                        )

                correct_count = 0
                sub_answers: list[SubmissionAnswer] = []
                for ans in det.answers:
                    corr = str(key_map.get(str(ans.question_no), "")).upper()
                    is_corr = (
                        ans.confidence_status in ("CLEAR", "FAINT")
                        and ans.selected_option == corr
                        and corr != ""
                    )
                    if is_corr:
                        correct_count += 1
                    sub_answers.append(
                        SubmissionAnswer(
                            question_no=ans.question_no,
                            selected_option=ans.selected_option,
                            correct_option=corr,
                            is_correct=is_corr,
                            confidence_status=ans.confidence_status,
                            fill_ratio=ans.fill_ratio,
                        )
                    )

                score = _calc_score(correct_count, exam.total_questions, exam.max_score)
                status = "NEEDS_REVIEW" if flags else "OK"

                overlay_bgr = draw_debug_overlay(
                    det.warped_bgr, det.template_cfg, det.answers, key_map
                )
                overlay_name = f"{uuid.uuid4().hex}.jpg"
                overlay_path = overlay_root / overlay_name
                cv2.imwrite(str(overlay_path), overlay_bgr)

                matched_student = _match_student_by_code(exam, det.student_code)
                if exam.class_id and matched_student is None and "?" not in det.student_code:
                    flags.append(f"SBD '{det.student_code}' chưa có trong danh sách lớp")

                sub = Submission(
                    exam_id=exam.id,
                    student_id=matched_student.id if matched_student else None,
                    source_type="OMR_IMAGE",
                    student_code=det.student_code,
                    student_name=matched_student.full_name if matched_student else label,
                    paper_code=det.paper_code,
                    correct_count=correct_count,
                    score=score,
                    status="NEEDS_REVIEW" if flags else "OK",
                    flags_json=flags,
                    original_image_path=str(path.relative_to(upload_root.parent)),
                    overlay_image_path=f"overlays/{overlay_name}",
                    answers=sub_answers,
                )
                db.session.add(sub)
                created_submissions.append(sub)

            except AnchorNotFoundError as exc:
                sub = Submission(
                    exam_id=exam.id,
                    source_type="OMR_IMAGE",
                    student_name=label,
                    status="ERROR",
                    flags_json=[str(exc)],
                    original_image_path=str(path.relative_to(upload_root.parent)),
                )
                db.session.add(sub)
                created_submissions.append(sub)

    db.session.commit()
    return created_submissions


def grade_csv_dataframe(exam: Exam, df: pd.DataFrame) -> list[Submission]:
    """Grade student answers imported from a CSV or Excel DataFrame."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    name_col = next(
        (c for c in df.columns if c.lower() in ("name", "ho_ten", "student_name")),
        None,
    )
    code_col = next(
        (c for c in df.columns if c.lower() in ("sbd", "student_code", "ma_sv")),
        None,
    )
    paper_col = next(
        (c for c in df.columns if c.lower() in ("paper_code", "ma_de", "made")),
        None,
    )

    answer_keys = {
        ak.paper_code: ak.answers_json
        for ak in AnswerKey.query.filter_by(exam_id=exam.id).all()
    }

    created: list[Submission] = []
    for idx, row in df.iterrows():
        student_name = (
            str(row[name_col]).strip()
            if name_col and pd.notna(row[name_col])
            else f"Học sinh #{idx + 1}"
        )
        student_code = (
            str(row[code_col]).strip()
            if code_col and pd.notna(row[code_col])
            else ""
        )
        paper_code = (
            str(row[paper_col]).strip().upper()
            if paper_col and pd.notna(row[paper_col])
            else "DEFAULT"
        )

        flags = []
        key_map = answer_keys.get(paper_code)
        if key_map is None:
            if "DEFAULT" in answer_keys:
                key_map = answer_keys["DEFAULT"]
            elif len(answer_keys) == 1:
                _, key_map = next(iter(answer_keys.items()))
            else:
                key_map = {}
                flags.append(f"Không tìm thấy đáp án cho mã đề '{paper_code}'")

        correct_count = 0
        sub_answers: list[SubmissionAnswer] = []
        for q_no in range(1, exam.total_questions + 1):
            col_name = next((c for c in df.columns if c.upper() == f"Q{q_no}"), None)
            selected = _normalize_option(row[col_name]) if col_name else "BLANK"
            corr = str(key_map.get(str(q_no), "")).upper()
            is_corr = selected == corr and corr != ""
            if is_corr:
                correct_count += 1
            sub_answers.append(
                SubmissionAnswer(
                    question_no=q_no,
                    selected_option=selected,
                    correct_option=corr,
                    is_correct=is_corr,
                    confidence_status="BLANK" if selected == "BLANK" else "CLEAR",
                    fill_ratio=1.0 if selected != "BLANK" else 0.0,
                )
            )

        score = _calc_score(correct_count, exam.total_questions, exam.max_score)
        sub = Submission(
            exam_id=exam.id,
            source_type="CSV",
            student_code=student_code,
            student_name=student_name,
            paper_code=paper_code,
            correct_count=correct_count,
            score=score,
            status="NEEDS_REVIEW" if flags else "OK",
            flags_json=flags,
            answers=sub_answers,
        )
        db.session.add(sub)
        created.append(sub)

    db.session.commit()
    return created


def update_submission_manual(
    submission: Submission,
    student_code: str = None,
    student_name: str = None,
    paper_code: str = None,
    answers_patch: dict[str, str] = None,
    actor_email: str = "system",
) -> Submission:
    """Apply teacher manual edits and recalculate score."""
    exam = submission.exam
    old_score = submission.score

    if student_code is not None:
        submission.student_code = student_code.strip()
    if student_name is not None:
        submission.student_name = student_name.strip()
    if paper_code is not None:
        submission.paper_code = paper_code.strip().upper() or "DEFAULT"

    key_obj = AnswerKey.query.filter_by(
        exam_id=exam.id, paper_code=submission.paper_code
    ).first()
    if key_obj is None:
        key_obj = AnswerKey.query.filter_by(
            exam_id=exam.id, paper_code="DEFAULT"
        ).first()
    key_map = key_obj.answers_json if key_obj else {}

    patch_map = {str(k): _normalize_option(v) for k, v in (answers_patch or {}).items()}

    correct_count = 0
    for ans in submission.answers:
        q_str = str(ans.question_no)
        if q_str in patch_map:
            ans.selected_option = patch_map[q_str]
            ans.confidence_status = (
                "BLANK" if ans.selected_option == "BLANK" else "CLEAR"
            )
        ans.correct_option = str(key_map.get(q_str, "")).upper()
        ans.is_correct = (
            ans.selected_option == ans.correct_option
            and ans.correct_option != ""
            and ans.confidence_status in ("CLEAR", "FAINT")
        )
        if ans.is_correct:
            correct_count += 1

    submission.correct_count = correct_count
    submission.score = _calc_score(correct_count, exam.total_questions, exam.max_score)
    submission.flags_json = []
    submission.status = "OK"

    record_audit_log(
        actor_email,
        "EDIT_SUBMISSION",
        "submission",
        str(submission.id),
        {
            "old_score": old_score,
            "new_score": submission.score,
            "edited_questions": list(patch_map.keys()),
        },
    )

    db.session.commit()
    return submission


def compute_exam_analytics(exam: Exam) -> dict:
    """Compute score distribution and per-question accuracy for an exam."""
    submissions = [s for s in exam.submissions if s.status != "ERROR"]
    if not submissions:
        return {
            "total_submissions": len(exam.submissions),
            "graded_count": 0,
            "avg_score": 0.0,
            "max_score": 0.0,
            "min_score": 0.0,
            "histogram": [],
            "question_accuracy": [],
        }

    scores = [s.score for s in submissions]
    # 5-bin histogram across [0, max_score]
    step = exam.max_score / 5.0 if exam.max_score > 0 else 2.0
    histogram = []
    for i in range(5):
        low = round(i * step, 2)
        high = round((i + 1) * step, 2)
        if i == 4:
            count = sum(1 for sc in scores if low <= sc <= high)
        else:
            count = sum(1 for sc in scores if low <= sc < high)
        histogram.append({"range": f"{low} - {high}", "count": count})

    q_stats = {q: {"correct": 0, "total": 0} for q in range(1, exam.total_questions + 1)}
    for s in submissions:
        for ans in s.answers:
            if ans.question_no in q_stats:
                q_stats[ans.question_no]["total"] += 1
                if ans.is_correct:
                    q_stats[ans.question_no]["correct"] += 1

    question_accuracy = [
        {
            "question_no": q,
            "accuracy": round((st["correct"] / st["total"]) * 100, 1)
            if st["total"] > 0
            else 0.0,
        }
        for q, st in sorted(q_stats.items())
    ]

    return {
        "total_submissions": len(exam.submissions),
        "graded_count": len(submissions),
        "avg_score": round(sum(scores) / len(scores), 2),
        "max_score": max(scores),
        "min_score": min(scores),
        "histogram": histogram,
        "question_accuracy": question_accuracy,
    }
