# Kenrori Upscaler

Phóng to tranh, anime và manga bằng AI ngay trong trình duyệt. Miễn phí, ảnh không rời khỏi máy. Bản P3, dùng chung cho trang riêng và mục Bộ công cụ trên web Kenrori.

## Làm được gì

- Phóng 2 lần và 4 lần. Máy tính xuất tối đa 50 triệu điểm ảnh, điện thoại 16,7 triệu.
- Chạy nhiều luồng CPU cùng lúc (máy tính tối đa 4, điện thoại tối đa 2). Có WebGPU thì thử trước, lỗi thì tự chuyển sang CPU.
- Giữ nền trong suốt, không kéo viền đen vào mép.
- Hiện dần từng phần khi đang chạy, báo thời gian còn lại, dừng được giữa chừng.
- AI tải một lần rồi cất trong trình duyệt, có nút xóa.

## Chạy thử

Cần Python 3.11 trở lên và curl.

```sh
python restore.py                 # tải model và thư viện, khoảng 150 MB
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

## Cấu trúc

| Tệp | Việc |
| --- | --- |
| `app/engine.js` | Tải và kiểm tra model, chia ô, chia việc cho các luồng, ghép ảnh |
| `app/worker.js` | Chạy AI trên từng ô, lọc nét sau khi ghép |
| `app/ui.js`, `app/ui.css` | Giao diện, gắn vào trang bất kỳ |
| `app/models.lock.json` | Danh sách model, nguồn, kích thước, mã SHA-256 |
| `build.py` | Gom `dist/`, loại model bị thiếu |

Nhúng vào trang khác:

```html
<link rel="stylesheet" href="https://kenrori.github.io/Kenrori-Upscaler/ui.css">
<script src="https://kenrori.github.io/Kenrori-Upscaler/engine.js"></script>
<script src="https://kenrori.github.io/Kenrori-Upscaler/ui.js"></script>
<script>KUpscaler.mount(el, { base: 'https://kenrori.github.io/Kenrori-Upscaler/', onSend: (blob, ten) => {} })</script>
```

Trang chứa cần có các biến màu `--bg --s1 --s2 --tx --mu --bd --ac --aci`. Web Kenrori đang gọi đúng cách này, nên đổi tên hàm hoặc tham số ở đây phải sửa cả bên đó.

## Đưa lên mạng

Gộp vào `main` thì `.github/workflows/deploy.yml` tự kiểm thử rồi đăng lên GitHub Pages. Model được tải lúc đăng, không nằm trong git.

## Giấy phép

Model của nagadomi (waifu2x, nunif) và ONNX Runtime Web của Microsoft đều theo giấy phép MIT. Chi tiết ở `app/THIRD_PARTY_NOTICES.txt`.
