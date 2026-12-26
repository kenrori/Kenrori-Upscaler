# Lộ trình

## Trạng thái hiện tại: P6

Đọc phần này trước khi làm tiếp. P5 (xóa lưới chấm, vẽ lại nét) đã gộp vào `main` ngày 24/12/2026 qua PR số 6. P6 thêm kiểu "Nét gọn", đã gộp ngày 25/12/2026 qua PR số 7. P6.1 dạy thêm cho Nét gọn về khói, nằm trên nhánh, chờ chủ dự án duyệt.

Đã xong ở P6.1 (chỉ thay `app/gop.onnx`, các kiểu khác không đổi):

- Lỗi: khói mềm phủ chấm li ti bị vẽ thành mảng phẳng mép cứng kèm vệt chéo. Nguồn lỗi là bước xóa chấm; bước phóng chép lại. Bài học khói cũ toàn chấm to và mây quá mượt nên không bao giờ gặp ca này.
- Thêm bài khói riêng trong `train/data.py` (`billow`, `fume`, `mist`, tỉ lệ `FUME` 35%), học tiếp giai đoạn hai 2.918 bước bằng CPU từ bản P6. Bản phát hành trộn 70% bản mới với 30% bản P6: bản mới nguyên chất sạch khói hơn chút nhưng làm sứt nét mảnh và kém ở chấm nhỏ.
- Đề khói mới `train/exam.py --khoi`.

| | Web P6 | P6.1 |
| --- | --- | --- |
| Đề khói, 20 ảnh tự vẽ: PSNR / LPIPS | 35,57 / 0,214 | 36,65 / 0,154 |
| Tập 16, 42 ảnh | 20,54 / 0,340 | 20,49 / 0,328 |
| Tập 20, 42 ảnh | 21,96 / 0,326 | 21,90 / 0,319 |

Cả ba đề nay đều đã dùng để chọn tỉ lệ trộn, nên lần so với đối thủ tiếp theo cần một đề mới.

Đã thử cho khói, đừng lặp lại: làm mềm mọi mép yếu dưới lưới chấm (hết vệt nhưng LPIPS ở chấm nhỏ xấu đi từ 0,42 thành 0,53); nhận vùng khói theo mật độ nét (dính cả tóc và vải); cộng lại phần sắc độ đã làm mờ của ảnh gốc (vô hại nhưng vệt chéo còn nguyên).

Đã xong ở P6:

- AI gộp (`app/gop.onnx`, 17,1 MiB) làm lựa chọn "Nét gọn" ở mục Ưu tiên, chỉ khi phóng 4 lần. `run()` luôn cho ảnh qua `dots.onnx` trước, rồi đưa cả ảnh đã xóa chấm lẫn ảnh gốc (6 kênh) cho AI này. Người gọi cũ không bị ảnh hưởng: phải truyền `quality: 'gop'` mới dùng.
- Không dùng cho manga, ảnh chụp, trang đen trắng còn chấm hay khi chọn Giữ lại chấm: các ca đó tự về AI cũ.
- Bản này là trộn trọng số ba lần học bằng CPU: 30% giai đoạn một ở bước 2.770, 35% giai đoạn hai ở bước 5.685 và 35% ở bước 7.104.

Điểm P6, phóng 4 lần, cùng luật với bảng P5 bên dưới. Đề tập 16 đã được dùng để chọn bản trộn nên điểm có thể hơi ưu ái. Đề tập 20 (7 trang, 42 ảnh) là đề mới, bản dự thi được chốt trước khi có điểm:

| Trung bình 42 ảnh | waifu2x | Real-ESRGAN | Web P5 | Nét gọn |
| --- | --- | --- | --- | --- |
| Tập 20, PSNR (cao là tốt) | 22,11 | 20,77 | 22,24 | 21,96 |
| Tập 20, LPIPS (thấp là tốt) | 0,428 | 0,353 | 0,468 | **0,326** |
| Tập 16, PSNR | 20,50 | 19,60 | 20,64 | 20,54 |
| Tập 16, LPIPS | 0,426 | 0,344 | 0,479 | 0,340 |

| Tập 20 theo kiểu ảnh | PSNR: waifu2x / Real-ESRGAN / Nét gọn | LPIPS |
| --- | --- | --- |
| Sạch | 26,94 / 23,21 / 24,95 | 0,225 / 0,211 / 0,175 |
| Răng cưa | 21,21 / 21,20 / 22,53 | 0,270 / 0,280 / 0,231 |
| JPG nát | 23,10 / 21,39 / 22,06 | 0,420 / 0,301 / 0,319 |
| Nhòe và hạt | 22,34 / 21,66 / 21,85 | 0,507 / 0,347 / 0,314 |
| Chấm nhỏ | 19,32 / 18,36 / 20,02 | 0,550 / 0,462 / 0,406 |
| Chấm to và JPG | 19,76 / 18,79 / 20,36 | 0,594 / 0,516 / 0,514 |

Đọc bảng: trên đề mới, Nét gọn hơn Real-ESRGAN ở cả hai thước đo (khoảng 95% theo trang: PSNR hơn 0,88 đến 1,44, LPIPS hơn 0,009 đến 0,044). So với waifu2x thì gần mắt người hơn rõ nhưng PSNR kém 0,02 đến 0,26. Ảnh sạch và JPG nát waifu2x vẫn trung thực hơn, vì Nét gọn vẽ nét đậm và gọn hơn bản gốc. Cả hai đề đều là tranh của một họa sĩ, và chưa có người chấm mù, nên chưa được nói là vượt hẳn.

Nếu chọn AI theo ảnh (ảnh sạch dùng model cũ, còn lại dùng Nét gọn) thì tập 20 được 22,30 và 0,336, tập 16 được 20,84 và 0,345. Muốn làm tự động phải nhận ra được ảnh răng cưa, hiện `guess()` coi ảnh đó là sạch.

Chưa thử ở P6: tốc độ trên card đồ họa thật và trên điện thoại. Bằng CPU 3 luồng, 0,26 triệu điểm ảnh đầu ra mất 14 đến 20 giây, nên chưa đặt làm mặc định.

Mục tiêu P5: phóng đẹp hơn waifu2x và Real-ESRGAN, bắt đầu từ loại ảnh cả hai đều làm hỏng là ảnh có lưới chấm.

Đã xong ở P5:

- AI xóa lưới chấm chạy ở cỡ gốc trước khi phóng (`app/dots.onnx`), mục "Lưới chấm" trong giao diện.
- `KUEngine.guess()` nhận ra lưới chấm bằng phổ (`dotted` trong `app/engine.js`), kể cả chấm nhạt bị nét mực át. Ảnh đen trắng luôn giữ chấm khi để Tự chọn.
- Bước "Vẽ lại nét" sau khi phóng (`redraw` trong `app/worker.js`, tham số mới `lines` 0/1/2). Không dùng AI.
- Mã huấn luyện trong `train/`: tranh tự vẽ, tranh thật có quyền dùng, nhiều kiểu hỏng ảnh.
- Mã AI gộp vừa xóa chấm vừa phóng 4 lần (`train/merge.py`), đề thi với waifu2x và Real-ESRGAN (`train/exam.py`), sổ Google Colab (`train/colab.ipynb`), bộ cài cho Windows có card NVIDIA (`train/HOC-AI.bat`, `train/hoc.py`).

Điểm P5 trên `train/exam.py`, phóng 4 lần, 7 trang tập 16 của Pepper&Carrot (AI chưa học), chạy bằng CPU. waifu2x (bản 02/05/2025 và V3, V3 chỉ có 2 lần nên chạy hai lượt) và Real-ESRGAN (anime_6B, x4plus) được lấy thiết lập tốt nhất trên từng ảnh và từng thước đo, kể cả làm mờ chấm trước. Kenrori chỉ dùng một thiết lập và được báo trước ảnh nào có chấm.

| Kiểu ảnh | PSNR: waifu2x / Real-ESRGAN / Kenrori | LPIPS (thấp là tốt) |
| --- | --- | --- |
| Sạch | 25,04 / 21,93 / 25,04 | 0,200 / 0,207 / 0,212 |
| Răng cưa | 19,29 / 19,54 / 18,69 | 0,288 / 0,270 / 0,306 |
| JPG nát | 21,73 / 20,42 / 21,56 | 0,396 / 0,283 / 0,464 |
| Nhòe và hạt | 20,91 / 20,54 / 20,55 | 0,484 / 0,344 / 0,605 |
| Chấm nhỏ | 17,80 / 17,29 / **18,79** | 0,560 / 0,443 / 0,617 |
| Chấm to và JPG | 18,24 / 17,87 / **19,18** | 0,627 / 0,516 / 0,669 |

Đọc bảng: ở ảnh có chấm, Kenrori trung thành với tranh gốc nhất nhưng còn mềm. Ở ảnh không chấm, Kenrori dùng chính model waifu2x nên chưa hơn. Chưa được nói là đã vượt cả hai.

Vẽ lại nét, đo bằng đúng mã trên web với 42 ảnh của đề thi trên, phóng 4 lần (PSNR / LPIPS):

| Kiểu ảnh | Không | Vừa | Mạnh |
| --- | --- | --- | --- |
| Sạch | 25,04 / 0,212 | 23,55 / 0,226 | 22,64 / 0,219 |
| Răng cưa | 18,69 / 0,306 | 19,04 / 0,284 | 18,53 / 0,284 |
| JPG nát | 21,56 / 0,464 | 21,32 / 0,413 | 21,05 / 0,387 |
| Nhòe và hạt | 20,55 / 0,604 | 20,99 / 0,528 | 21,03 / 0,484 |
| Chấm nhỏ | 18,79 / 0,615 | 18,73 / 0,594 | 18,64 / 0,577 |
| Chấm to và JPG | 19,18 / 0,668 | 19,17 / 0,642 | 19,13 / 0,623 |
| Trung bình | 20,64 / 0,478 | 20,47 / 0,448 | 20,17 / 0,429 |

Phóng 2 lần, 28 ảnh có chấm, nén nát hoặc nhòe: trung bình 21,72 / 0,421 khi không vẽ lại nét, 21,79 / 0,403 ở mức Vừa, 21,70 / 0,374 ở mức Mạnh. Ảnh sạch ở mức 2 lần chưa đo.

Vì ảnh sạch bị xấu đi nên Tự chọn chỉ bật mức Vừa khi ảnh có chấm hoặc cần khử nhiễu từ mức 2. LPIPS giảm nhiều hơn nếu bỏ bước vuốt dọc nét, nhưng nhìn bằng mắt thì nét lộ gợn. Tốn khoảng 13 giây cho 27 triệu điểm ảnh với 4 nhân CPU. Thử bản Python của bước này trên ảnh ra của AI gộp thì LPIPS xấu đi, 0,354 thành 0,372, nên khi đưa AI gộp vào web thì đừng tự bật.

Còn dở ở P5:

- AI gộp mới học bằng CPU (đưa vào web ở P6). Sổ Colab đã được chủ dự án chạy trên card đồ họa thật nhưng chưa lấy được tệp kết quả. Bộ cài Windows chưa chạy trên card thật; GitHub Actions chỉ thử bộ cài trên Windows bằng CPU.
- AI xóa chấm làm nhạt một phần nét gạch ca-rô vẽ tay: đo trên ảnh thử của chủ dự án còn 0,91 so với ảnh gốc, dải yếu nhất 0,78, và thay đổi theo chỗ đặt ô. AI gộp giữ được 0,98 vì thấy cả ảnh gốc.
- Xóa chấm còn để lại vài sọc rất mờ ở vùng khói có chấm (Nét gọn đã sửa ở P6.1, các kiểu khác còn), và không tự nhận ra lưới chấm thưa hơn 8 px.

Đưa AI gộp vào web, đã đo trước bằng bản học thử (ngày 24/12/2026, Chromium trên Linux, một luồng):

- Phần xóa chấm trùng `app/dots.onnx` nên chỉ cần thêm phần phóng, 17,1 MiB (`train/export.py --gop`). Viền ô 16 điểm ảnh.
- Luôn chạy cả bước xóa chấm, kể cả ảnh không có chấm: bỏ qua thì ảnh răng cưa xấu đi, LPIPS 0,288 thành 0,356.
- CPU: 54 giây cho mỗi triệu điểm ảnh đầu ra, model waifu2x 4 lần chỉ 12 giây. Vì vậy AI gộp chỉ nên là mặc định khi có WebGPU; máy chạy bằng CPU giữ model hiện tại, trừ khi người dùng tự chọn. Muốn dùng rộng trên CPU và điện thoại thì phải dạy thêm một bản nhỏ học theo bản này.
- WebGPU giả lập (SwiftShader) chạy được và ra kết quả trùng CPU. Tốc độ trên card thật chưa đo.
- Đã nối vào web ở P6 dưới dạng lựa chọn. Việc còn lại: đo trên card thật rồi mới tính chuyện tự chọn.
- Chưa thử: manga đen trắng muốn giữ chấm. AI gộp luôn xóa chấm nên ca này vẫn dùng model cũ.

Đã thử khi dạy AI gộp, đừng lặp lại:

- Cho phần xóa chấm học tiếp trong AI gộp: lần nào cũng hỏng một thứ, hoặc sọc trên khói quay lại, hoặc xóa lây nét gạch vẽ tay. Nay phần này đứng yên, chỉ phần phóng học. `app/dots.onnx` là bản trộn trọng số nửa nửa giữa bản cũ (giữ nét gạch tốt) và bản học thêm bài khói (sạch sọc). Tỉ lệ được chọn theo hai ảnh thật của chủ dự án; trộn 60% trở lên thì `qa.py` báo vùng phẳng còn gợn quá ngưỡng. Trên đề thi thì ngang bản cũ.
- Phần phóng chỉ thấy ảnh đã xóa chấm: sạch sọc nhưng mất chi tiết ở ảnh sạch, LPIPS xấu đi từ 0,350 thành 0,370. Nay nó thấy cả ảnh gốc.
- Bài "gạch chéo vẽ tay dưới lớp chấm", hai kiểu khác nhau: phần xóa chấm giữ nét gạch kém hơn, phần phóng học 40 phút thì LPIPS xấu đi từ 0,358 thành 0,379. Đã bỏ.

Số đo máy thật đầu tiên, do chủ dự án chạy bản P4 trên máy có card đồ họa: ảnh 1.394 x 1.206 phóng 4 lần mất 58 giây.

Đã xong ở P4: nhiều ảnh một lần và ZIP, thử một vùng, model cho ảnh scan và ảnh chụp, bốn mức khử nhiễu, Tự chọn theo từng ảnh, lưu JPG, bố cục điện thoại (đang chạy thì tiến độ nằm sát dưới ảnh, xong thì nút tải lên đầu bảng).

Đã xong ở P3: phóng 4 lần, nhiều luồng CPU, ảnh lớn hơn, nền trong suốt, model nhẹ cho máy yếu, hiện dần kết quả, nhớ AI đã tải, giao diện nhúng được vào web Kenrori, tự đăng lên GitHub Pages.

Chưa kiểm chứng từ P4:

- Toàn màn hình trên iPhone thật, mới giả lập bằng cách tắt Fullscreen API trong Chromium.
- Điện thoại và card đồ họa thật. Mới chạy Chromium trên Linux bằng CPU (GitHub Actions có đủ 30 model, gồm V3), màn hình điện thoại là giả lập.
- WebGPU (`qa.py --gpu`) chưa chạy lại ở P4 và P5.
- Chế độ ảnh scan mới so trên vài ảnh scan giả lập, chưa có ảnh scan thật.

Mốc để đối chiếu: với cùng model và thiết lập, P4 ra ảnh giống P3 từng điểm ảnh trên bộ mẫu `results/`. P5 giống P4 trên 7 mẫu chạy được ở đây (không có V3), khi ảnh không có lưới chấm.

## Cách P4 hoạt động

- `items` trong `app/ui.js` là danh sách ảnh, `cur` là ảnh đang xem. `cfg(it)` đổi thiết lập trên màn hình (kể cả Tự chọn) thành thiết lập thật của ảnh đó, `keyOf(it)` là dấu nhận biết để biết ảnh đã làm xong với thiết lập hiện tại hay chưa.
- Ảnh đang xem giữ kết quả ngay trên khung vẽ (`held`), rời ảnh đó thì `keep()` cất thành tệp PNG để đỡ tốn bộ nhớ.
- Khung xem: `bw`, `bh` là cỡ ảnh ở mức 100%, `mid` là điểm của ảnh đang nằm giữa khung. Toàn màn hình (`fs`) dùng Fullscreen API, máy không có như iPhone thì phủ kín trang bằng popover.
- `run()` gom các ảnh dùng chung một AI làm liền nhau để khỏi nạp lại model.
- `KUEngine.guess()` đoán loại ảnh và mức khử nhiễu. Mẫu ảnh đưa vào phải cắt ở tọa độ chia hết cho 8 để thấy đúng ô nén JPG.
- `level` trong `models.lock.json` là mức khử nhiễu 0 đến 3 trên giao diện. Tranh và ảnh chụp dùng noise0 đến noise2 của waifu2x, ảnh scan dùng noise1 đến noise3.

## Việc tiếp theo

Làm trên nhánh riêng, mỗi mốc có kiểm thử và ghi rõ phần chưa xác minh. Không giả lập kết quả kiểm thử phần cứng.

1. Học tiếp AI gộp bằng card đồ họa trên Google Colab vì máy chủ dự án không có card NVIDIA. Học thêm bằng CPU đã chạm trần. Không cho học tập 16 và 20 của Pepper&Carrot vì đó là đề thi. Bản mới phải hơn `app/gop.onnx` trên cả hai đề và không ngả màu thì mới thay. Đo Nét gọn trên card thật, nhận ra ảnh răng cưa, rồi mới để Tự chọn dùng nó.
2. Kho web `kenrori/Kenrori`, tệp `js/cong-cu.js`: cho mục `phong-anh` nhận nhiều tệp (`many: true`), gọi `cur.openAll(files)` nếu có, không thì `cur.open(files[0])`, và truyền `onSendAll` để chuyển cả lô sang công cụ nén ảnh. Làm bằng PR riêng ở kho đó, thêm ca kiểm thử vào `tests/tools.spec.cjs`.
3. Đo trên máy thật: Android Chrome và Brave, iPhone Safari, PC có card đồ họa. Ghi thời gian, RAM, có chuyển sang CPU hay không.
4. Đối chiếu mù 120 ảnh có quyền dùng: manga Việt, manga Nhật, manhwa, anime, bìa scan, game CG. Đổi vị trí A/B ngẫu nhiên, ít nhất ba người chấm. Không dùng PSNR để suy ra chất lượng đọc.
5. Dùng khi mất mạng (PWA), giới hạn dung lượng cất trong máy.
