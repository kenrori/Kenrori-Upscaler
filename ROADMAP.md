# Lộ trình

## Trạng thái hiện tại: P5, nhánh `claude/gracious-carson-yb45w6`

Đọc phần này trước khi làm tiếp. P4 đã gộp vào `main` ngày 23/12/2026 ([PR số 4](https://github.com/kenrori/Kenrori-Upscaler/pull/4)). P5 đang làm, chưa gộp.

Mục tiêu P5: phóng đẹp hơn waifu2x và Real-ESRGAN, bắt đầu từ loại ảnh cả hai đều làm hỏng là ảnh có lưới chấm.

Đã xong ở P5:

- AI xóa lưới chấm chạy ở cỡ gốc trước khi phóng (`app/dots.onnx`), tự nhận ra ảnh có chấm, mục "Lưới chấm" trong giao diện.
- Mã huấn luyện trong `train/`: tranh tự vẽ, tranh thật có quyền dùng, nhiều kiểu hỏng ảnh.
- Mã AI gộp vừa xóa chấm vừa phóng 4 lần (`train/merge.py`), đề thi với waifu2x và Real-ESRGAN (`train/exam.py`), sổ Google Colab (`train/colab.ipynb`).

Còn dở ở P5:

- `qa.py` chưa đạt ở ca "Lưới chấm": màu còn loang ca-rô ở lưới chấm cứng gần khớp lưới điểm ảnh (đo được 5,8, phải dưới 4). Đừng nới mức này, hãy sửa AI. Trọng số mới đang học.
- AI gộp mới chạy thử vài bước, chưa học thật. Sổ Colab chưa chạy trên máy có card đồ họa.
- Chưa so với waifu2x V3 vì nơi chạy bị chặn `unlimited.waifu2x.net`.

Số đo máy thật đầu tiên, do chủ dự án chạy bản P4 trên máy có card đồ họa: ảnh 1.394 x 1.206 phóng 4 lần mất 58 giây.

Đã xong ở P4: nhiều ảnh một lần và ZIP, thử một vùng, model cho ảnh scan và ảnh chụp, bốn mức khử nhiễu, Tự chọn theo từng ảnh, lưu JPG, bố cục điện thoại (đang chạy thì tiến độ nằm sát dưới ảnh, xong thì nút tải lên đầu bảng).

Đã xong ở P3: phóng 4 lần, nhiều luồng CPU, ảnh lớn hơn, nền trong suốt, model nhẹ cho máy yếu, hiện dần kết quả, nhớ AI đã tải, giao diện nhúng được vào web Kenrori, tự đăng lên GitHub Pages.

Chưa kiểm chứng từ P4:

- Điện thoại và card đồ họa thật. Mới chạy Chromium trên Linux bằng CPU (GitHub Actions có đủ 30 model, gồm V3), màn hình điện thoại là giả lập.
- WebGPU (`qa.py --gpu`) chưa chạy lại ở P4 và P5.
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

1. Hoàn tất P5: trọng số xóa chấm đạt `qa.py`, chấm bằng `train/exam.py` đủ 7 trang tập 16 của Pepper&Carrot (không được học tập này), rồi mở PR.
2. Học AI gộp. Thử bằng CPU trước, thấy hơn thì học bằng card đồ họa. Chỉ đưa vào web khi hơn cả hai đối thủ trên đề thi và không ngả màu.
3. Kho web `kenrori/Kenrori`, tệp `js/cong-cu.js`: cho mục `phong-anh` nhận nhiều tệp (`many: true`), gọi `cur.openAll(files)` nếu có, không thì `cur.open(files[0])`, và truyền `onSendAll` để chuyển cả lô sang công cụ nén ảnh. Làm bằng PR riêng ở kho đó, thêm ca kiểm thử vào `tests/tools.spec.cjs`.
4. Đo trên máy thật: Android Chrome và Brave, iPhone Safari, PC có card đồ họa. Ghi thời gian, RAM, có chuyển sang CPU hay không.
5. Đối chiếu mù 120 ảnh có quyền dùng: manga Việt, manga Nhật, manhwa, anime, bìa scan, game CG. Đổi vị trí A/B ngẫu nhiên, ít nhất ba người chấm. Không dùng PSNR để suy ra chất lượng đọc.
6. Dùng khi mất mạng (PWA), giới hạn dung lượng cất trong máy.
