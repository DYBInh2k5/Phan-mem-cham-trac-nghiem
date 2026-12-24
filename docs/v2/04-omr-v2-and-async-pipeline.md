# 04. Lõi OMR v2.0 & Pipeline Bất đồng bộ

## 1. Cải tiến độ chính xác nhận diện (OMR Engine v2.0)

Phiên bản v1.0 dùng `Otsu global threshold` trên toàn ảnh đã warp, dễ bị ảnh hưởng nếu ảnh chụp điện thoại có **bóng tay hoặc ánh sáng lệch một góc**. Ở v2.0, nâng cấp 4 kỹ thuật:

1. **Chuẩn hóa ánh sáng (Illumination Normalization)**:
   - Áp dụng **CLAHE** (*Contrast Limited Adaptive Histogram Equalization*) kết hợp loại bỏ nền bằng phép chia ảnh làm mờ (`cv2.divide(gray, bg_blur, scale=255)`) trước khi nhị phân hóa -> triệt tiêu bóng đổ từ đèn hoặc điện thoại.
2. **Định vị vùng cục bộ (Local Anchor Alignment)**:
   - Ngoài 4 điểm neo góc toàn trang, bổ sung điểm neo phụ ở đầu mỗi khối câu hỏi (Block Fiducial) giúp sai số căn chỉnh khi giấy in bị co giãn hoặc cong nhẹ giảm xuống `< 1px`.
3. **Chấm điểm tương đối theo hàng (Row-wise Relative Scoring)**:
   - Thay vì chỉ so sánh `fill_ratio` với một ngưỡng cứng (`0.48`), kết hợp so sánh **độ chênh lệch (Delta)** giữa ô đậm nhất và ô đậm nhì trên cùng 1 câu:
     - `CLEAR`: `max_ratio >= 0.45` và `(max_ratio - second_ratio) >= 0.20`.
     - `MULTI`: có >= 2 ô `>= 0.42` hoặc chênh lệch giữa top 2 quá nhỏ trong vùng đậm.
     - `FAINT`: tô mờ `0.22 <= max_ratio < 0.45`.
     - `BLANK`: tất cả `< 0.22`.
4. **Cắt ảnh vùng câu hỏi (Bubble Crop) cho Review Studio**:
   - Lưu tọa độ bounding-box của từng câu trong JSON để UI Review Studio có thể tự động zoom vào đúng câu đang sửa.

---

## 2. Pipeline Bất đồng bộ (Async Batch Processing)

```mermaid
sequenceDiagram
    actor GV as Giáo viên
    participant API as Flask API
    participant S3 as Object Storage
    participant Redis as Redis Queue
    participant Worker as OMR Worker

    GV->>API: Upload 100 ảnh / PDF scan
    API->>S3: Lưu file gốc
    API->>Redis: Enqueue BatchJob (100 trang)
    API-->>GV: 202 Accepted { batch_job_id }
    GV->>API: Kết nối SSE /api/batches/<id>/events
    loop Từng trang trong Worker
        Worker->>S3: Tải ảnh trang
        Worker->>Worker: Chạy OMR v2.0 + Khớp danh sách lớp
        Worker->>S3: Upload ảnh Overlay
        Worker->>Redis: PUBLISH tiến độ (processed / total)
        Redis-->>API: Chuyển tiếp sự kiện SSE
        API-->>GV: Cập nhật thanh tiến trình real-time
    end
```
