# Lộ trình

## Trạng thái hiện tại: P4, nhánh `feat/p4-nhieu-anh`

Đọc phần này trước khi làm tiếp. Mã P4 đã viết xong và qua `qa.py`, chờ gộp vào `main`.

Đã xong ở P4: nhiều ảnh một lần và ZIP, thử một vùng, model cho ảnh scan và ảnh chụp, bốn mức khử nhiễu, Tự chọn theo từng ảnh, lưu JPG, bố cục điện thoại (đang chạy thì tiến độ nằm sát dưới ảnh, xong thì nút tải lên đầu bảng).

Đã xong ở P3: phóng 4 lần, nhiều luồng CPU, ảnh lớn hơn, nền trong suốt, model nhẹ cho máy yếu, hiện dần kết quả, nhớ AI đã tải, giao diện nhúng được vào web Kenrori, tự đăng lên GitHub Pages.

Chưa kiểm chứng ở P4:

- Điện thoại và card đồ họa thật. Mới chạy Chromium trên Linux bằng CPU, màn hình điện thoại là giả lập.
- Model V3 (`v3-*.onnx`) không tải được ở máy viết P4, nên lần chạy đó dùng Swin UNet Art.
- Chế độ ảnh scan mới so trên vài ảnh scan giả lập, chưa có ảnh scan thật.

Mốc để đối chiếu: với cùng model và thiết lập, P4 ra ảnh giống P3 từng điểm ảnh trên bộ mẫu `results/`.

## Cách P4 hoạt động

- `items` trong `app/ui.js` là danh sách ảnh, `cur` là ảnh đang xem. `cfg(it)` đổi thiết lập trên màn hình (kể cả Tự chọn) thành thiết lập thật của ảnh đó, `keyOf(it)` là dấu nhận biết để biết ảnh đã làm xong với thiết lập hiện tại hay chưa.
- Ảnh đang xem giữ kết quả ngay trên khung vẽ (`held`), rời ảnh đó thì `keep()` cất thành tệp PNG để đỡ tốn bộ nhớ.
- `run()` gom các ảnh dùng chung một AI làm liền nhau để khỏi nạp lại model.
- `KUEngine.guess()` đoán loại ảnh và mức khử nhiễu. Mẫu ảnh đưa vào phải cắt ở tọa độ chia hết cho 8 để thấy đúng ô nén JPG.
- `level` trong `models.lock.json` là mức khử nhiễu 0 đến 3 trên giao diện. Tranh và ảnh chụp dùng noise0 đến noise2 của waifu2x, ảnh scan dùng noise1 đến noise3.

## Việc tiếp theo

Làm trên nhánh riêng, mỗi mốc có kiểm thử và ghi rõ phần chưa xác minh. Không giả lập kết quả kiểm thử phần cứng.

1. Kho web `kenrori/Kenrori`, tệp `js/cong-cu.js`: cho mục `phong-anh` nhận nhiều tệp (`many: true`), gọi `cur.openAll(files)` nếu có, không thì `cur.open(files[0])`, và truyền `onSendAll` để chuyển cả lô sang công cụ nén ảnh. Làm bằng PR riêng ở kho đó, thêm ca kiểm thử vào `tests/tools.spec.cjs`.
2. Đo trên máy thật: Android Chrome và Brave, iPhone Safari, PC có card đồ họa. Ghi thời gian, RAM, có chuyển sang CPU hay không.
3. Đối chiếu mù 120 ảnh có quyền dùng: manga Việt, manga Nhật, manhwa, anime, bìa scan, game CG. Đổi vị trí A/B ngẫu nhiên, ít nhất ba người chấm. Không dùng PSNR để suy ra chất lượng đọc.
4. Dùng khi mất mạng (PWA), giới hạn dung lượng cất trong máy.
