# Kenrori Upscaler

Bản thử P2 cho PC và điện thoại. Phóng ảnh 2× bằng Swin UNet Art hoặc V3, chạy trong trình duyệt. Hỗ trợ CPU và WebGPU, so sánh hai lần xử lý và tải PNG. Chưa có kết luận vượt waifu2x.

## Chạy thử

Cần Python 3.11 trở lên và curl. Từ thư mục dự án chạy

```sh
python restore.py
python -m http.server 8091 --bind 127.0.0.1 -d app
```

Mở http://127.0.0.1:8091/. Lần đầu khôi phục cần tải khoảng 755 MB, chủ yếu do gói model chính thức. Không cần đưa thư mục .cache lên máy chủ. Khi thử từ điện thoại, chỉ phục vụ app/ qua HTTPS. Không mở trực tiếp index.html. Dùng ảnh tĩnh không trong suốt tối đa 1 MP.

## Kiểm thử

Trên Linux dùng Python 3.12, Chromium và Playwright. Trong môi trường mới chạy sau bước khôi phục

```sh
sha256sum -c SHA256SUMS
python prepare.py
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium
python qa.py
python smoke.py
```

SHA256SUMS khóa các tệp P2 của bản thử. Nếu sửa có chủ đích, chỉ cập nhật dòng tương ứng sau khi rà soát thay đổi. Xem README.txt để chạy đối chiếu và hiểu giới hạn của bộ mẫu trong results/. Nguồn và giấy phép nằm ở app/models.lock.json và app/THIRD_PARTY_NOTICES.txt.

## Tiếp tục phát triển

Đọc AGENTS.md và ROADMAP.md. Chưa tích hợp với website chính.
