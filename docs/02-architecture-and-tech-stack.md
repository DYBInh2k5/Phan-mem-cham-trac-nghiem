# 02. Kiến trúc Hệ thống & Công nghệ

## 1. Kiến trúc tổng thể (Modular Layered Architecture)

Hệ thống được thiết kế theo mô hình **4 tầng tách biệt** chạy trên cùng một ứng dụng web (Monolithic Modular — phù hợp triển khai local hoặc server nội bộ trường học, dễ cài đặt và bảo trì):

```mermaid
flowchart TB
    UI["1. Presentation Layer (Web UI / REST API)<br/>Flask Blueprints + Jinja2 + Bootstrap/Tailwind + JS"]
    Service["2. Application / Service Layer<br/>ExamService | GradingService | ExportService | TemplateService"]
    Engine["3. Core Processing Engines<br/>OMR Engine (OpenCV + NumPy) | CSV/Excel Parser (Pandas)"]
    Data["4. Data & Storage Layer<br/>SQLite (SQLAlchemy) | Local File Storage (uploads, overlays, exports)"]

    UI --> Service
    Service --> Engine
    Service --> Data
    Engine --> Data
```

### Nguyên tắc thiết kế
- **Không đặt logic xử lý ảnh hoặc chấm điểm trong Flask Route**: Route chỉ nhận request, validate input cơ bản, gọi Service và trả response.
- **OMR Engine độc lập**: Có thể chạy test unit độc lập bằng CLI hoặc pytest mà không cần khởi động Flask server.
- **Cấu hình mẫu phiếu tách rời (Template-driven)**: Tọa độ các vùng SBD, Mã đề, Câu hỏi được đọc từ file JSON cấu hình mẫu phiếu.

---

## 2. Tech Stack đề xuất

| Thành phần | Công nghệ đề xuất | Lý do lựa chọn |
| :--- | :--- | :--- |
| **Ngôn ngữ** | Python 3.10+ | Kế thừa nền tảng hiện có, hệ sinh thái xử lý ảnh & dữ liệu mạnh nhất. |
| **Web Framework** | Flask 3.x | Nhẹ, giữ tính liên tục với `app.py` hiện tại, dễ tổ chức theo Blueprints. |
| **Xử lý ảnh (OMR)** | `opencv-python-headless` + `numpy` | Tiêu chuẩn công nghiệp cho xử lý ảnh, contour, perspective transform, nhanh và ổn định. |
| **Đọc PDF đầu vào** | `pymupdf` (`fitz`) | Chuyển file PDF scan nhiều trang thành ảnh PNG/JPG tốc độ cao mà không cần cài Poppler rời trên Windows. |
| **Sinh phiếu mẫu** | `reportlab` + `Pillow` | Tạo phiếu trắc nghiệm PDF chuẩn kích thước A4 (300 DPI) khớp chính xác 100% với cấu hình tọa độ OMR. |
| **Xử lý dữ liệu & Xuất báo cáo** | `pandas` + `openpyxl` | Đọc/chuẩn hóa CSV và xuất file Excel (`.xlsx`) có định dạng bảng đẹp. |
| **Cơ sở dữ liệu** | SQLite + `SQLAlchemy` | Không cần cài đặt DB server rời, phù hợp chạy máy cá nhân hoặc mạng LAN trường học; dễ nâng cấp lên PostgreSQL khi cần. |
| **Giao diện (Frontend)** | Jinja2 + Tailwind CSS (CDN) / Bootstrap 5 + Fetch API | Gọn nhẹ, responsive, hỗ trợ kéo-thả nhiều ảnh và xem modal ảnh overlay. |
| **Kiểm thử** | `pytest` | Viết unit test cho OMR Engine và Grading Service. |

---

## 3. Cấu trúc thư mục dự án đề xuất

```text
Phan-mem-cham-trac-nghiem/
├── docs/                           # Tài liệu phân tích & thiết kế
├── app/
│   ├── __init__.py                 # App factory (create_app), đăng ký Blueprints & DB
│   ├── config.py                   # Cấu hình (UPLOAD_FOLDER, MAX_CONTENT_LENGTH, OMR thresholds)
│   ├── extensions.py               # Khởi tạo SQLAlchemy
│   ├── models/                     # Database models
│   │   ├── exam.py                 # Exam, AnswerKey
│   │   └── submission.py           # Submission, SubmissionAnswer
│   ├── routes/                     # Flask Blueprints
│   │   ├── main_routes.py          # Trang chủ, dashboard kỳ thi
│   │   ├── exam_routes.py          # CRUD kỳ thi, mã đề, tải mẫu phiếu
│   │   ├── grade_routes.py         # Upload ảnh/PDF/CSV, kích hoạt chấm, review phiếu lỗi
│   │   └── api_routes.py           # JSON API cho frontend (polling, sửa đáp án, thống kê)
│   ├── services/                   # Business logic
│   │   ├── grading_service.py      # Đối chiếu đáp án, tính điểm, gắn cờ lỗi
│   │   ├── export_service.py       # Xuất Excel / CSV
│   │   └── template_service.py     # Sinh phiếu PDF mẫu bằng ReportLab
│   ├── omr/                        # Lõi xử lý ảnh OMR
│   │   ├── preprocessor.py         # Cân bằng sáng, tìm 4 điểm neo, warp phối cảnh
│   │   ├── detector.py             # Đọc SBD, Mã đề, ô đáp án theo template JSON
│   │   ├── visualizer.py           # Vẽ ảnh Debug Overlay (xanh/đỏ/vàng)
│   │   └── templates_cfg/          # File JSON mô tả tọa độ phiếu
│   │       ├── sheet_20q.json
│   │       └── sheet_50q.json
│   ├── templates/                  # Giao diện HTML (Jinja2)
│   └── static/                     # CSS, JS, icons
├── storage/                        # Dữ liệu runtime (gitignore)
│   ├── uploads/                    # Ảnh/PDF/CSV gốc theo exam_id
│   ├── overlays/                   # Ảnh kết quả đã vẽ khung kiểm chứng
│   ├── exports/                    # File báo cáo tạm
│   └── app.db                      # File SQLite database
├── tests/                          # Unit & integration tests
│   ├── fixtures/                   # Ảnh phiếu mẫu & CSV test
│   ├── test_omr_detector.py
│   └── test_grading_service.py
├── run.py                          # Entry point khởi chạy server
├── requirements.txt                # Danh sách thư viện Python
└── .gitignore
```

---

## 4. Luồng xử lý dữ liệu (End-to-End Flow)

```mermaid
sequenceDiagram
    actor GV as Giáo viên
    participant Web as Web UI / Flask
    participant OMR as OMR Engine
    participant Grade as Grading Service
    participant DB as SQLite & Storage

    GV->>Web: 1. Tạo kỳ thi + Nhập đáp án theo Mã đề
    Web->>DB: Lưu Exam & AnswerKey
    GV->>Web: 2. Upload ảnh/PDF phiếu làm bài
    Web->>DB: Lưu file gốc (UUID)
    loop Từng trang / từng ảnh phiếu
        Web->>OMR: Gửi đường dẫn ảnh + Template Config
        OMR-->>Web: Trả về {SBD, Mã đề, Danh sách ô tô, Cờ nghi ngờ} + Ảnh Overlay
        Web->>Grade: Gửi kết quả OMR + Exam ID
        Grade->>DB: Lấy AnswerKey theo Mã đề, tính điểm
        Grade->>DB: Lưu Submission & SubmissionAnswers
    end
    Web-->>GV: Hiển thị bảng điểm + Cảnh báo các phiếu cần hậu kiểm
    GV->>Web: 3. Mở ảnh Overlay, sửa các ô tô mờ/lỗi (nếu có)
    Web->>Grade: Tính lại điểm & cập nhật DB
    GV->>Web: 4. Xuất báo cáo Excel/CSV
```
