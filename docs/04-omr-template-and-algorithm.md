# 04. Đặc tả Phiếu OMR & Thuật toán Nhận diện

## 1. Quy chuẩn thiết kế Phiếu Trả Lời Trắc Nghiệm (OMR Sheet)

Để đạt độ chính xác >= 98.5% và tốc độ xử lý nhanh, hệ thống sử dụng **phiếu chuẩn hóa do chính hệ thống sinh ra** (bằng ReportLab, khổ A4 đứng `210mm x 297mm`, độ phân giải tham chiếu `300 DPI` tương đương `2480 x 3508 px`).

### Thành phần bắt buộc trên phiếu
1. **4 Điểm neo góc (Fiducial Anchor Markers)**:
   - 4 hình vuông đen đặc kích thước `8mm x 8mm` đặt tại 4 góc của vùng nội dung chính.
   - Xung quanh mỗi điểm neo có vùng trắng đệm (quiet zone) tối thiểu `4mm` để thuật toán contour không bị dính với viền trang hoặc chữ.
2. **Vùng thông tin hành chính (Header)**:
   - Tên kỳ thi, Họ tên, Lớp (chỉ để đọc bằng mắt khi cần).
3. **Vùng Số báo danh (SBD)**:
   - Gồm `6 cột` (tương ứng 6 chữ số), mỗi cột có `10 ô tròn` từ `0` đến `9`.
4. **Vùng Mã đề**:
   - Gồm `3 cột` (tương ứng mã đề 3 chữ số, VD: `101`), mỗi cột có `10 ô tròn` từ `0` đến `9`.
5. **Vùng Câu trả lời**:
   - Bố trí theo các khối cột (VD: mẫu 50 câu chia 2 cột x 25 câu, hoặc 4 cột x 15/10 câu).
   - Mỗi câu gồm 4 ô tròn: `A`, `B`, `C`, `D` có viền mảnh (để khi tính mật độ điểm ảnh đen, viền không chiếm quá nhiều diện tích).

### Cấu trúc file cấu hình mẫu phiếu (`templates_cfg/sheet_50q.json`)
Tất cả tọa độ được **chuẩn hóa theo tỷ lệ `[0.0, 1.0]`** trên ảnh đã warp (kích thước chuẩn sau warp: `W = 1600px, H = 2260px`), giúp độc lập với độ phân giải ảnh đầu vào:

```json
{
  "template_code": "sheet_50q",
  "warped_size": [1600, 2260],
  "student_code": {
    "digits": 6,
    "x_start": 0.62, "y_start": 0.14,
    "dx": 0.032, "dy": 0.024,
    "radius_ratio": 0.009
  },
  "paper_code": {
    "digits": 3,
    "x_start": 0.85, "y_start": 0.14,
    "dx": 0.032, "dy": 0.024,
    "radius_ratio": 0.009
  },
  "questions": {
    "total": 50,
    "options": ["A", "B", "C", "D"],
    "blocks": [
      { "start_q": 1,  "end_q": 25, "x_start": 0.12, "y_start": 0.42, "dx": 0.045, "dy": 0.022 },
      { "start_q": 26, "end_q": 50, "x_start": 0.56, "y_start": 0.42, "dx": 0.045, "dy": 0.022 }
    ],
    "radius_ratio": 0.0085
  }
}
```

---

## 2. Pipeline Thuật toán OMR (7 bước)

```mermaid
flowchart LR
    S1["1. Đọc & Resize<br/>(Chuẩn hóa kích thước)"] --> S2["2. Tiền xử lý<br/>(Grayscale + Blur + Adaptive Threshold)"]
    S2 --> S3["3. Tìm 4 điểm neo<br/>(Contour vuông đặc ở 4 góc)"]
    S3 --> S4["4. Warp phối cảnh<br/>(Four-Point Transform -> 1600x2260)"]
    S4 --> S5["5. Nhị phân hóa vùng chấm<br/>(Otsu / Adaptive Threshold đảo ngược)"]
    S5 --> S6["6. Tính Fill Ratio từng ô<br/>(Đếm pixel trắng trong mask hình tròn)"]
    S6 --> S7["7. Phân loại & Vẽ Overlay<br/>(CLEAR / FAINT / MULTI / BLANK)"]
```

### Chi tiết kỹ thuật từng bước

1. **Bước 1 & 2 — Tiền xử lý**:
   - Chuyển ảnh sang Grayscale.
   - Dùng `GaussianBlur(5, 5)` để giảm nhiễu hạt giấy.
   - Dùng `adaptiveThreshold` (hoặc `Canny` kết hợp `morphologyEx`) để tìm biên sắc nét ngay cả khi ánh sáng chụp bị bóng đổ không đều.

2. **Bước 3 — Tìm 4 điểm neo (Anchor Detection)**:
   - Tìm contours ngoài cùng (`cv2.RETR_EXTERNAL`).
   - Lọc các contour thỏa mãn:
     - Số đỉnh xấp xỉ `4` (`approxPolyDP`).
     - Tỷ lệ cạnh `aspect_ratio` trong khoảng `[0.8, 1.25]` (hình vuông).
     - Diện tích nằm trong ngưỡng hợp lý so với diện tích ảnh.
     - Độ đặc (`solidity` = area / bounding_rect_area) `>= 0.80` (vì điểm neo là hình vuông tô đen đặc).
   - Phân nhóm 4 điểm theo 4 góc phần tư ảnh (`top-left`, `top-right`, `bottom-left`, `bottom-right`). Nếu không tìm đủ 4 điểm -> trả về lỗi `ANCHOR_NOT_FOUND`.

3. **Bước 4 — Căn chỉnh phối cảnh (Perspective Transform)**:
   - Dùng `cv2.getPerspectiveTransform` và `cv2.warpPerspective` đưa vùng chứa bởi 4 điểm neo về kích thước chuẩn `(1600, 2260)`.

4. **Bước 5 & 6 — Nhị phân hóa & Đo độ phủ mực (`fill_ratio`)**:
   - Áp dụng `cv2.threshold(..., THRESH_BINARY_INV | THRESH_OTSU)` trên ảnh đã warp (vùng tô đen trở thành pixel trắng `255`).
   - Tại mỗi tọa độ ô `(cx, cy)` và bán kính `r` (lấy `0.85 * r` để bỏ qua phần viền tròn in sẵn):
     - Tạo mask tròn tại `(cx, cy)` bán kính `r_inner`.
     - Tính `fill_ratio = countNonZero(roi_masked) / total_mask_pixels`.

5. **Bước 7 — Quy tắc quyết định (Decision Rules)**:
   Với mỗi câu hỏi có 4 giá trị `[rA, rB, rC, rD]`:
   - Ngưỡng cấu hình mặc định (có thể tinh chỉnh trong `config.py`):
     - `FILL_THRESHOLD_HIGH = 0.48` (chắc chắn đã tô).
     - `FILL_THRESHOLD_LOW = 0.25` (vùng nghi ngờ / tô quá mờ hoặc tẩy chưa sạch).
   - Logic phân loại:
     - Số ô có `fill_ratio >= FILL_THRESHOLD_HIGH` bằng `1` và không có ô nào khác trong vùng `[0.25, 0.48)`: -> **`CLEAR`** (hợp lệ).
     - Số ô `>= FILL_THRESHOLD_HIGH` lớn hơn `1`: -> **`MULTI`** (tô đúp -> 0 điểm, gắn cờ `NEEDS_REVIEW`).
     - Không có ô nào `>= 0.48`, nhưng có ô trong `[0.25, 0.48)`: -> **`FAINT`** (tô mờ -> chọn ô cao nhất tạm thời nhưng gắn cờ `NEEDS_REVIEW`).
     - Tất cả `< 0.25`: -> **`BLANK`** (bỏ trống -> 0 điểm).

   *Lưu ý cho SBD và Mã đề*: Mỗi cột (0–9) chọn ô có `fill_ratio` cao nhất nếu `>= 0.45`; nếu cột nào không đạt ngưỡng hoặc có 2 ô cùng cao, đánh dấu ký tự `?` và gắn cờ `NEEDS_REVIEW`.

---

## 3. Cơ chế Ảnh Debug Overlay (`visualizer.py`)

Trên bản sao của ảnh đã warp, hệ thống vẽ trực tiếp các vòng tròn/khung phản hồi:
- **Màu Xanh lá (`#22C55E`)**: Câu trả lời khớp đáp án đúng.
- **Màu Đỏ (`#EF4444`)**: Câu trả lời sai (vẽ đỏ ô học sinh chọn, đồng thời khoanh nét mảnh màu xanh vào ô đáp án đúng để giáo viên thấy ngay).
- **Màu Vàng/Cam (`#F59E0B`)**: Ô bị gắn cờ `MULTI` hoặc `FAINT` cần giáo viên kiểm tra lại.

Ảnh này được lưu vào `storage/overlays/<submission_id>.jpg` và hiển thị song song với bảng sửa tay trên màn hình `/submissions/<id>/review`.
