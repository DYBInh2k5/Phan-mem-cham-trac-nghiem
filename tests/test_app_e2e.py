import io

import cv2
import pytest
from app import create_app
from app.config import Config
from app.extensions import db
from tests.test_omr_detector import _render_filled_sheet


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture()
def client(tmp_path):
    TestConfig.STORAGE_DIR = tmp_path
    TestConfig.UPLOAD_FOLDER = tmp_path / "uploads"
    TestConfig.OVERLAY_FOLDER = tmp_path / "overlays"
    TestConfig.EXPORT_FOLDER = tmp_path / "exports"

    app = create_app(TestConfig)
    with app.app_context():
        yield app.test_client()
        db.session.remove()


def test_full_exam_csv_omr_review_and_export(client):
    # 0. Healthcheck
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.get_json()["status"] == "ok"

    # 1. Create exam (20 questions)
    res = client.post(
        "/api/exams",
        json={
            "title": "Kiểm tra Toán 20 câu",
            "subject": "Toán",
            "template_code": "sheet_20q",
            "max_score": 10.0,
        },
    )
    assert res.status_code == 201
    exam_id = res.get_json()["id"]

    # 2. Save answer key for paper_code 101
    key_answers = {str(q): ["A", "B", "C", "D"][(q - 1) % 4] for q in range(1, 21)}
    res = client.post(
        f"/api/exams/{exam_id}/answer-keys",
        json={"paper_code": "101", "answers": key_answers},
    )
    assert res.status_code == 200

    # 3. Grade CSV
    csv_content = "name,paper_code," + ",".join(f"Q{i}" for i in range(1, 21)) + "\n"
    csv_content += "Nguyen Van A,101," + ",".join(key_answers[str(i)] for i in range(1, 21)) + "\n"
    res = client.post(
        f"/api/exams/{exam_id}/grade-csv",
        data={"file": (io.BytesIO(csv_content.encode("utf-8")), "students.csv")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    csv_data = res.get_json()
    assert csv_data["processed"] == 1
    assert csv_data["submissions"][0]["score"] == 10.0

    # 4. Grade synthetic OMR image (with 1 wrong answer on Q1 -> 19/20 = 9.5)
    omr_answers = {q: key_answers[str(q)] for q in range(1, 21)}
    omr_answers[1] = "D"  # wrong (key is A)
    img = _render_filled_sheet("sheet_20q", sbd="001234", paper_code="101", answers=omr_answers)
    _, img_encoded = cv2.imencode(".png", img)

    res = client.post(
        f"/api/exams/{exam_id}/grade-omr",
        data={"files": (io.BytesIO(img_encoded.tobytes()), "sheet1.png")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    omr_data = res.get_json()
    assert omr_data["processed"] == 1
    sub = omr_data["submissions"][0]
    assert sub["student_code"] == "001234"
    assert sub["paper_code"] == "101"
    assert sub["correct_count"] == 19
    assert sub["score"] == 9.5

    # 5. Manual review patch Q1 -> A => score becomes 10.0
    res = client.patch(
        f"/api/submissions/{sub['id']}",
        json={"answers": {"1": "A"}},
    )
    assert res.status_code == 200
    assert res.get_json()["score"] == 10.0

    # 6. Export Excel & CSV
    res_xlsx = client.get(f"/api/exams/{exam_id}/export?format=xlsx")
    assert res_xlsx.status_code == 200
    assert len(res_xlsx.data) > 100

    res_csv = client.get(f"/api/exams/{exam_id}/export?format=csv")
    assert res_csv.status_code == 200
    assert b"001234" in res_csv.data

    # 7. Sample CSV templates
    res_sample_key = client.get(f"/api/exams/{exam_id}/sample-csv?type=key")
    assert res_sample_key.status_code == 200
    assert b"paper_code" in res_sample_key.data

    res_sample_stu = client.get(f"/api/exams/{exam_id}/sample-csv?type=student")
    assert res_sample_stu.status_code == 200
    assert b"Nguyen Van A" in res_sample_stu.data

    # 8. Update exam metadata
    res_patch_exam = client.patch(
        f"/api/exams/{exam_id}",
        json={"title": "Kiểm tra Toán 20 câu (Đã cập nhật)", "subject": "Toán 12"},
    )
    assert res_patch_exam.status_code == 200
    assert res_patch_exam.get_json()["subject"] == "Toán 12"


def test_classroom_auto_match_and_auth(client):
    # 1. Create classroom and student with SBD 001234
    res_cls = client.post("/api/classes", json={"name": "12A1", "academic_year": "2026-2027"})
    assert res_cls.status_code == 201
    class_id = res_cls.get_json()["id"]

    res_stu = client.post(
        f"/api/classes/{class_id}/students",
        json={"student_code": "001234", "full_name": "Tran Thi Binh"},
    )
    assert res_stu.status_code == 201

    # 2. Create exam linked to classroom
    res_exam = client.post(
        "/api/exams",
        json={"title": "Thi thử Lý", "template_code": "sheet_20q", "class_id": class_id},
    )
    assert res_exam.status_code == 201
    exam_id = res_exam.get_json()["id"]

    # 3. Grade OMR sheet -> SBD 001234 auto-matches to "Tran Thi Binh"
    key_answers = {str(q): "A" for q in range(1, 21)}
    client.post(f"/api/exams/{exam_id}/answer-keys", json={"paper_code": "101", "answers": key_answers})

    img = _render_filled_sheet("sheet_20q", sbd="001234", paper_code="101", answers={q: "A" for q in range(1, 21)})
    _, img_encoded = cv2.imencode(".png", img)
    res_omr = client.post(
        f"/api/exams/{exam_id}/grade-omr",
        data={"files": (io.BytesIO(img_encoded.tobytes()), "binh.png")},
        content_type="multipart/form-data",
    )
    assert res_omr.status_code == 200
    sub = res_omr.get_json()["submissions"][0]
    assert sub["student_name"] == "Tran Thi Binh"
    assert sub["score"] == 10.0

    # 4. Demo login & dashboard access
    res_login = client.post("/demo-login", follow_redirects=True)
    assert res_login.status_code == 200
    assert b"OMR Studio Pro" in res_login.data
