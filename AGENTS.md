# Kenrori Upscaler

- Đọc README.md và ROADMAP.md trước khi sửa. Mã nguồn công khai: không đưa khóa, dữ liệu cá nhân hay ảnh của người khác vào kho.
- Kho này đứng riêng nhưng web Kenrori nhúng `engine.js`, `ui.js`, `ui.css` từ bản đăng. Giữ nguyên `KUEngine.create`, `KUpscaler.mount(el, { base, onSend, sendLabel })` và giá trị trả về `{ open, busy, dispose }`. Cần đổi thì thêm tham số mới, đừng bỏ cái cũ.
- Giao diện tiếng Việt, dùng biến màu của trang chứa, không đặt màu cứng. Lớp CSS bắt đầu bằng `ku-`.
- Giữ xử lý ảnh tại máy, không gửi điểm ảnh, tên tệp hay thông tin ảnh qua mạng. Không thêm khóa API, tài khoản, thanh toán hay theo dõi.
- Chạy `python restore.py`, `python build.py`, `python qa.py` sau mỗi thay đổi. Chạy lại `matrix.py` khi thay đổi chất lượng ảnh. Ghi rõ thiết bị thật hay mô phỏng, chạy bằng gì và phần chưa thử.
- Với model mới: kiểm tra nguồn, quyền phân phối của đúng tệp, SHA-256, thông số, rồi ghi vào `models.lock.json` và THIRD_PARTY_NOTICES.txt. Mỗi tệp dưới 25 MiB. Giữ CPU dự phòng và cho dừng.
- Dùng nhánh riêng và PR. Gộp vào main là đăng lên mạng ngay, nên chỉ gộp khi chủ dự án đồng ý. Không ghi đè lịch sử.
