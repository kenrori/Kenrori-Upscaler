# Kenrori Upscaler

Phóng to tranh, anime, manga, ảnh scan và ảnh chụp bằng AI ngay trong trình duyệt. Miễn phí, ảnh không rời khỏi máy. Bản P6, dùng chung cho trang riêng và mục Bộ công cụ trên web Kenrori.

## Làm được gì

- Phóng 2 lần và 4 lần. Máy tính xuất tối đa 50 triệu điểm ảnh, điện thoại 16,7 triệu.
- Làm nhiều ảnh một lần (máy tính tối đa 60, điện thoại 20). Ảnh lỗi không làm hỏng cả lô, dừng giữa chừng vẫn giữ phần đã xong, tải tất cả bằng một tệp ZIP.
- Thử một vùng trước khi chạy cả ảnh, so được hai lần thử với nhau.
- Bốn loại: tranh và anime, manga và chữ, ảnh scan, ảnh chụp. Bốn mức khử nhiễu. Chế độ Tự chọn đọc chất lượng JPG để đặt mức khử nhiễu và nhận ra trang manga đen trắng. Ảnh scan và ảnh chụp phải chọn tay.
- Xóa lưới chấm (halftone, dither) trước khi phóng, bằng AI tự huấn luyện. Tự chọn chỉ bật khi ảnh màu có lưới chấm đều; manga đen trắng giữ nguyên chấm trừ khi bạn chọn Xóa chấm.
- Vẽ lại nét cho đỡ mờ sau khi phóng: vuốt mượt dọc theo nét rồi làm sắc mép, không thêm viền trắng, không cần tải thêm AI. Tự chọn bật khi ảnh có lưới chấm hoặc nén nát; ảnh sạch, manga và ảnh chụp thì để yên trừ khi bạn chọn Vừa hoặc Mạnh.
- Nét gọn: AI của Kenrori học tiếp từ Real-ESRGAN anime, tự khử nhiễu, xóa chấm rồi phóng 4 lần cho nét liền và gọn. Chọn ở mục Ưu tiên. Chạy lâu hơn nhiều nếu máy không dùng được card đồ họa. Không dùng cho manga đen trắng và ảnh chụp.
- Xem toàn màn hình để so sánh trước và sau. Bấm vào số phần trăm để đưa ảnh về vừa khung.
- Lưu thành PNG, WebP hoặc JPG.
- Chạy nhiều luồng CPU cùng lúc (máy tính tối đa 4, điện thoại tối đa 2). Có WebGPU thì thử trước, lỗi thì tự chuyển sang CPU.
- Giữ nền trong suốt, không kéo viền đen vào mép.
- Hiện dần từng phần khi đang chạy, báo thời gian còn lại, dừng được giữa chừng.
- AI tải một lần rồi cất trong trình duyệt, có nút xóa.

## Chạy thử

Cần Python 3.11 trở lên và curl.

```sh
python restore.py                 # tải model và thư viện, khoảng 535 MB, hai AI của dự án nằm sẵn trong git
python build.py                   # gom bản chạy vào dist/
python -m http.server 8091 --bind 127.0.0.1 -d dist
```

Mở http://127.0.0.1:8091/. Không mở trực tiếp tệp HTML. Mạng chặn nguồn V3 thì dùng `python restore.py --best-effort`, công cụ sẽ tự dùng Swin UNet Art.

## Kiểm thử

```sh
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium
python qa.py                      # thêm --gpu để thử WebGPU giả lập, khá lâu
```

Khi đổi model hoặc cách ghép ô, chạy thêm `python prepare.py`, `python ref.py`, `python matrix.py` rồi `bash metrics.sh > results/psnr.txt` để đối chiếu với waifu2x. Bộ mẫu trong `results/` rất nhỏ (hai nguồn ảnh, ba tình huống), không đủ để kết luận bên nào đẹp hơn.

## Huấn luyện AI xóa lưới chấm

Cần PyTorch, torchvision, onnx và Pillow. Tranh học do `train/data.py` tự vẽ. Thêm `--anh <thư mục>` để học cả tranh thật mà bạn có quyền dùng. Chạy được bằng CPU.

Bản phát hành hiện tại (`app/dots.onnx`) học từ tranh tự vẽ và tập 3, 6, 14 của webcomic [Pepper&Carrot](https://www.peppercarrot.com) (David Revoy, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Tập 16 và 20 để riêng làm đề thi, đừng cho AI học. Trọng số qua nhiều lượt học nối tiếp trong lúc mã dữ liệu còn đổi, nên chạy lại các lệnh dưới đây không ra đúng bản này.

```bash
python train/dots.py work 3300 900                      # học, trọng số ở work/dots.pt
cp work/dots.pt work/start.pt                           # học tiếp từ trọng số này
python train/dots.py work 5400 1000 --fine --anh tranh  # luyện kỹ chấm nhỏ và học thêm tranh thật
python train/export.py work/dots.pt app/dots.onnx
```

`train/merge.py` dạy AI của kiểu Nét gọn: vừa xóa chấm vừa phóng 4 lần, khởi đầu từ Real-ESRGAN anime (BSD-3-Clause). Xuất sang web bằng `python train/export.py --gop work/merge.pt app/gop.onnx`. Nên học bằng card đồ họa:

- **Windows có card NVIDIA từ 4 GB:** cài Python 3.12 bản 64-bit, tải mã về, giải nén rồi bấm đúp `train/HOC-AI.bat`. Bộ cài để mọi thứ trong thư mục `kenrori-ai` (ở thư mục người dùng, hoặc ổ khác nếu ổ đó hết chỗ), cần khoảng 15 GB trống. Mặc định học 5 giờ rồi 3 giờ cho giai đoạn hai; muốn đổi thì gọi `train\HOC-AI.bat 10 5`. Bấm Ctrl+C để dừng, chạy lại là học tiếp. Học xong lấy `kenrori-ai-ket-qua.zip`.
- **Không có card NVIDIA:** mở `train/colab.ipynb` trên Google Colab rồi bấm Runtime → Run all. Học 2,5 giờ rồi 1 giờ cho giai đoạn hai, kết quả tự tải xuống. Cho phép dùng Google Drive thì bị ngắt vẫn học tiếp được.

Bộ cài tải tập 3, 6, 8, 10, 12, 14 và 18 của Pepper&Carrot làm tranh học. `train/exam.py` chấm điểm với waifu2x và Real-ESRGAN trên tranh chưa từng học.

Xuất xong phải ghi lại kích thước và SHA-256 của `dots.onnx` hoặc `gop.onnx` trong `app/models.lock.json`.

## Cấu trúc

| Tệp | Việc |
| --- | --- |
| `app/engine.js` | Tải và kiểm tra model, chia ô, chia việc cho các luồng, ghép ảnh |
| `app/worker.js` | Chạy AI trên từng ô, lọc nét sau khi ghép |
| `app/ui.js`, `app/ui.css` | Giao diện, gắn vào trang bất kỳ |
| `app/models.lock.json` | Danh sách model, nguồn, kích thước, mã SHA-256 |
| `app/dots.onnx`, `app/gop.onnx` | AI xóa lưới chấm và AI nét gọn của dự án, nằm sẵn trong git |
| `train/` | Sinh dữ liệu, huấn luyện và xuất AI xóa lưới chấm |
| `build.py` | Gom `dist/`, loại model bị thiếu |

Nhúng vào trang khác:

```html
<link rel="stylesheet" href="https://kenrori.github.io/Kenrori-Upscaler/ui.css">
<script src="https://kenrori.github.io/Kenrori-Upscaler/engine.js"></script>
<script src="https://kenrori.github.io/Kenrori-Upscaler/ui.js"></script>
<script>KUpscaler.mount(el, { base: 'https://kenrori.github.io/Kenrori-Upscaler/', onSend: (blob, ten) => {} })</script>
```

`mount` trả về `{ open(tệp, tên), openAll(các tệp), busy(), dispose() }`. Có thể truyền thêm `onSendAll([{ blob, name }])` để nhận cả lô ảnh đã xong, và `sendLabel` để đổi chữ trên nút gửi.

Trang chứa cần có các biến màu `--bg --s1 --s2 --tx --mu --bd --ac --aci`. Web Kenrori đang gọi đúng cách này, nên đổi tên hàm hoặc tham số ở đây phải sửa cả bên đó.

## Đưa lên mạng

Gộp vào `main` thì `.github/workflows/deploy.yml` tự kiểm thử rồi đăng lên GitHub Pages. Model được tải lúc đăng, không nằm trong git.

## Giấy phép

Model của nagadomi (waifu2x, nunif) và ONNX Runtime Web của Microsoft đều theo giấy phép MIT. Chi tiết ở `app/THIRD_PARTY_NOTICES.txt`.
