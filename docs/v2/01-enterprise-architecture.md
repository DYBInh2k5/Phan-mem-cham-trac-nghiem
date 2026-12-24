# 01. Kiến trúc Hệ thống Enterprise (v2.0)

## 1. Kiến trúc tổng thể (Decoupled Web + Async Worker)

Để tránh nghẽn cổ chai khi nhiều giáo viên upload cùng lúc hàng trăm trang PDF scan, hệ thống v2.0 tách biệt **Web/API Server** khỏi **OMR Processing Worker** thông qua hàng đợi **Redis**:

```mermaid
flowchart TB
    Client["Trình duyệt / Mobile Camera<br/>(SaaS Web UI + HTMX/Alpine.js hoặc React)"]

    subgraph Edge["Bảo mật & Định tuyến"]
        TLS["HTTPS / Fly.io Edge Proxy"]
    end

    subgraph AppTier["Tầng Ứng dụng (Stateless Containers)"]
        Web["Web & REST API Server<br/>(Flask + Gunicorn + SSE)"]
        Worker["OMR Async Worker<br/>(RQ / Celery + OpenCV + PyMuPDF)"]
    end

    subgraph DataTier["Tầng Dữ liệu Bền vững (Cloud)"]
        PG[("PostgreSQL<br/>(Supabase / Managed PG)")]
        Redis[("Redis<br/>(Job Queue + Progress Cache)")]
        S3[("Object Storage<br/>(Supabase Storage / S3)<br/>Ảnh gốc, Overlay, PDF Exports")]
    end

    subgraph Obs["Giám sát & Cảnh báo"]
        Sentry["Sentry (Error & Trace)"]
        Uptime["Better Stack (Uptime & Logs)"]
    end

    Client --> TLS --> Web
    Web --> PG
    Web --> S3
    Web -- "Đẩy Batch Job" --> Redis
    Redis -- "Tiêu thụ Job" --> Worker
    Worker --> S3
    Worker --> PG
    Worker -- "Cập nhật % tiến trình" --> Redis
    Web -. "Stream tiến trình (SSE)" .-> Client
    Web --> Sentry
    Worker --> Sentry
    TLS --> Uptime
```

---

## 2. Lý do tách biệt các thành phần

1. **Stateless Web Server**:
   - Web server không còn lưu ảnh hay SQLite trên ổ đĩa cục bộ của container -> có thể scale ngang lên 2, 4, 10 máy mà không bị mất file hoặc xung đột DB.
2. **Async OMR Worker**:
   - Khi giáo viên upload 1 file PDF 100 trang, API trả về ngay `202 Accepted` kèm `batch_job_id` trong `< 200ms`.
   - Worker đọc từng trang từ Object Storage, chạy OpenCV, sinh ảnh Overlay, upload ngược lại Object Storage và cập nhật tiến độ vào Redis để giao diện hiển thị thanh phần trăm thời gian thực (`34 / 100 phiếu`).
3. **Database Migrations (`Flask-Migrate` / `Alembic`)**:
   - Thay thế `db.create_all()` bằng versioned migrations để nâng cấp schema an toàn trên production mà không mất dữ liệu kỳ thi cũ.
