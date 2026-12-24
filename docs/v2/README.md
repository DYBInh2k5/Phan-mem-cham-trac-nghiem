# Tài liệu Phân tích & Thiết kế Hệ thống OMR Auto-Grader v2.0 (Enterprise EdTech Edition)

Tài liệu này tái thiết kế toàn bộ hệ thống từ phiên bản **v1.0 MVP** hiện tại lên **v2.0 Chuyên nghiệp (Production SaaS)** — sẵn sàng phục vụ hàng trăm giáo viên, nhà trường và hàng chục nghìn bài thi đồng thời.

## So sánh nâng cấp v1.0 → v2.0

| Khía cạnh | Phiên bản v1.0 (Hiện tại) | Phiên bản v2.0 (Mục tiêu thiết kế mới) |
| :--- | :--- | :--- |
| **Người dùng & Bảo mật** | Không có đăng nhập, ai vào URL cũng sửa/xóa được | Đăng nhập (Email/Google OAuth), phân quyền **RBAC** (Admin / Giáo viên / Giám thị), cô lập dữ liệu theo Trường/Tổ bộ môn |
| **Quản lý Lớp & Học sinh** | Nhập tự do hoặc đọc SBD thô | Danh bạ **Lớp học & Học sinh** chuẩn hóa; tự động đối chiếu SBD nhận diện được với tên học sinh thật |
| **Lưu trữ dữ liệu & Ảnh** | SQLite local + thư mục `storage/` (mất khi restart container) | **PostgreSQL (Supabase)** + **Object Storage (S3/Supabase Storage)** + CDN/Signed URLs |
| **Xử lý OMR hàng loạt** | Xử lý đồng bộ trong HTTP request (dễ timeout nếu >30 trang) | **Async Job Queue (Redis + RQ/Celery Worker)** xử lý nền + thanh tiến trình **Real-time (SSE/WebSocket)** |
| **Giao diện (UI/UX)** | 3 trang Jinja2 cơ bản, ít tương tác | **SaaS Dashboard chuyên nghiệp**: Sidebar điều hướng, Dark/Light mode, Drag-drop Batch Upload, **Review Studio** (phóng to/thu nhỏ ảnh, phím tắt 1-2-3-4), biểu đồ phân tích sâu |
| **Giám sát & Vận hành** | Chỉ xem log console | **Sentry** (bắt lỗi tự động), **Better Stack** (uptime & log), **GitHub Actions CI/CD** + Migration (`Alembic`) |

## Danh sách tài liệu v2.0

1. **[01. Kiến trúc Hệ thống Enterprise](./01-enterprise-architecture.md)** — Mô hình Web + Worker + Queue + Cloud DB/Storage.
2. **[02. Mô hình Dữ liệu & Bảo mật (Database v2.0)](./02-domain-and-database-v2.md)** — ERD đầy đủ 10 bảng, RBAC, Audit Log và Alembic migrations.
3. **[03. Hệ thống Thiết kế Giao diện (UI/UX Design System)](./03-ui-ux-design-system.md)** — Design tokens, Layout SaaS, luồng 6 màn hình chính & Review Studio.
4. **[04. Lõi OMR v2.0 & Pipeline Bất đồng bộ](./04-omr-v2-and-async-pipeline.md)** — Cải tiến nhận diện ánh sáng yếu/nghiêng, đối chiếu danh sách lớp, Job Queue.
5. **[05. Bộ Công cụ (Plugin/CLI/Extension) & Lộ trình Nâng cấp](./05-devops-plugins-and-roadmap.md)** — Hệ sinh thái công cụ chuẩn và kế hoạch triển khai theo từng sprint.
