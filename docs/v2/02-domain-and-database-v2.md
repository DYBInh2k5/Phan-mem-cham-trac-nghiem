# 02. Mô hình Dữ liệu & Bảo mật (Database v2.0)

## 1. Sơ đồ quan hệ thực thể (ERD v2.0)

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : "has"
    ORGANIZATIONS ||--o{ CLASSES : "owns"
    ORGANIZATIONS ||--o{ EXAMS : "owns"
    CLASSES ||--o{ STUDENTS : "enrolls"
    USERS ||--o{ EXAMS : "creates"
    EXAMS ||--o{ ANSWER_KEYS : "has"
    EXAMS ||--o{ BATCH_JOBS : "runs"
    EXAMS ||--o{ SUBMISSIONS : "contains"
    BATCH_JOBS ||--o{ SUBMISSIONS : "produces"
    STUDENTS ||--o{ SUBMISSIONS : "matched_to"
    SUBMISSIONS ||--o{ SUBMISSION_ANSWERS : "has"
    USERS ||--o{ AUDIT_LOGS : "performs"

    ORGANIZATIONS {
        uuid id PK
        string name "Tên trường / Trung tâm"
        string plan "FREE | PRO | SCHOOL"
        datetime created_at
    }

    USERS {
        uuid id PK
        uuid org_id FK
        string email UK
        string full_name
        string role "ADMIN | TEACHER | PROCTOR"
        string password_hash
        bool is_active
        datetime last_login_at
    }

    CLASSES {
        uuid id PK
        uuid org_id FK
        string name "VD: 12A1"
        string academic_year "2026-2027"
    }

    STUDENTS {
        uuid id PK
        uuid class_id FK
        string student_code "SBD chuẩn (6 số)"
        string full_name
        string email
    }

    EXAMS {
        uuid id PK
        uuid org_id FK
        uuid created_by FK
        uuid class_id FK "Optional"
        string title
        string subject
        string template_code
        int total_questions
        float max_score
        float penalty_wrong "Điểm trừ câu sai (mặc định 0)"
        string status "DRAFT | ACTIVE | ARCHIVED"
        datetime created_at
    }

    ANSWER_KEYS {
        uuid id PK
        uuid exam_id FK
        string paper_code
        jsonb answers_json
        jsonb weights_json "Trọng số từng câu (nếu có)"
    }

    BATCH_JOBS {
        uuid id PK
        uuid exam_id FK
        uuid uploaded_by FK
        string status "QUEUED | PROCESSING | COMPLETED | FAILED"
        int total_pages
        int processed_pages
        int error_pages
        datetime created_at
        datetime finished_at
    }

    SUBMISSIONS {
        uuid id PK
        uuid exam_id FK
        uuid batch_job_id FK
        uuid student_id FK "Nullable nếu SBD lạ"
        string source_type "OMR_IMAGE | CSV"
        string student_code
        string student_name
        string paper_code
        int correct_count
        float score
        string status "OK | NEEDS_REVIEW | ERROR"
        jsonb flags_json
        string original_storage_key
        string overlay_storage_key
        datetime graded_at
    }

    SUBMISSION_ANSWERS {
        bigint id PK
        uuid submission_id FK
        int question_no
        string selected_option
        string correct_option
        bool is_correct
        string confidence_status
        float fill_ratio
    }

    AUDIT_LOGS {
        bigint id PK
        uuid user_id FK
        string action "EDIT_SUBMISSION | DELETE_EXAM | EXPORT"
        string target_type
        string target_id
        jsonb diff_json "Giá trị trước & sau khi sửa"
        datetime created_at
    }
```

---

## 2. Phân quyền (RBAC) & Bảo mật

| Vai trò | Quyền hạn chính |
| :--- | :--- |
| **ADMIN (Ban giám hiệu / IT)** | Quản lý tổ chức, tạo/khóa tài khoản giáo viên, xem toàn bộ kỳ thi và Audit Log. |
| **TEACHER (Giáo viên)** | Tạo kỳ thi, quản lý lớp & học sinh mình phụ trách, upload/chấm bài, hậu kiểm, xuất báo cáo. |
| **PROCTOR (Giám thị / Trợ giảng)** | Chỉ được upload ảnh phiếu vào kỳ thi được phân công, không được sửa đáp án gốc. |

### Tiêu chuẩn bảo mật bắt buộc
- **Xác thực**: Session cookie `HttpOnly + Secure + SameSite=Lax` (hoặc JWT qua Supabase Auth) + bảo vệ CSRF cho toàn bộ form.
- **Lưu trữ file**: Bucket Object Storage đặt ở chế độ **Private**; giao diện chỉ truy cập ảnh qua **Signed URL** có thời hạn 15 phút.
- **Audit Trail**: Mọi thao tác giáo viên sửa tay đáp án hoặc điểm của học sinh đều ghi vào `audit_logs` (`old_value -> new_value`, ai sửa, lúc nào) để đảm bảo minh bạch thi cử.
