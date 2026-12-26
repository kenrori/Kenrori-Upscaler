"""Tự sinh dữ liệu huấn luyện AI xóa chấm. Không dùng ảnh của ai: chỉ hình khối, nét, chữ vẽ bằng mã.

clean() vẽ một tranh sạch kèm mặt nạ nét; screen() phủ lưới chấm lên, giữ nguyên màu trung bình của từng vùng.
Mọi số ngẫu nhiên đi từ hạt giống nên chạy lại ra đúng dữ liệu cũ.
"""
import glob, math, os
from pathlib import Path
import numpy as np, torch
import torch.nn.functional as F
from torchvision.io import decode_jpeg, encode_jpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = [f for f in sorted(glob.glob('/usr/share/fonts/**/*.[to]tf', recursive=True)) if any(k in f for k in ('DejaVu', 'Liberation', 'Inter-', 'FreeS'))]
FONTS += [str(p) for n in 'arial arialbd segoeui segoeuib tahoma tahomabd verdana verdanab times timesbd cour courbd calibri'.split() if (p := Path(os.getenv('WINDIR') or 'C:/Windows') / 'Fonts' / f'{n}.ttf').exists()]
WORDS = 'Đừng ngoảnh lại! Cậu vẫn ổn chứ? Ừ, mình ổn mà. Chạy đi! Không thể nào… HẢ?! RẦM Đợi đã Sư phụ, con về rồi! BOOM What? 123 Ầm ầm'.split()

def cloud(r, n, lo, hi, keep=.55):
    """Nhiễu nhiều tầng, 0..1. keep gần 1 thì sần như khói, giấy, vải; nhỏ thì mượt"""
    out = np.zeros((n, n), np.float32); w = 1
    for k in range(lo, hi):
        g = Image.fromarray(r.random((2 ** k + 1, 2 ** k + 1)).astype(np.float32))
        out += w * np.asarray(g.resize((n, n), Image.BICUBIC)); w *= keep
    out -= out.min(); return out / (out.max() + 1e-6)

def color(r):
    k = r.random()
    if k < .15: return np.full(3, r.random() * .12)
    if k < .3: return np.full(3, 1 - r.random() * .12)
    if k < .4: return np.full(3, r.random())
    h, s, v = r.random() * 6, r.random() ** .7, .15 + .85 * r.random()
    return np.array([v * (1 - s * (1 - np.clip(2 - abs((h - o + 3) % 6 - 3), 0, 1))) for o in (0, 2, 4)])

def curve(r, n, spread=.6):
    a = r.random(2) * n; ang = r.random() * 6.283; L = (.15 + spread * r.random()) * n; bend = r.normal(0, .9)
    t = np.linspace(0, 1, 28)[:, None]; b = a + L * np.array([math.cos(ang), math.sin(ang)]); m = (a + b) / 2 + bend * L * .5 * np.array([-math.sin(ang), math.cos(ang)])
    return (1 - t) ** 2 * a + 2 * t * (1 - t) * m + t * t * b

def stroke(d, pts, w, fill):
    """Nét thon hai đầu như bút mực"""
    k = len(pts); u = np.sin(np.linspace(.12, math.pi - .12, k)) * w / 2
    g = np.gradient(pts, axis=0); g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-6; q = np.stack([-g[:, 1], g[:, 0]], 1) * u[:, None]
    d.polygon([tuple(p) for p in np.concatenate([pts + q, (pts - q)[::-1]])], fill=fill)

def blob(r, n):
    k = int(r.integers(5, 14)); c = r.random(2) * n; R = n * (.05 + .35 * r.random() ** 1.5); a = np.sort(r.random(k) * 6.283); rr = R * (1 - r.random() * .8 * r.random(k))
    P = c + np.stack([np.cos(a) * rr, np.sin(a) * rr], 1)
    if r.random() < .6:
        # làm cong đường viền bằng cắt góc (Chaikin)
        for _ in range(3): Q = np.roll(P, -1, 0); P = np.stack([.75 * P + .25 * Q, .25 * P + .75 * Q], 1).reshape(-1, 2)
    return P

def rough(r, n):
    top = int(math.log2(n)) + 1; return cloud(r, n, int(r.integers(2, 5)), int(r.integers(top - 2, top + 1)), .6 + .4 * r.random())

def clean(seed, n=384, raw=False, S=2):
    """raw: trả tranh gấp đôi cỡ, chưa làm mượt răng cưa, để tự tạo cặp răng cưa và mượt. S: số điểm vẽ trên mỗi điểm ảnh"""
    r = np.random.default_rng(seed); N = n * S
    c1, c2 = color(r), color(r); t = (rough(r, N) if r.random() < .45 else cloud(r, N, 1, int(r.integers(3, 8))))[..., None]; t = np.clip((t - .5) * (1 + 3 * r.random() ** 2) + .5, 0, 1); img = c1 * (1 - t) + c2 * t
    lines = Image.new('L', (N, N), 0)
    for _ in range(int(r.integers(6, 34))):
        P = blob(r, N); m = Image.new('L', (N, N), 0); ImageDraw.Draw(m).polygon([tuple(p) for p in P], fill=255); M = np.asarray(m, np.float32)[..., None] / 255
        a = color(r); k = r.random()
        if k < .4: fill = a
        else:
            b = a * (.3 + .6 * r.random()) if r.random() < .6 else color(r)
            if k < .75: th = r.random() * 6.283; yy, xx = np.mgrid[0:N, 0:N] / N; g = np.clip((np.cos(th) * (xx - P[:, 0].mean() / N) + np.sin(th) * (yy - P[:, 1].mean() / N)) * (1 + 6 * r.random()) + .5, 0, 1)
            elif k < .88: g = cloud(r, N, 2, int(r.integers(4, 8)))
            else: g = np.clip((rough(r, N) - .5) * (1 + 3 * r.random()) + .5, 0, 1)
            fill = a * (1 - g[..., None]) + b * g[..., None]
        img = img * (1 - M) + fill * M
        if r.random() < .7:
            w = max(2, int(S * (.8 + 3.2 * r.random() ** 2))); Q = [tuple(p) for p in np.concatenate([P, P[:2]])]
            lines.paste(0, mask=m); ImageDraw.Draw(lines).line(Q, fill=255, width=w, joint='curve')
        else: lines.paste(0, mask=m)
    for _ in range(int(r.integers(0, 6))):  # mái tóc, vải: nhiều sợi màu gần nhau, sáng tối xen kẽ
        P = curve(r, N, 1); w = S * (.8 + 6 * r.random() ** 1.5); a = color(r); wide = N * (.02 + .12 * r.random())
        ov = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ov)
        for _ in range(int(r.integers(6, 45))): stroke(d, P + r.normal(0, wide, 2) + np.linspace(0, 1, 28)[:, None] * r.normal(0, wide, 2), w * (.3 + 1.2 * r.random()), tuple(int(v) for v in np.clip(a * (.45 + .8 * r.random()) + (.25 * r.random() if r.random() < .3 else 0), 0, 1) * 255))
        img = np.asarray(ov, np.float32) / 255
    d = ImageDraw.Draw(lines)
    for _ in range(int(r.integers(0, 5))):  # lọn tóc: nhiều nét gần song song
        P = curve(r, N); w = S * (.7 + 2.5 * r.random())
        for _ in range(int(r.integers(3, 16))): stroke(d, P + r.normal(0, N * .03, 2) + np.linspace(0, 1, 28)[:, None] * r.normal(0, N * .05, 2), w * (.6 + .8 * r.random()), 255)
    for _ in range(int(r.integers(1, 5)) if r.random() < .7 else 0):  # gạch bóng vẽ tay, một hoặc hai chiều: là nét của tác giả, phải giữ
        P = blob(r, N); m = Image.new('L', (N, N), 0); ImageDraw.Draw(m).polygon([tuple(p) for p in P], fill=255); t = Image.new('L', (N, N), 0); g = ImageDraw.Draw(t); c = P.mean(0); R = np.abs(P - c).max() * 1.5
        a0, gap, w = r.random() * 3.1416, S * (3.9 + 9.5 * r.random() ** 1.5), S * (.7 + 1.3 * r.random())
        for a in ((a0, a0 + 1.5708 + r.normal(0, .25)) if r.random() < .6 else (a0,)):
            u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); s, bend, fan = -R, r.normal(0, .06) * R, r.normal(0, .12)
            while s < R:
                k = np.linspace(-1, 1, 14)[:, None]; stroke(g, c + u * R * k * (1 - .25 * r.random()) + v * (s * (1 + fan * k) + bend * k * k) + r.normal(0, gap * .06, 2), w * (.75 + .5 * r.random()) * 1.3, 255); s += gap * (.8 + .4 * r.random())
        lines.paste(255, mask=Image.fromarray(np.minimum(np.asarray(t), np.asarray(m))))
    for _ in range(int(r.integers(0, 12))): stroke(d, curve(r, N, .3), S * (.7 + 4 * r.random() ** 2), 255)
    img = img * (1 - np.asarray(lines, np.float32)[..., None] / 255 * (1 - (0 if r.random() < .8 else color(r) * .35)))
    top = Image.new('L', (N, N), 0); d = ImageDraw.Draw(top)
    if r.random() < .45:
        for _ in range(int(r.integers(1, 5))):
            s = ' '.join(r.choice(WORDS, int(r.integers(1, 4)))); n_ = int(r.integers(max(1, len(FONTS)))); z = int(S * (9 + 30 * r.random() ** 2)); f = ImageFont.truetype(FONTS[n_], z) if FONTS else ImageFont.load_default(z); p = tuple(r.random(2) * N * .8); b = d.textbbox(p, s, font=f)
            if r.random() < .6: q = S * 8; ov = Image.new('L', (N, N), 0); ImageDraw.Draw(ov).ellipse((b[0] - q * 2, b[1] - q, b[2] + q * 2, b[3] + q), fill=255); O = np.asarray(ov, np.float32)[..., None] / 255; img = img * (1 - O) + O; lines = Image.fromarray(np.maximum(np.asarray(lines), np.asarray(ov))); inv = 0
            else: inv = int(r.random() < .4)
            t = Image.new('L', (N, N), 0); ImageDraw.Draw(t).text(p, s, font=f, fill=255); T = np.asarray(t, np.float32)[..., None] / 255; img = img * (1 - T) + inv * T; lines = Image.fromarray(np.maximum(np.asarray(lines), np.asarray(t)))
    for _ in range(int(r.integers(0, 4))):  # nét trắng: ruy băng, tia sáng
        t = Image.new('L', (N, N), 0); stroke(ImageDraw.Draw(t), curve(r, N, .4), S * (1 + 7 * r.random()), 255); T = np.asarray(t, np.float32)[..., None] / 255; img = img * (1 - T) + (1 - .1 * r.random()) * T; lines = Image.fromarray(np.maximum(np.asarray(lines), np.asarray(t)))
    if r.random() < .4:  # tàn lửa, sao, đốm sáng nhỏ có hoặc không có quầng
        t = Image.new('L', (N, N), 0); d = ImageDraw.Draw(t); c = np.clip(color(r) * .4 + .6, 0, 1)
        for _ in range(int(r.integers(4, 60))): p, q = r.random(2) * N, S * (.4 + 2.4 * r.random() ** 2.5); d.ellipse((*(p - q), *(p + q)), fill=int(120 + 135 * r.random()))
        T = np.asarray(t, np.float32) / 255
        if r.random() < .5: T = np.maximum(T, np.clip(np.asarray(t.filter(ImageFilter.GaussianBlur(S * (2 + 5 * r.random()))), np.float32) / 255 * 3, 0, .6))
        img = img * (1 - T[..., None]) + c * T[..., None]
    if raw: return (np.concatenate([np.clip(img, 0, 1), np.asarray(lines, np.float32)[..., None] / 255], 2) * 255 + .5).astype(np.uint8)
    down = lambda a: a.reshape(n, S, n, S, -1).mean((1, 3))
    return (np.concatenate([down(np.clip(img, 0, 1)), down(np.asarray(lines, np.float32)[..., None] / 255)], 2) * 255 + .5).astype(np.uint8)

def real(folder, side, count, seed=1):
    """Cắt mảng vuông từ tranh thật trong thư mục, bỏ mảng gần như trắng trơn. Kênh thứ tư là nét mực: chỗ tối hẳn hơn xung quanh."""
    files = sorted(p for p in Path(folder).rglob('*') if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp') and '.git' not in p.parts); r = np.random.default_rng(seed); out, ims = [], []
    for p in files:
        im = Image.open(p).convert('RGBA'); w = Image.new('RGBA', im.size, 'white'); w.alpha_composite(im); im = w.convert('RGB')
        if min(im.size) >= side: ims.append(im)
    if not ims: raise SystemExit(f'Không có tranh nào đủ {side} px trong {folder}')
    for t in range(count * 20):
        if len(out) == count: break
        im = ims[t % len(ims)]; k = max(side / min(im.size), .7 + .3 * r.random()); im = im.resize((max(side, round(im.width * k)), max(side, round(im.height * k))), Image.LANCZOS) if k < .98 else im
        x, y = int(r.integers(im.width - side + 1)), int(r.integers(im.height - side + 1)); im = im.crop((x, y, x + side, y + side)); a = np.asarray(im); g = a.mean(2)
        if (g > 250).mean() > .3 or g.std() < 8: continue
        b = np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(6)), np.float32); L = np.clip((b - g - 14) * 5, 0, 255) * (g < 130); out.append(np.concatenate([a, L.astype(np.uint8)[..., None]], 2))
    return out

def bayer(k):
    m = np.zeros((1, 1))
    for _ in range(k): m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return torch.tensor((m + .5) / m.size, dtype=torch.float32)

def rank(s):
    """Kéo giá trị về phân bố đều 0..1 để tỉ lệ chấm đúng bằng sắc độ"""
    q = torch.quantile(s.flatten()[::max(1, s.numel() // 4000)], torch.linspace(0, 1, 65)); i = torch.bucketize(s.contiguous(), q[1:-1].contiguous()); return ((i + ((s - q[i]) / (q[i + 1] - q[i] + 1e-6)).clamp(0, 1)) / 64).clamp(.004, .996)

def field(h, w, n=4): return F.interpolate(torch.rand(1, 1, n, n, generator=GEN), (h, w), mode='bicubic')[0, 0].clamp(0, 1)

def threshold(g, h, w, U):
    """Ma trận ngưỡng phân bố đều 0..1: chấm tròn nghiêng, kẻ sọc, Bayer hoặc chấm rải ngẫu nhiên"""
    if U() < .24:  # rải không theo lưới (khuếch tán sai số, nhiễu xanh): chấm rời, cách nhau đều đều nhưng lộn xộn
        n = torch.rand(1, h, w, generator=GEN).expand(3, h, w); a = .3 + .5 * U() ** 2; n = blur(n, a) if U() < .4 else n; return rank((n - blur(n, .7 + 1.1 * U()))[0])
    k = U()
    if k < .16:
        m = bayer(1 + int(U() * 3)); z = 1 + int(U() ** 2 * 3); m = m.repeat_interleave(z, 0).repeat_interleave(z, 1); return m.repeat(h // m.shape[0] + 1, w // m.shape[1] + 1)[:h, :w]
    # Chấm nhỏ và cứng khó nhất: lấy mẫu thô sinh thêm vân ca-rô, nên cho gặp nhiều
    p = 2.4 + 2.2 * U() if FINE and U() < .6 else 2.4 + 8.6 * U() ** 1.8; a = math.pi / 4 if U() < .5 else U() * math.pi
    if FINE and U() < .5: # chu kỳ gần khớp lưới điểm ảnh thì ca-rô giả to và rõ nhất
        q, a = ((2.8284, math.pi / 4), (4.2426, math.pi / 4), (3, 0), (4, 0), (5, 0))[int(U() ** 1.6 * 5)]; p = q * (1 + .16 * (U() - .5)); a += .04 * (U() - .5)
    y, x = torch.meshgrid(torch.arange(h) + U() * 9, torch.arange(w) + U() * 9, indexing='ij')
    u, v = (x * math.cos(a) + y * math.sin(a)) * 2 * math.pi / p, (-x * math.sin(a) + y * math.cos(a)) * 2 * math.pi / p
    if k > .95: u = u * max(1, p / 3.6) # sọc in máy chỉ gặp loại dày; sọc thưa coi là nét vẽ
    if k > .95: return rank(torch.cos(u))
    if U() < .3:   # hai lớp chấm chồng lệch pha thì triệt tiêu nhau từng chỗ, có chỗ chỉ còn sọc chéo mảnh; lưới thưa thì đừng để thành sọc hẳn, kẻo lẫn với gạch vẽ tay
        a, b = (q + (1 - q) * field(h, w) for q in [0 if p < 3.6 else .5] * 2); return rank((a * torch.cos(u) + b * torch.cos(v)) / (a * a + b * b + 1e-4).sqrt())
    return rank((torch.cos(u) + torch.cos(v)) / 2)

def smoke(I, L, n, s, U):
    """Đổi nền tranh thành khói, mây mềm có chỗ rất sáng chỗ rất tối, giữ nét vẽ. s: cỡ một điểm ảnh đầu vào. Chấm nhạt trên nền này dễ bị tưởng là vân khói."""
    t, w, c = torch.zeros(n, n), 1., n; cell = s * (2.5 + 6 * U()); keep = .5 + .35 * U()
    while c > cell: g = math.ceil(n / c) + 2; t = t + w * F.interpolate(torch.rand(1, 1, g, g, generator=GEN), (n, n), mode='bicubic')[0, 0]; w *= keep; c /= 2
    a, b = t.min(), t.max(); t = (((t - a) / (b - a + 1e-6) - .5) * (.9 + 1.9 * U()) + .3 + .4 * U()).clamp(0, 1); t = t * t * (3 - 2 * t) if U() < .4 else t
    p = torch.rand(3, 3, generator=GEN); lo, hi = p[0] * .45, 1 - p[1] * .5; mid = lo + (hi - lo) * (.2 + .6 * p[2]); lo, mid, hi = (v[:, None, None] for v in (lo, mid, hi))
    return (lo + (mid - lo) * (2 * t).clamp(max=1) + (hi - mid) * (2 * t - 1).clamp(min=0)) * (1 - L) + I * L

def billow(n, s, U):
    """Khói, mây cuộn nhiều tầng, 0..1: cuộn to có mép mềm, bên trong sần tới cỡ vài điểm ảnh. s: cỡ một điểm ảnh đầu vào"""
    r = lambda c: F.interpolate(torch.rand(1, 1, math.ceil(n / c) + 3, math.ceil(n / c) + 3, generator=GEN), scale_factor=float(c), mode='bicubic', recompute_scale_factor=False)[0, 0][int(c * U()):, int(c * U()):][:n, :n]
    c = s * (14 + 40 * U()); end = s * (1.2 + 2.5 * U()); keep = .5 + .22 * U(); puff = .55 * U() ** 1.5; t, w, tot = torch.zeros(n, n), 1., 0.
    while c > end: v = r(max(2, round(c))); t = t + w * (puff * (1 - (2 * v - 1).abs() * 1.4) + (1 - puff) * v); tot += w; w *= keep; c /= 1.9
    amp = s * 3.5 * U() ** 2; g = torch.linspace(-1, 1, n); y, x = torch.meshgrid(g, g, indexing='ij'); q = s * (10 + 20 * U()); dx, dy = (r(round(q)) - .5) * amp * 4 / n, (r(round(q)) - .5) * amp * 4 / n   # bẻ cong cho có cuộn
    t = F.grid_sample(t[None, None], torch.stack([x + dx, y + dy], -1)[None], mode='bilinear', padding_mode='reflection', align_corners=True)[0, 0]
    a, b = torch.quantile(t.flatten()[::7], torch.tensor([.02, .98])); return ((t - a) / (b - a + 1e-6)).clamp(0, 1)

def fume(n, s, U):
    """Tranh toàn khói lửa: nền tối chuyển dần sang khói sáng, cùng một gam màu, có thể có đốm lửa"""
    t = billow(n, s, U); a = U() * 2 * math.pi; g = torch.linspace(-1, 1, n); y, x = torch.meshgrid(g, g, indexing='ij'); t = (t * (.35 + .5 * U()) + (x * math.cos(a) + y * math.sin(a)) * .45 * U() + .1 + .35 * U()).clamp(0, 1); t = t * t * (3 - 2 * t) if U() < .4 else t
    p = torch.rand(3, 3, generator=GEN); hi = 1 - p[1] * (.12 + .4 * U()); mid = hi * (.35 + .35 * p[2]) if U() < .7 else p[2] * .8; lo = mid * (.45 * p[0]) if U() < .7 else p[0] * .3
    lo, mid, hi = (v[:, None, None] for v in (lo, mid, hi)); O = lo + (mid - lo) * (2 * t).clamp(max=1) + (hi - mid) * (2 * t - 1).clamp(min=0)
    if U() < .35:
        yy, xx = torch.meshgrid(torch.arange(n), torch.arange(n), indexing='ij')
        for _ in range(1 + int(U() * 5)):
            d = ((yy - U() * n) ** 2 + (xx - U() * n) ** 2).sqrt() / s; q = .5 + 1.4 * U(); k = ((q - d) * 1.5 + .5).clamp(0, 1) + .35 * torch.exp(-(d / (q * 2.5)) ** 2); O = O + (hi * .5 + .5 - O) * k.clamp(0, 1) * (.5 + .5 * U())
    return O.clamp(0, 1)

def mist(I, U):
    """Chấm li ti phủ trên khói: chu kỳ 2,5 tới 4 điểm ảnh, gần 45 độ, lấy mẫu thô, đậm nhạt theo từng vùng"""
    _, h, w = I.shape; p = 2.45 + 1.4 * U() ** 1.5; a = math.pi / 4 + (.05 if U() < .75 else .8) * (U() - .5); y, x = torch.meshgrid(torch.arange(h) + U() * 9, torch.arange(w) + U() * 9, indexing='ij'); j = [1 + .02 * (U() - .5) for _ in range(2)]
    u, v = (x * math.cos(a) + y * math.sin(a)) * 2 * math.pi / p * j[0], (-x * math.sin(a) + y * math.cos(a)) * 2 * math.pi / p * j[1]
    q, r = (field(h, w), field(h, w)) if U() < .4 else (torch.ones(h, w), torch.ones(h, w)); T = rank((q * torch.cos(u) + r * torch.cos(v)) / (q * q + r * r + 1e-4).sqrt()); soft = 60 if U() < .6 else 2.5 + 8 * U()
    dark = 1 - I.amax(0); t = (dark * (.4 + .6 * U()) + (.35 * U()) * field(h, w)).clamp(0, .8); t = torch.minimum(t, dark * .97); k = U()
    if k < .5: base = (I / (1 - t)).clamp(0, 1); D = ((t - T) * soft + .5).clamp(0, 1); O = base * (1 - D)                    # mực đen
    else: d = (.05 + .4 * U()) * (field(h, w) if U() < .6 else 1); t = .25 + .5 * U(); D = ((t - T) * soft + .5).clamp(0, 1); d = torch.minimum(d * torch.ones(h, w), torch.minimum(I / (1 - t), (1 - I) / t).amin(0)); O = I + d * t - d * D
    if U() < .5: O = I + (O - I) * (.15 + .85 * field(h, w))
    return O.clamp(0, 1)

def screen(I, L, U, faint=False):
    """I: 3xHxW sạch, L: mặt nạ nét. Trả (ảnh đã phủ chấm, có phải đen trắng không); trung bình vùng vẫn bằng I."""
    _, h, w = I.shape; soft = 60 if U() < (.7 if FINE else .5) else 3 + 9 * U()
    dot = lambda t: ((t - threshold(None, h, w, U)) * soft + .5).clamp(0, 1) * (t > .02) + 0
    k = U()
    if k < .6:      # chấm mực đen phủ trên màu, kiểu tô màu lên manga
        ink = torch.zeros(3, 1, 1) if U() < .7 else (I.mean((1, 2)) * .5 * U())[:, None, None]
        room = (1 - ((I - ink) / (1 - ink)).amax(0)).clamp(0, 1); amt = (.35 + .65 * U()) * torch.ones(h, w)
        if U() < .5: amt = (amt * (.3 + F.interpolate(torch.rand(1, 1, 3, 3, generator=GEN), (h, w), mode='bicubic')[0, 0])).clamp(0, 1)
        t = (room * amt).clamp(0, .97); base = ((I - ink * t) / (1 - t)).clamp(0, 1); D = dot(t); O = base * (1 - D) + ink * D
    elif k < .8:    # hai tông gần nhau đan nhau
        t = .2 + .6 * U(); amp = .15 + .6 * U(); room = torch.minimum(I / (1 - t), (1 - I) / t).amin(0) if U() < .5 else torch.full((h, w), amp)
        d = room.clamp(max=amp); D = dot(torch.full((h, w), t)); O = (I + d * t - d * D).clamp(0, 1)
    elif k < .92:   # in bốn màu: mỗi kênh một lưới
        O = torch.stack([1 - dot(1 - c) for c in I])
    else:           # đen trắng
        g = I.mean(0); return (1 - dot(1 - g)).expand(3, h, w), True
    if faint: O = I + (O - I) * (.06 + .5 * U() ** 1.5)
    elif U() < .2: O = I + (O - I) * (.2 + .6 * U())   # chấm nhạt, gần tiệp màu nền
    elif U() < .25: O = I + (O - I) * (.1 + .9 * field(h, w))   # chỗ đậm chỗ nhạt, như khói, mây in chồng nhiều lớp
    if U() < .6: M = (L * 1.5).clamp(0, 1); O = O * (1 - M) + I * M     # nét vẽ đè lên trên chấm
    if U() < .45:   # chỉ một phần tranh có chấm
        z = F.interpolate(torch.rand(1, 1, 4, 4, generator=GEN), (h, w), mode='bicubic')[0, 0]; M = (z > .35 + .3 * U()).float(); O = O * M + I * (1 - M)
    return O, False

def blur(x, s):
    k = max(1, math.ceil(3 * s)); g = torch.exp(-torch.arange(-k, k + 1) ** 2 / (2 * s * s)); g = g / g.sum(); x = F.pad(x[None], (k,) * 4, mode='reflect')
    return F.conv2d(F.conv2d(x, g.view(1, 1, 1, -1).expand(3, 1, 1, -1), groups=3), g.view(1, 1, -1, 1).expand(3, 1, -1, 1), groups=3)[0]

def jpeg(x, q): return decode_jpeg(encode_jpeg((x.clamp(0, 1) * 255 + .5).byte().contiguous(), int(q))).float() / 255

def spoil(hi, line, s, U):
    """Làm hỏng ảnh to như ngoài đời để tạo đầu vào nhỏ hơn s lần. Trả (đầu vào, ảnh nhỏ sạch, ảnh to đích)."""
    h = hi.shape[-1] // s
    if U() < FUME:   # bài khói riêng: ít hoặc không có nét, chấm li ti. Thiếu bài này thì AI vẽ khói thành mảng mép cứng kèm vệt chéo
        n = hi.shape[-1]; O = fume(n, s, U); m = line if U() < .35 else line * 0; hi = O * (1 - m) + hi * m; lo = F.avg_pool2d(hi, s); L = F.avg_pool2d(m, s)
        y, x = int(U() * s), int(U() * s); O = lo if U() < .7 else hi[:, y::s, x::s]; O = mist(O, U) if U() < .88 else O; M = (L * 1.5).clamp(0, 1) if U() < .6 else 0; O = O * (1 - M) + lo * M
        if U() < .3: O = jpeg(O, 60 + 38 * U())
        return (O.clamp(0, 1) * 255).round() / 255, lo, hi
    fog = U() < .15; hi = smoke(hi, line, hi.shape[-1], s, U) if fog else hi; lo = F.avg_pool2d(hi, s); L = F.avg_pool2d(line, s); k = U(); src = blur(hi, s * (.2 + .55 * U())) if U() < .25 else hi
    if k < .3: y, x = int(U() * s), int(U() * s); O = src[:, y::s, x::s]                                    # răng cưa
    elif k < .55: O = F.avg_pool2d(src, s)
    else: O = F.interpolate(src[None], (h, h), mode='bicubic' if k < .85 else 'bilinear', antialias=True)[0].clamp(0, 1)
    if not fog and U() < .25: return (O * 255).round() / 255, lo, hi                                                     # ảnh vốn sạch thì đừng phá
    if U() < (.85 if fog else .5):
        O, gray = screen(O, L[0], U, fog and U() < .75)
        if gray: hi, lo = hi.mean(0).expand_as(hi), lo.mean(0).expand_as(lo)
    if U() < .2: O = blur(O, .3 + .7 * U())
    if U() < .15: O = (O + (.4 + 1.2 * U()) * (O - blur(O, .8 + U()))).clamp(0, 1)                           # làm nét quá tay, sinh viền trắng
    if U() < .2: O = O + torch.randn(3 if U() < .5 else 1, h, h, generator=GEN) * (.008 + .05 * U() ** 2)    # hạt nhiễu màu hoặc xám
    if U() < .05: n = 3 + int(U() * 12); O = ((O.clamp(0, 1) * n + bayer(2).repeat(h // 4 + 1, h // 4 + 1)[:h, :h]).floor() / n)   # ảnh ít màu kiểu GIF
    if U() < .5:
        O = jpeg(O, 35 + 63 * U() ** .7)
        if U() < .3: d = int(U() * 7) + 1; O = jpeg(O.roll((d, d), (1, 2)), 50 + 45 * U()).roll((-d, -d), (1, 2))   # nén hai lần, lệch ô
    return (O.clamp(0, 1) * 255).round() / 255, lo, hi

GEN, FINE, FUME = torch.Generator(), False, .35
