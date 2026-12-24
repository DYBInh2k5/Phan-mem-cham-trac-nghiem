# 03. Thiết kế Cơ sở dữ liệu & API

## 1. Sơ đồ quan hệ thực thể (ERD)

```mermaid
erDiagram
    EXAMS ||--o{ ANSWER_KEYS : "has"
    EXAMS ||--o{ SUBMISSIONS : "contains"
    SUBMISSIONS ||--o{ SUBMISSION_ANSWERS : "has"

    EXAMS {
        int id PK
        string title "Tên kỳ thi"
        string subject "Môn học"
        string template_code "VD: sheet_50q"
        int total_questions "20, 40, 50, 100"
        float max_score "Thang điểm (mặc định 10.0)"
        datetime created_at
    }

    ANSWER_KEYS {
        int id PK
        int exam_id FK
        string paper_code "Mã đề (VD: 101)"
        json answers_json "VD: {1: 'A', 2: 'C', ...}"
        datetime updated_at
    }

    SUBMISSIONS {
        int id PK
        int exam_id FK
        string source_type "OMR_IMAGE | CSV"
        string student_code "SBD (hoặc tên từ CSV)"
        string student_name "Họ tên (tùy chọn)"
        string paper_code "Mã đề nhận diện được"
        int correct_count
        float score "Điểm quy đổi"
        string status "OK | NEEDS_REVIEW | ERROR"
        string flags_json "Danh sách cảnh báo"
        string original_image_path
        string overlay_image_path
        datetime graded_at
    }

    SUBMISSION_ANSWERS {
        int id PK
        int submission_id FK
        int question_no
        string selected_option "A|B|C|D|BLANK|MULTI"
        string correct_option "A|B|C|D"
        bool is_correct
        string confidence_status "CLEAR | FAINT | MULTI | BLANK"
        float fill_ratio "Độ phủ mực 0.0 - 1.0"
    }
```

---

## 2. Chi tiết các bảng & Ràng buộc

### `exams`
- Lưu thông tin cấu hình kỳ thi.
- `template_code`: Ánh xạ tới file cấu hình trong `app/omr/templates_cfg/<template_code>.json`.
- `max_score`: Mặc định `10.0`. Công thức tính điểm: `score = round((correct_count / total_questions) * max_score, 2)`.

### `answer_keys`
- Lưu đáp án chuẩn theo từng mã đề của kỳ thi.
- Ràng buộc `UNIQUE(exam_id, paper_code)` để tránh trùng mã đề trong cùng 1 kỳ thi.
- Nếu chấm từ CSV không có mã đề, hệ thống dùng mã đề mặc định `"DEFAULT"`.

### `submissions`
- Lưu kết quả chấm của từng bài làm (1 ảnh phiếu hoặc 1 dòng trong CSV).
- `status`:
  - `OK`: Nhận diện rõ ràng, mã đề hợp lệ, không có câu tô đúp/lỗi đọc.
  - `NEEDS_REVIEW`: Có ít nhất 1 câu bị `MULTI` (tô đúp), `FAINT` (tô mờ), `BLANK` (nếu cấu hình cảnh báo), hoặc không khớp `paper_code` / `student_code`.
  - `ERROR`: Không tìm thấy 4 điểm neo trên ảnh, ảnh quá mờ/hỏng không thể warp.

### `submission_answers`
- Lưu chi tiết từng câu hỏi của mỗi bài làm để phục vụ:
  1. Hiển thị chi tiết đúng/sai và cho phép giáo viên sửa tay từng câu.
  2. Thống kê tỉ lệ làm đúng theo từng câu hỏi toàn kỳ thi.

---

## 3. Thiết kế Web Routes & REST API

### A. Web Routes (HTML Pages)
| Method | Path | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/` | Danh sách các kỳ thi & nút tạo kỳ thi mới |
| `GET` | `/exams/<exam_id>` | Chi tiết kỳ thi: quản lý mã đề, upload bài làm, bảng kết quả & thống kê |
| `GET` | `/exams/<exam_id>/template/download` | Tải phiếu trắc nghiệm PDF chuẩn theo `template_code` |
| `GET` | `/submissions/<submission_id>/review` | Giao diện hậu kiểm: xem ảnh Overlay bên trái, bảng đáp án sửa tay bên phải |

### B. REST / JSON API Endpoints
| Method | Endpoint | Request | Response (JSON) |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/exams` | `{title, subject, template_code, total_questions, max_score}` | `201 Created` `{id, ...}` |
| `POST` | `/api/exams/<exam_id>/answer-keys` | `{paper_code, answers}` hoặc multipart CSV | `200 OK` `{paper_code, total_saved}` |
| `POST` | `/api/exams/<exam_id>/grade-omr` | `multipart/form-data` (`files[]`: ảnh/PDF) | `200 OK` `{processed, ok_count, review_count, error_count, submissions[]}` |
| `POST` | `/api/exams/<exam_id>/grade-csv` | `multipart/form-data` (`file`: CSV/XLSX) | `200 OK` `{processed, submissions[]}` |
| `PATCH` | `/api/submissions/<id>` | `{student_code?, paper_code?, answers?: {q_no: option}}` | `200 OK` `{score, correct_count, status}` |
| `GET` | `/api/exams/<exam_id>/analytics` | — | `{avg_score, max, min, histogram[], question_accuracy[]}` |
| `GET` | `/api/exams/<exam_id>/export?format=xlsx` | Query `format=xlsx\|csv` | File download (`Content-Disposition: attachment`) |

---

## 4. Quy tắc chuẩn hóa & xử lý ngoại lệ

1. **Chuẩn hóa dữ liệu CSV**:
   - Trim khoảng trắng ở tên cột và giá trị (`str.strip().upper()`).
   - Giá trị `NaN` hoặc rỗng được quy về `BLANK` (không cộng điểm, không crash).
   - Hỗ trợ cột tên học sinh (`name` hoặc `ho_ten`) và SBD (`student_code` hoặc `sbd`).
2. **Xử lý batch OMR**:
   - Nếu upload 50 ảnh mà ảnh thứ 12 bị mất góc không đọc được điểm neo: ghi nhận `status = ERROR` cho ảnh thứ 12 kèm thông báo lỗi cụ thể, **tiếp tục chấm 49 ảnh còn lại**.
3. **Bảo mật file upload**:
   - Kiểm tra phần mở rộng hợp lệ (`.jpg`, `.jpeg`, `.png`, `.pdf`, `.csv`, `.xlsx`).
   - Giới hạn dung lượng upload (`MAX_CONTENT_LENGTH`, VD: 50MB/batch).
   - Lưu file bằng tên `uuid4()` thay vì tên gốc từ client để tránh Path Traversal.
