# 05. Lộ trình Phát triển & Hướng dẫn Triển khai

## 1. Lộ trình phát triển (4 Phases)

### Phase 1: Chuẩn hóa nền tảng & Nâng cấp luồng CSV (1–2 ngày)
Mục tiêu: Biến prototype hiện tại thành ứng dụng web ổn định, có database, không lỗi khi chạy mới.
- [ ] Khởi tạo cấu trúc thư mục mới (`app/`, `storage/`, `tests/`), thêm `.gitignore` và `requirements.txt`.
- [ ] Cài đặt SQLite + SQLAlchemy (`Exam`, `AnswerKey`, `Submission`, `SubmissionAnswer`).
- [ ] Sửa lỗi `uploads/` (tự tạo thư mục, lưu file theo UUID), thêm validation định dạng file.
- [ ] Xây dựng `GradingService` hỗ trợ: nhiều mã đề, quy đổi thang điểm 10, chuẩn hóa CSV (`strip().upper()`, xử lý `NaN`).
- [ ] Xây dựng giao diện quản lý Kỳ thi, nhập Đáp án và xuất kết quả ra Excel (`.xlsx`) / CSV.

**Tiêu chí nghiệm thu (Acceptance Criteria)**:
- Chạy `python run.py` trên máy mới không lỗi.
- Tạo được kỳ thi, nhập đáp án nhiều mã đề, upload CSV và xuất được file Excel đúng điểm quy đổi.

---

### Phase 2: Sinh mẫu phiếu chuẩn & Lõi OMR Engine (3–4 ngày)
Mục tiêu: Có mẫu phiếu chuẩn và thuật toán đọc chính xác SBD, Mã đề, Đáp án từ ảnh.
- [ ] Xây dựng `TemplateService` (ReportLab) xuất phiếu A4 chuẩn 50 câu (và 20 câu) kèm 4 điểm neo góc và file JSON cấu hình tương ứng (`sheet_50q.json`, `sheet_20q.json`).
- [ ] Xây dựng `omr/preprocessor.py`: tìm 4 điểm neo và `warpPerspective` về kích thước chuẩn `1600x2260`.
- [ ] Xây dựng `omr/detector.py`: đọc SBD, Mã đề, `fill_ratio` từng câu và phân loại `CLEAR` / `FAINT` / `MULTI` / `BLANK`.
- [ ] Xây dựng `omr/visualizer.py`: vẽ ảnh Debug Overlay (xanh/đỏ/vàng).
- [ ] Viết bộ unit test trong `tests/test_omr_detector.py` với ảnh mẫu (ảnh thẳng, ảnh xoay nhẹ, ảnh tô đúp, ảnh bỏ trống).

**Tiêu chí nghiệm thu**:
- Độ chính xác nhận diện đạt >= 98.5% trên tập ảnh test mẫu (scan và chụp điện thoại đủ sáng).
- Thời gian xử lý trung bình <= 1.5 giây/ảnh.

---

### Phase 3: Tích hợp OMR vào Web & Hậu kiểm (2–3 ngày)
Mục tiêu: Giáo viên upload hàng loạt ảnh/PDF, xem cảnh báo và sửa tay phiếu lỗi trên trình duyệt.
- [ ] Tích hợp `pymupdf` (`fitz`) để tự động tách file PDF scan nhiều trang thành từng ảnh trang.
- [ ] Xây dựng endpoint `POST /api/exams/<id>/grade-omr` xử lý batch (lỗi 1 ảnh không làm hỏng cả batch).
- [ ] Xây dựng màn hình `/submissions/<id>/review`: hiển thị ảnh Overlay phóng to/thu nhỏ bên trái, bảng câu hỏi bên phải cho phép click đổi đáp án/SBD/Mã đề và tự động tính lại điểm.

**Tiêu chí nghiệm thu**:
- Upload 1 file PDF gồm 10 phiếu làm bài -> chấm tự động cả 10 phiếu, hiển thị danh sách phiếu `OK` và `NEEDS_REVIEW`.
- Sửa 1 câu trên giao diện review -> điểm cập nhật ngay trong DB và phản ánh khi xuất Excel.

---

### Phase 4: Thống kê, Tối ưu & Đóng gói (1–2 ngày)
Mục tiêu: Hoàn thiện trải nghiệm sử dụng thực tế.
- [ ] Xây dựng tab Thống kê (`/api/exams/<id>/analytics`): biểu đồ phổ điểm (Chart.js) và bảng tỉ lệ trả lời đúng theo từng câu hỏi.
- [ ] Tinh chỉnh ngưỡng OMR (`FILL_THRESHOLD_HIGH`, `FILL_THRESHOLD_LOW`) từ dữ liệu scan/chụp thực tế.
- [ ] Cập nhật `README.md` hướng dẫn cài đặt & sử dụng chi tiết cho người dùng cuối.

---

## 2. Hướng dẫn thiết lập môi trường phát triển

### Yêu cầu hệ thống
- Python 3.10 trở lên
- Git

### Các bước cài đặt (Windows PowerShell)
```powershell
# 1. Di chuyển vào thư mục dự án
cd d:\TT\Phan-mem-cham-trac-nghiem

# 2. Tạo và kích hoạt môi trường ảo
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Cài đặt thư viện (sau khi tạo requirements.txt ở Phase 1)
pip install -r requirements.txt
```

### Danh sách thư viện dự kiến (`requirements.txt`)
```text
Flask>=3.0.0
Flask-SQLAlchemy>=3.1.1
pandas>=2.2.0
openpyxl>=3.1.2
opencv-python-headless>=4.9.0
numpy>=1.26.0
Pillow>=10.2.0
reportlab>=4.1.0
PyMuPDF>=1.24.0
pytest>=8.0.0
```
