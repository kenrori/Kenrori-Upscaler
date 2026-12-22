# Lộ trình

## Đã xong ở P3

Phóng 4 lần, nhiều luồng CPU, ảnh lớn hơn, nền trong suốt, model nhẹ cho máy yếu, hiện dần kết quả, nhớ AI đã tải, giao diện nhúng được vào web Kenrori, tự đăng lên GitHub Pages.

## Việc tiếp theo

Làm trên nhánh riêng, mỗi mốc có kiểm thử và ghi rõ phần chưa xác minh. Không giả lập kết quả kiểm thử phần cứng.

1. Đo trên máy thật: Android Chrome và Brave, iPhone Safari, PC có card đồ họa. Ghi thời gian, RAM, có chuyển sang CPU hay không. Đây là phần còn thiếu nhiều nhất.
2. Làm nhiều ảnh một lần: hàng đợi, giữ thứ tự và tên, tải ZIP, tải phần đã xong khi dừng.
3. Thử một vùng trước khi chạy cả ảnh.
4. Model riêng cho trang scan (art_scan có sẵn trong gói của nunif), mức khử nhiễu mạnh hơn.
5. Đối chiếu mù 120 ảnh có quyền dùng: manga Việt, manga Nhật, manhwa, anime, bìa scan, game CG. Đổi vị trí A/B ngẫu nhiên, ít nhất ba người chấm. Không dùng PSNR để suy ra chất lượng đọc.
6. Dùng khi mất mạng (PWA), giới hạn dung lượng cất trong máy.
