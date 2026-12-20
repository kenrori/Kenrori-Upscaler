Kenrori Upscaler P2 • bản thử độc lập • 20/12/2026
Mở terminal tại thư mục này, dùng Python 3.11 trở lên. Khôi phục model trước khi chạy.
python restore.py
python -m http.server 8091 --bind 127.0.0.1 -d app
Mở http://127.0.0.1:8091/. Điện thoại cần phục vụ thư mục app qua HTTPS. Không mở index.html bằng file://. Chưa triển khai lên mạng. Model và thư viện được tải và xác minh ở bước khôi phục, không cần khóa dịch vụ. Ảnh xử lý tại máy.
Dùng ảnh mẫu hoặc chọn PNG/JPEG/WebP tĩnh không trong suốt, tối đa 1 triệu pixel, mỗi cạnh tối đa 4096. Chỉ xuất PNG 2×. Đổi model và chạy lại rồi chọn so với bản trước. Bản trước lưu trong RAM của tab cho đến khi đổi ảnh hoặc đặt lại. Cỡ ô nhỏ khi chiều rộng <=760 hoặc deviceMemory <=4. Giới hạn áp dụng sau giải mã. Nên tránh tệp quá lớn. Chưa hỗ trợ chạy nền, PWA, 4× hoặc cả chương.
Tự động thử WebGPU + WASM, giảm cỡ ô khi lỗi rồi thử CPU. Sau 60 giây không nhận được tiến độ GPU sẽ thử lại hoặc chuyển CPU. Trình duyệt thiếu WebGPU dùng CPU. Không đảm bảo GPU nhanh hơn. Manga/Chữ bù tương phản nét xám bị mất, gồm chấm tram, không OCR hoặc nhận diện ngôn ngữ. JPEG nén chọn noise0 và làm mượt màu dọc biên khối ít thay đổi độ sáng. Chưa chứng minh hiệu quả trên nhiều ảnh. Không phục hồi được nội dung đã mất.

Bằng chứng trong results, kiểm tra SHA256SUMS bằng sha256sum -c SHA256SUMS.
Mẫu anime và JPEG chất lượng 0,38 dùng cùng một vùng từ art.png. Chữ Việt và tram do Canvas dựng. Ba tình huống, hai nguồn, chưa phải kiểm thử mù trên 120 ảnh. Tệp hi là tham chiếu 384×224, lo là đầu vào 192×112. Tất cả xử lý 2× CPU WASM một luồng trên Chromium headless, cùng ONNX Runtime Web 1.22.0. Cấu hình PC và di động mô phỏng chỉ khác cỡ ô, không đại diện cho tốc độ phần cứng. Ảnh đối chứng chạy runner.js của Unlimited waifu2x cục bộ, không tải ảnh lên website, tile 256, không TTA. So với V3 Art scale2x cho anime và manga, noise0_scale2x cho JPEG. File P2-2 là V3 giữ nét, P2-3 V3 khử nhẹ, P2-0 Swin UNet Art. Tile V3 PC 160, mobile 96. Ảnh art không lọc bổ sung. PSNR RGB so với hi, cao hơn là ít sai số hơn. Cột trong ngoặc của ImageMagick là giá trị chuẩn hóa. Không suy ra chất lượng đọc chữ từ PSNR. So với chế độ art trên cùng thiết bị, tác động của bộ lọc bổ sung rất nhỏ. Sai số do ghép ô cũng ảnh hưởng kết quả. Chưa kiểm thử Android/iOS hay GPU vật lý.
Kiểm tra lại bằng Python 3, Playwright, Chromium, ImageMagick. Đặt biến CHROME nếu cần đường dẫn Chromium. Chạy trong bản sao vì kiểm thử ghi đè PNG. Thứ tự
python prepare.py
python ref.py
python matrix.py
bash metrics.sh >results/psnr.txt
python cards.py
python smoke.py
python qa.py
python gpu.py
gpu.py sử dụng SwiftShader khi có hỗ trợ, cần xem adapter và thông báo backend trong log. Nếu không có SwiftShader có thể chạy bằng CPU. Hệ thống font khác có thể render khác. Không phục vụ thư mục bench khi triển khai. Chỉ dùng app/.
