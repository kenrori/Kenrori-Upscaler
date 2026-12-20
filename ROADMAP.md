# Lệnh giao việc cho Codex hoặc Claude

Tiếp tục Kenrori Upscaler từ P2. Làm lần lượt các mốc dưới đây cho PC và điện thoại trên nhánh riêng, giữ giao diện tiếng Việt, miễn phí và chạy cục bộ. Mỗi mốc cần test hồi quy, lưu kết quả và nêu phần chưa xác minh. Nếu gặp lỗi, sửa và chạy lại trước khi chuyển sang phần phụ thuộc. Có thể tiếp tục phần độc lập. Không giả lập kết quả kiểm thử phần cứng.

1. P2.5. Tái lập P2, đánh giá chênh lệch do ghép ô, dấu tiếng Việt và tram. Đối chiếu mù 120 ảnh có quyền dùng thuộc manga Việt, manga Nhật, manhwa, anime, bìa scan và game CG. Mỗi nhóm 10 ảnh có bản gốc, 10 ảnh thực tế. Đổi vị trí A/B ngẫu nhiên, ít nhất ba người chấm mỗi mẫu. Không dùng điểm PSNR để suy ra chất lượng đọc. Chỉ thêm Real-CUGAN hoặc MangaJaNai sau khi xác minh quyền trọng số cụ thể.
2. P3. Thêm 4× gốc đã xác minh nguồn và giới hạn RAM, nhận diện loại ảnh có lựa chọn thủ công. Có xem thử theo vùng. Test ảnh ngang, dọc, EXIF và nền trong.
3. P4. Hàng đợi từng ảnh, ZIP/CBZ, giữ thứ tự và tên, giới hạn giải nén, chặn đường dẫn thoát thư mục, cho hủy và tải phần đã xong.
4. P5. Đo CPU và WebGPU thật, RAM đỉnh, tốc độ, phục hồi khi mất GPU. Kiểm tra Android Chrome/Brave, PC và iOS nếu có máy.
5. P6. PWA offline, cache ứng dụng và model có giới hạn, có xóa cache. Đánh giá nhu cầu native dựa trên số đo.
6. P7. Kiểm thử lại độc lập trên bộ giữ riêng với Unlimited waifu2x hiện hành. Kiểm tra riêng tư, giấy phép, lỗi xử lý hàng loạt và khả năng truy cập.
7. R1.0. Chuẩn bị ứng viên phát hành, hướng dẫn, nhật ký thay đổi, danh sách hạn chế và PR. Chờ chủ dự án quyết định phát hành.
