---
title: OMR Auto-Grader
emoji: 📝
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 5000
pinned: false
---

# Phan-mem-cham-trac-nghiem (OMR Auto-Grader)

Hệ thống chấm bài trắc nghiệm tự động hỗ trợ **nhận diện phiếu tô đen ô (OMR)** từ ảnh/PDF scan và **chấm hàng loạt từ CSV/Excel**.

## Tính năng chính
- Quản lý kỳ thi, nhiều mã đề, quy đổi thang điểm tùy chọn (mặc định thang 10).
- Sinh **phiếu trả lời trắc nghiệm chuẩn A4 (PDF)** kèm 4 điểm neo góc (20 câu, 50 câu).
- Chấm OMR tự động từ ảnh (`.jpg`, `.png`) hoặc file `.pdf` nhiều trang:
  - Tự căn chỉnh phối cảnh khi phiếu bị nghiêng/xoay nhẹ.
  - Nhận diện **Số báo danh (SBD)**, **Mã đề**, và **Đáp án** từng câu.
  - Phát hiện & gắn cờ cảnh báo: tô đúp (`MULTI`), tô mờ (`FAINT`), bỏ trống (`BLANK`).
  - Sinh ảnh **Debug Overlay** (xanh/đỏ/vàng) để giáo viên hậu kiểm và sửa tay trên web.
- Nhập bài làm từ CSV/Excel, thống kê phổ điểm và xuất kết quả ra **Excel (`.xlsx`)** / **CSV**.

## Cài đặt & Chạy local (Windows PowerShell)

```powershell
# Tạo và kích hoạt virtualenv (hoặc dùng uv)
uv venv .venv
.\.venv\Scripts\Activate.ps1

# Cài đặt thư viện
uv pip install -r requirements.txt

# Chạy server
python run.py
```

Mở trình duyệt tại: `http://127.0.0.1:5000`

## Chạy kiểm thử (Tests)

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Triển khai Production (Docker)

```bash
docker compose up -d --build
```

## Tài liệu thiết kế
Xem chi tiết phân tích, kiến trúc, database, API và thuật toán OMR tại [docs/README.md](./docs/README.md).
