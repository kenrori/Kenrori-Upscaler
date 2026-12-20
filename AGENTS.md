# Kenrori Upscaler

- Đọc README.md và README.txt trước khi sửa. Giữ dự án độc lập với website Kenrori.
- web app tĩnh trong app/. Giao diện tiếng Việt. Giữ xử lý ảnh tại máy, không gửi pixel, tên tệp hay metadata qua mạng. Không thêm khóa API, tài khoản, thanh toán hay telemetry.
- Dùng python restore.py rồi python prepare.py. Chạy python qa.py và python smoke.py sau khi sửa giao diện hoặc worker. Chạy lại matrix.py khi thay đổi chất lượng ảnh, đối chiếu theo README.txt. Ghi rõ thiết bị thật, mô phỏng, backend và phần chưa thử.
- Với trọng số mới, kiểm tra nguồn, quyền phân phối của đúng tệp, SHA-256, phiên bản, thông số và notices. Không tin file tải về trước khi kiểm tra. Giữ CPU dự phòng và cho hủy.
- Dùng nhánh riêng, tránh thay đổi không liên quan. Không tự công bố, mua GPU, gửi dữ liệu người dùng hoặc ghi đè lịch sử.
