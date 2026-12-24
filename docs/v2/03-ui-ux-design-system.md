# 03. Hệ thống Thiết kế Giao diện (UI/UX Design System v2.0)

## 1. Triết lý thiết kế (Design Language)

Chuyển đổi từ giao diện form đơn giản sang **Modern EdTech SaaS Workspace** (phong cách tương tự Linear / Vercel / Notion):
- **Tối ưu tốc độ thao tác cho giáo viên**: Giảm số lần tải lại trang, dùng **phím tắt**, **kéo-thả (Drag & Drop)** và **xem song song (Split-Pane)** khi hậu kiểm.
- **Rõ ràng trạng thái bằng màu sắc ngữ nghĩa**:
  - Primary Brand: **Indigo `#4F46E5`**
  - Success / Đúng: **Emerald `#10B981`**
  - Warning / Tô mờ & Cần kiểm tra: **Amber `#F59E0B`**
  - Danger / Sai & Lỗi đọc: **Rose `#F43F5E`**
  - Surface: Light mode (`#F8FAFC` / `#FFFFFF`) & Dark mode (`#0F172A` / `#1E293B`).
- **Typography**: `Inter` cho văn bản UI và `JetBrains Mono` cho SBD, Mã đề, Điểm số, Tọa độ câu hỏi.

---

## 2. Kiến trúc Layout (App Shell)

```text
+-----------------------------------------------------------------------+
| [Logo] OMR Studio Pro     [🔍 Tìm kỳ thi / SBD...]     [🔔] [Avatar]  |
+----------------+------------------------------------------------------+
|                |  Breadcrumb: Kỳ thi > Kiểm tra Giữa kỳ 1 - Toán 12   |
|  📊 Tổng quan  |  +------------------------------------------------+  |
|  📝 Kỳ thi     |  |  KPI Cards (Tổng bài | TB | Đạt >=5 | Cần sửa)  |  |
|  🏫 Lớp & HS   |  +------------------------------------------------+  |
|  📄 Mẫu phiếu  |  |  Tabs: [Bảng điểm] [Upload OMR] [Đáp án] [PT]  |  |
|  ⚙ Cài đặt     |  |                                                |  |
|                |  |  Nội dung chính tương tác trực tiếp (SPA-like) |  |
+----------------+--+------------------------------------------------+--+
```

---

## 3. Đặc tả 6 màn hình cốt lõi

### Màn hình 1: Dashboard Tổng quan (`/dashboard`)
- 4 thẻ KPI tổng hợp: Tổng số bài đã chấm trong tháng, Tỉ lệ nhận diện tự động sạch (`OK %`), Số phiếu đang chờ hậu kiểm, Điểm trung bình toàn hệ thống.
- Danh sách **Các phiếu cần hậu kiểm gấp** để giáo viên bấm vào xử lý ngay.
- Lịch sử các Batch Job gần đây.

### Màn hình 2: Quản lý Lớp học & Danh bạ Học sinh (`/classes`)
- Import danh sách lớp từ Excel (`SBD`, `Họ tên`, `Email`).
- Khi chấm OMR, hệ thống tự khớp `SBD` trên phiếu với `Họ tên` thật; nếu SBD không có trong danh sách lớp -> gắn cảnh báo `SBD lạ`.

### Màn hình 3: Trình tạo Kỳ thi & Ma trận Đáp án (`/exams/<id>/keys`)
- **Answer Key Grid trực quan**: Thay vì gõ chuỗi text dài, hiển thị bảng câu 1–50/100 với 4 nút bấm tròn `A B C D` (hỗ trợ gõ phím nhanh `A/B/C/D` tự nhảy sang câu tiếp theo).
- Hỗ trợ nhân bản đáp án giữa các mã đề hoặc import từ file Excel.

### Màn hình 4: Trung tâm Upload & Hàng đợi Chấm (`/exams/<id>/upload`)
- Vùng **Drag & Drop** hỗ trợ kéo thả cả thư mục ảnh hoặc file PDF lớn.
- Hiển thị **Progress Bar Real-time** (SSE): `Đang xử lý 42/100 phiếu... (1.1s/phiếu)` và cập nhật danh sách kết quả ngay khi từng phiếu hoàn thành.

### Màn hình 5: Review Studio — Hậu kiểm Tương tác (`/submissions/<id>/review`)
Thiết kế **Split-Pane chuyên nghiệp**:
- **Bên trái (60% màn hình)**: Trình xem ảnh Overlay hỗ trợ **Zoom (cuộn chuột)**, **Pan (kéo ảnh)**, nút **Xoay 90°**, và bật/tắt lớp phủ màu (Toggle Overlay).
- **Bên phải (40% màn hình)**:
  - Bộ lọc nhanh **"Chỉ hiện câu có vấn đề"** (`MULTI`, `FAINT`, `BLANK`).
  - Click vào bất kỳ câu nào bên phải -> ảnh bên trái **tự động cuộn & phóng to đúng vị trí câu đó**.
  - Hỗ trợ **Phím tắt**: `1/2/3/4` hoặc `A/B/C/D` để sửa đáp án, `N` / `P` để chuyển sang phiếu lỗi tiếp theo mà không cần quay lại bảng điểm.

### Màn hình 6: Phân tích Chuyên sâu (Item Analysis) (`/exams/<id>/analytics`)
- **Phổ điểm** (Histogram chi tiết từng mức 0.5 điểm).
- **Độ khó câu hỏi (Item Difficulty)** & **Độ phân biệt (Discrimination Index)**: Chỉ ra câu nào >80% học sinh làm sai (nghi ngờ sai đề/sai đáp án) hoặc câu nào học sinh điểm cao lại làm sai nhiều.
- **Xuất báo cáo**: Xuất bảng điểm Excel nhiều sheet (Sheet 1: Bảng điểm tổng hợp; Sheet 2: Chi tiết bài làm từng câu; Sheet 3: Thống kê câu hỏi).
