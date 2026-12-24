import io

import pandas as pd

from app.models.exam import Exam


def export_exam_results(exam: Exam, fmt: str = "xlsx") -> tuple[bytes, str, str]:
    """Export all submissions for an exam to XLSX or CSV bytes."""
    rows = []
    for idx, sub in enumerate(exam.submissions, start=1):
        row = {
            "STT": idx,
            "SBD": sub.student_code,
            "Họ tên / Nguồn": sub.student_name,
            "Mã đề": sub.paper_code,
            "Số câu đúng": sub.correct_count,
            "Tổng số câu": exam.total_questions,
            "Điểm": sub.score,
            "Trạng thái": sub.status,
            "Cảnh báo": "; ".join(sub.flags_json or []),
        }
        for ans in sub.answers:
            row[f"Q{ans.question_no}"] = ans.selected_option
        rows.append(row)

    df = pd.DataFrame(rows)
    safe_title = "".join(ch if ch.isalnum() else "_" for ch in exam.title).strip("_") or f"exam_{exam.id}"

    if fmt == "csv":
        data = df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        return data, "text/csv; charset=utf-8", f"{safe_title}_ket_qua.csv"

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="KetQua")
    return (
        buf.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        f"{safe_title}_ket_qua.xlsx",
    )
