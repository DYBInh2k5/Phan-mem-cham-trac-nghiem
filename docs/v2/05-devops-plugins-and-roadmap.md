# 05. Bộ Công cụ (Plugin / Extension / CLI) & Lộ trình Nâng cấp v2.0

## 1. Hệ sinh thái Plugin, Extension & CLI khuyến nghị cho v2.0

### A. Plugin trên Antigravity (trực tiếp tăng tốc phát triển & vận hành)
| Plugin | Vai trò trong hệ thống v2.0 | Trạng thái |
| :--- | :--- | :--- |
| **Supabase** | Cung cấp PostgreSQL + Auth + Object Storage (lưu ảnh phiếu & overlay bền vững) | Đã cài — cần kết nối tài khoản |
| **Sentry** | Theo dõi lỗi runtime của Web Server & OMR Worker trên production | Đã cài — cần kết nối tài khoản |
| **GitHub** | Quản lý PR, CI/CD (`ci.yml`), release version | Đã cài |
| **Better Stack** | Giám sát Uptime (`/health`), thu thập log & cảnh báo sự cố | Đã cài — cần kết nối tài khoản |
| **Stitch / Figma** | Thiết kế giao diện UI/UX v2.0, đồng bộ Design System trước khi code | Đã cài |
| **Playwright (End-to-End UI Testing)** | Tự động kiểm thử giao diện web (upload, review studio, export) | Nên cài thêm CLI `playwright` |

### B. Extension trên VS Code / IDE
- **Python** (`ms-python.python`) + **Pylance** (`ms-python.vscode-pylance`): Gợi ý kiểu dữ liệu & debug breakpoint.
- **Ruff** (`charliermarsh.ruff`): Kiểm tra lỗi & format code Python tự động.
- **Tailwind CSS IntelliSense** (`bradlc.vscode-tailwindcss`): Gợi ý class Tailwind khi thiết kế UI v2.0.
- **Docker** (`ms-azuretools.vscode-docker`): Quản lý container Redis, Postgres, Web, Worker khi chạy local.
- **Thunder Client / REST Client**: Test nhanh các API bất đồng bộ (`POST /grade-omr`, `PATCH /submissions`).

### C. Bộ CLI chuẩn trên máy Dev
- **`uv`**: Quản lý môi trường Python & lock dependencies cực nhanh.
- **`flyctl`** *(đã cài)*: Deploy Web + Worker + Redis lên Fly.io.
- **`gh`** *(đã cài)*: Quản lý repo & release GitHub.
- **`docker` + `docker compose`**: Chạy cụm `Web + OMR Worker + Redis + Postgres` đồng bộ trên local trước khi đẩy lên server.
- **`supabase` CLI** *(tùy chọn)*: Quản lý database migrations & local Postgres/Storage emulator.

---

## 2. Lộ trình nâng cấp v2.0 (4 Sprints)

### Sprint 1: Nền tảng Cloud DB, Auth & Migrations (3–4 ngày)
- Chuyển từ `db.create_all()` sang **Alembic (`Flask-Migrate`)**.
- Bổ sung bảng `organizations`, `users`, `classes`, `students`, `audit_logs`.
- Tích hợp đăng nhập + phân quyền RBAC (`Admin`, `Teacher`, `Proctor`).
- Kết nối **PostgreSQL** & **Object Storage (Supabase/S3)** qua biến môi trường.

### Sprint 2: Giao diện SaaS & Review Studio (4–5 ngày)
- Dựng **App Shell** mới (Sidebar, Topbar, Dark/Light mode, Toast notification).
- Xây dựng **Answer Key Grid** nhập đáp án bằng click/phím tắt.
- Xây dựng **Review Studio** (Split-pane, Zoom/Pan ảnh Overlay, phím tắt `A/B/C/D`, tự nhảy phiếu lỗi tiếp theo).

### Sprint 3: OMR v2.0 & Hàng đợi Bất đồng bộ (3–4 ngày)
- Tích hợp **Redis + RQ** tách **OMR Worker** khỏi Web Server.
- Thêm **SSE Progress Bar** khi upload batch PDF nhiều trang.
- Nâng cấp thuật toán tiền xử lý CLAHE + Row-wise Relative Scoring + đối chiếu SBD với danh sách lớp.

### Sprint 4: Phân tích chuyên sâu, E2E Test & Giám sát (2–3 ngày)
- Bổ sung **Item Analysis** (độ khó, độ phân biệt câu hỏi) & xuất Excel nhiều sheet.
- Tích hợp **Sentry SDK** và **Better Stack** giám sát production.
- Viết bộ test E2E bằng `pytest` + `playwright` và cập nhật pipeline CI/CD.
