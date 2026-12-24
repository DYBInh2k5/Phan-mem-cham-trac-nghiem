# Tài liệu Phân tích & Thiết kế Hệ thống Chấm Trắc Nghiệm (OMR Auto-Grader)

Tài liệu này cung cấp đầy đủ phân tích hiện trạng, yêu cầu, kiến trúc, thiết kế cơ sở dữ liệu, API, đặc tả thuật toán OMR (nhận diện ô tô đen) và lộ trình phát triển cho dự án **Phan-mem-cham-trac-nghiem**.

## Mục lục tài liệu

1. **[01. Phân tích hệ thống & Yêu cầu](./01-system-analysis.md)**
   - Đánh giá hiện trạng prototype hiện tại
   - Mục tiêu hệ thống & đối tượng sử dụng
   - Yêu cầu chức năng (Functional Requirements)
   - Yêu cầu phi chức năng (Non-Functional Requirements)
   - Sơ đồ Use Case & luồng nghiệp vụ chính

2. **[02. Kiến trúc hệ thống & Công nghệ](./02-architecture-and-tech-stack.md)**
   - Kiến trúc tổng thể (Modular Architecture)
   - Tech Stack đề xuất & lý do lựa chọn
   - Cấu trúc thư mục chuẩn của dự án
   - Luồng dữ liệu đầu cuối (End-to-End Data Flow)

3. **[03. Thiết kế Cơ sở dữ liệu & API](./03-database-and-api-design.md)**
   - Sơ đồ ERD & mô tả chi tiết các bảng (SQLite / SQLAlchemy)
   - Thiết kế Routes & REST API (Request / Response)
   - Quy tắc chấm điểm & xử lý ngoại lệ

4. **[04. Đặc tả Phiếu OMR & Thuật toán Nhận diện](./04-omr-template-and-algorithm.md)**
   - Quy chuẩn thiết kế phiếu trả lời trắc nghiệm (A4, điểm neo, SBD, Mã đề, ô đáp án)
   - Pipeline xử lý ảnh OpenCV chi tiết (7 bước)
   - Quy tắc xác định tô hợp lệ, tô mờ, tô đúp, bỏ trống
   - Cơ chế ảnh Debug Overlay để hậu kiểm

5. **[05. Lộ trình Phát triển & Hướng dẫn Triển khai](./05-roadmap-and-implementation-plan.md)**
   - Lộ trình theo 4 Phase (từ MVP đến hoàn thiện)
   - Danh sách công việc chi tiết & tiêu chí nghiệm thu
   - Hướng dẫn cài đặt môi trường & kiểm thử
