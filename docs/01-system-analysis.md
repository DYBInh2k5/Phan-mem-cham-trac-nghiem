# 01. Phân tích Hệ thống & Yêu cầu

## 1. Phân tích hiện trạng (As-Is)

Hệ thống hiện tại trong thư mục `auto_grader/` là một **prototype tối giản** gồm:
- `app.py`: Ứng dụng Flask đơn file, có 2 route (`/` và `/grade`).
- `templates/index.html` & `templates/result.html`: Giao diện HTML cơ bản để upload 2 file CSV và hiển thị bảng điểm.
- `answer_key.csv` & `student_answers.csv`: Dữ liệu mẫu 5 câu hỏi (`Q1`–`Q5`).

### Hạn chế của phiên bản hiện tại
| Hạng mục | Hiện trạng | Vấn đề |
| :--- | :--- | :--- |
| **Chấm phiếu tô đen (OMR)** | Chưa có | Mới chỉ đọc đáp án từ file CSV, chưa đáp ứng mục tiêu trong `README.md`. |
| **Lưu trữ file upload** | Ghi cứng `uploads/answer.csv` | Không tự tạo thư mục `uploads/`, dễ lỗi `FileNotFoundError`; ghi đè file giữa các lần chấm. |
| **Logic chấm điểm** | Cộng 1 điểm/câu đúng | Không hỗ trợ nhiều mã đề, không quy đổi thang điểm 10, không xử lý viết hoa/thường hay khoảng trắng. |
| **Lưu trữ & Lịch sử** | Không có database | Chấm xong mất dữ liệu, không xem lại được kết quả cũ hoặc thống kê theo lớp/kỳ thi. |
| **Xuất báo cáo** | Không có | Chỉ hiển thị bảng HTML, chưa xuất được Excel/CSV để giáo viên lưu sổ điểm. |
| **Kiểm soát lỗi** | Không có validation | Upload sai định dạng hoặc thiếu cột sẽ gây crash (HTTP 500). |

---

## 2. Mục tiêu hệ thống (To-Be)

Xây dựng hệ thống **chấm bài trắc nghiệm tự động** hỗ trợ **2 chế độ đầu vào**:
1. **Chấm từ ảnh/scan phiếu tô đen ô (OMR)**: Tự động nhận diện số báo danh (SBD), mã đề, các ô đáp án đã tô từ ảnh chụp hoặc file scan/PDF, sinh ảnh kiểm chứng (overlay) và chấm điểm hàng loạt.
2. **Chấm từ file CSV/Excel (Batch Import)**: Giữ và nâng cấp luồng chấm dữ liệu bảng cho các bài thi online hoặc dữ liệu đã số hóa.

---

## 3. Tác nhân sử dụng (Actors)

- **Giáo viên / Cán bộ chấm thi**: Tạo kỳ thi, tải mẫu phiếu hoặc in phiếu, nhập đáp án theo mã đề, tải lên ảnh/scan phiếu làm bài (hoặc CSV), kiểm tra các bài nghi ngờ tô lỗi, xem thống kê và xuất bảng điểm.
- **Quản trị viên (tùy chọn mở rộng)**: Quản lý danh sách môn học, lớp học, cấu hình mẫu phiếu OMR và sao lưu dữ liệu.

---

## 4. Yêu cầu chức năng (Functional Requirements)

### Nhóm A: Quản lý Kỳ thi & Đáp án
- **FR-01**: Tạo, sửa, xóa kỳ thi (Tên kỳ thi, môn học, ngày thi, số lượng câu hỏi, thang điểm mặc định ví dụ `10.0`).
- **FR-02**: Nhập đáp án chuẩn theo **Mã đề** (hỗ trợ nhập tay trên web hoặc import từ CSV/Excel). Một kỳ thi có thể có nhiều mã đề (VD: `101`, `102`, `103`, `104`).
- **FR-03**: Tải xuống **Mẫu phiếu trả lời trắc nghiệm chuẩn** (PDF/PNG) tương ứng với số câu hỏi (20, 40, 50, 100 câu) và file CSV mẫu.

### Nhóm B: Xử lý ảnh & Nhận diện OMR
- **FR-04**: Upload một hoặc nhiều ảnh phiếu làm bài (`.jpg`, `.png`) hoặc file `.pdf` nhiều trang (tự động tách từng trang thành ảnh).
- **FR-05**: Tự động phát hiện khung phiếu thông qua 4 điểm neo (fiducial markers) và căn chỉnh phối cảnh (perspective warp) kể cả khi ảnh bị nghiêng/xoay nhẹ.
- **FR-06**: Nhận diện tự động:
  - **Số báo danh (SBD)** (tô theo cột chữ số 0–9).
  - **Mã đề** (tô theo cột chữ số 0–9).
  - **Đáp án từng câu** (`A`, `B`, `C`, `D`).
- **FR-07**: Phát hiện và gắn cờ cảnh báo các trường hợp bất thường:
  - Tô nhiều hơn 1 ô trên cùng 1 câu (tô đúp).
  - Không tô ô nào (bỏ trống).
  - Tô quá mờ (độ phủ mực nằm trong vùng xám nghi ngờ).
  - Không nhận diện được SBD hoặc Mã đề không tồn tại trong kỳ thi.
- **FR-08**: Sinh **ảnh kiểm chứng (Debug Overlay)** vẽ khung xanh cho câu đúng, đỏ cho câu sai, vàng cho ô nghi ngờ/tô đúp để giáo viên đối chiếu trực quan.

### Nhóm C: Chấm điểm, Hậu kiểm & Báo cáo
- **FR-09**: Hỗ trợ upload và chấm hàng loạt từ file CSV/Excel (nâng cấp từ bản hiện tại, tự chuẩn hóa dữ liệu).
- **FR-10**: Cho phép giáo viên **chỉnh sửa thủ công (Manual Review)** đáp án/SBD/Mã đề của những phiếu bị gắn cờ cảnh báo ngay trên giao diện web và tự động tính lại điểm.
- **FR-11**: Thống kê kết quả kỳ thi: Điểm trung bình, cao nhất, thấp nhất, phổ điểm, và **tỉ lệ trả lời đúng theo từng câu hỏi** (giúp nhận diện câu hỏi quá khó/sai đề).
- **FR-12**: Xuất bảng điểm chi tiết ra **Excel (`.xlsx`)** và **CSV (`.csv`)**.

---

## 5. Yêu cầu phi chức năng (Non-Functional Requirements)

- **NFR-01 (Độ chính xác OMR)**: Đạt độ chính xác nhận diện >= **98.5%** trên ảnh scan hoặc ảnh chụp rõ nét (đủ sáng, không bị che khuất điểm neo).
- **NFR-02 (Hiệu năng)**: Thời gian xử lý trung bình <= **1.5 giây/phiếu** trên CPU thông thường. Hỗ trợ xử lý hàng loạt 50–100 phiếu không làm treo giao diện.
- **NFR-03 (Độ tin cậy & An toàn dữ liệu)**: Tên file upload phải được chuẩn hóa bằng UUID; lỗi ở 1 phiếu không làm sập toàn bộ batch chấm điểm.
- **NFR-04 (Khả năng bảo trì)**: Tách biệt rõ tầng Web/API, tầng Nghiệp vụ (Grading Service), tầng Xử lý ảnh (OMR Engine) và tầng Dữ liệu (Repository/DB).
- **NFR-05 (Khả năng mở rộng mẫu phiếu)**: Cấu trúc tọa độ phiếu OMR được định nghĩa bằng file cấu hình (JSON/YAML), dễ dàng thêm mẫu phiếu mới (20, 40, 50, 100 câu) mà không cần sửa thuật toán lõi.

---

## 6. Sơ đồ Use Case tổng quan

```mermaid
flowchart LR
    Teacher(["Giáo viên / Cán bộ chấm thi"])
    
    subgraph System["Hệ thống Chấm Trắc Nghiệm (OMR Auto-Grader)"]
        UC1["Tạo kỳ thi & Quản lý mã đề"]
        UC2["Tải mẫu phiếu chuẩn (PDF/PNG)"]
        UC3["Upload ảnh/PDF phiếu làm bài"]
        UC4["Chấm bài từ CSV/Excel"]
        UC5["Xử lý OMR & Chấm điểm tự động"]
        UC6["Hậu kiểm & Sửa tay phiếu lỗi"]
        UC7["Xem thống kê & Phổ điểm"]
        UC8["Xuất bảng điểm (Excel/CSV)"]
    end

    Teacher --> UC1
    Teacher --> UC2
    Teacher --> UC3
    Teacher --> UC4
    UC3 --> UC5
    UC4 --> UC5
    Teacher --> UC6
    Teacher --> UC7
    Teacher --> UC8
```
