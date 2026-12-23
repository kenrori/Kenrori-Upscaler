"""AI gộp: xóa chấm và phóng 4 lần trong một lượt. Khởi đầu từ dots.pt và Real-ESRGAN anime_6B (BSD-3-Clause, xinntao).

    python train/merge.py <thư mục làm việc> [giây] [số tranh] [--anh <thư mục ảnh bạn có quyền dùng>]

Thư mục làm việc cần có dots.pt và RealESRGAN_x4plus_anime_6B.pth (bản phát hành v0.2.2.4 của xinntao/Real-ESRGAN).
Có card đồ họa NVIDIA thì tự dùng. merge.pt được ghi đều đặn, chạy lại lệnh là học tiếp.

Ba nguồn dạy: bản gốc sắc nét của tranh tự vẽ, màu của ảnh gốc, và Real-ESRGAN nhìn ảnh SẠCH (AI này phải nhìn ảnh có chấm).
"""
import math, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from PIL import Image
from torchvision.io import decode_jpeg, encode_jpeg
sys.path.insert(0, str(Path(__file__).parent))
import data
from dots import Dots

class Dense(nn.Module):
    def __init__(s, n=64, g=32):
        super().__init__()
        for i in range(5): setattr(s, f'conv{i + 1}', nn.Conv2d(n + i * g, g if i < 4 else n, 3, 1, 1))
    def forward(s, x):
        k = [x]
        for i in range(4): k.append(F.leaky_relu(getattr(s, f'conv{i + 1}')(torch.cat(k, 1)), .2))
        return x + .2 * s.conv5(torch.cat(k, 1))
class RRDB(nn.Module):
    def __init__(s): super().__init__(); s.rdb1, s.rdb2, s.rdb3 = Dense(), Dense(), Dense()
    def forward(s, x): return x + .2 * s.rdb3(s.rdb2(s.rdb1(x)))
class Up(nn.Module):
    """RRDBNet 6 khối, đúng tên tầng của Real-ESRGAN để nạp được trọng số"""
    def __init__(s):
        super().__init__(); c = lambda a, b: nn.Conv2d(a, b, 3, 1, 1); s.conv_first = c(3, 64); s.body = nn.Sequential(*[RRDB() for _ in range(6)])
        s.conv_body, s.conv_up1, s.conv_up2, s.conv_hr, s.conv_last = c(64, 64), c(64, 64), c(64, 64), c(64, 64), c(64, 3)
    def forward(s, x):
        a = s.conv_first(x); a = a + s.conv_body(s.body(a)); f = lambda v: F.leaky_relu(v, .2)
        a = f(s.conv_up1(F.interpolate(a, scale_factor=2))); a = f(s.conv_up2(F.interpolate(a, scale_factor=2))); return s.conv_last(f(s.conv_hr(a)))
class Merge(nn.Module):
    def __init__(s): super().__init__(); s.dots, s.up = Dots(), Up()
    def forward(s, x): y = s.dots(x); return s.up(y), y

def make(seed): a = data.clean(seed, 160, raw=True, S=8); return ((a.reshape(640, 2, 640, 2, 4).astype(np.uint16).sum((1, 3)) + 2) // 4).astype(np.uint8)
def photo(path):
    im = Image.open(path).convert('RGB'); k = max(1, 640 / min(im.size)); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS) if k > 1 else im
    x, y = (im.width - 640) // 2, (im.height - 640) // 2; a = np.asarray(im.crop((x, y, x + 640, y + 640))); return np.concatenate([a, np.zeros_like(a[..., :1])], 2)

def batch(pool, r, n, size):
    data.GEN.manual_seed(int(r.integers(2 ** 31))); U = r.random; X, C, Y = [], [], []
    for _ in range(n):
        a = pool[int(r.integers(len(pool)))]; z = 4 * size; y, x = r.integers(0, (a.shape[0] - z) // 4 + 1, 2) * 4; a = np.rot90(a[y:y + z, x:x + z], int(r.integers(4)))
        if U() < .5: a = a[:, ::-1]
        t = torch.from_numpy(a.copy()).permute(2, 0, 1).float() / 255; t = torch.cat([t[:3][torch.from_numpy(r.permutation(3))], t[3:]]); fine = F.avg_pool2d(t, 4); q = [int(U() * 4) for _ in 'ab']
        src = t[:, q[0]::4, q[1]::4] if U() < .3 else fine; O, gray = (src[:3], False) if U() < .35 else data.screen(src[:3], src[3], U)
        hi, lo = t[:3], fine[:3]
        if gray: hi, lo = hi.mean(0).expand_as(hi), lo.mean(0).expand_as(lo)
        if U() < .4: O = decode_jpeg(encode_jpeg((O.clamp(0, 1) * 255 + .5).byte().contiguous(), int(r.integers(55, 98)))).float() / 255
        X.append((O.clamp(0, 1) * 255).round() / 255); C.append(lo); Y.append(hi)
    return torch.stack(X), torch.stack(C), torch.stack(Y)

edge = lambda d: (d[..., 1:] - d[..., :-1]).abs().mean() + (d[..., 1:, :] - d[..., :-1, :]).abs().mean()
def loss_fn(p, mid, lo, hi, teach):
    d = p - hi; l = d.abs().mean() + edge(d) + (F.avg_pool2d(p, 4) - lo).abs().mean() + .5 * F.avg_pool2d(mid - lo, 12).abs().mean() + .25 * (mid - lo).abs().mean()
    if teach is not None: h = lambda v: v - F.interpolate(F.avg_pool2d(v, 4), scale_factor=4, mode='bilinear'); l = l + .3 * (h(p) - h(teach)).abs().mean()  # chỉ học nét của thầy, không học màu
    return l

def main():
    args = sys.argv[1:]; extra = args[args.index('--anh') + 1] if '--anh' in args else None
    if extra: i = args.index('--anh'); del args[i:i + 2]
    work, secs, count = Path(args[0]), float(args[1]) if len(args) > 1 else 3600, int(args[2]) if len(args) > 2 else 600
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'; n, size, lr = (16, 64, 2e-4) if dev == 'cuda' else (3, 48, 1e-4); f = work / f'gop{count}.npy'
    if not f.exists():
        with ProcessPoolExecutor() as ex: np.save(f, np.stack(list(ex.map(make, range(5 * 10 ** 6, 5 * 10 ** 6 + count), chunksize=4))))
    pool = np.load(f, mmap_mode='r')
    if extra: pool = [*pool, *(photo(p) for p in sorted(Path(extra).rglob('*')) if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'))]
    get = lambda p: torch.load(work / p, map_location='cpu', weights_only=True); esr = get('RealESRGAN_x4plus_anime_6B.pth')['params_ema']; net, teacher = Merge(), Up(); teacher.load_state_dict(esr); at = 0
    if (work / 'merge.pt').exists(): st = get('merge.pt'); net.load_state_dict(st['net']); at = st['step']; print('học tiếp từ bước', at)
    else: net.dots.load_state_dict(get('dots.pt')); net.up.load_state_dict(esr)
    net, teacher = net.to(dev, memory_format=torch.channels_last), teacher.to(dev, memory_format=torch.channels_last).eval().requires_grad_(False)
    opt = torch.optim.AdamW(net.parameters(), lr, betas=(.9, .99), weight_decay=0); ema = {k: v.clone() for k, v in net.state_dict().items()}; amp = lambda: torch.autocast(dev, torch.bfloat16, enabled=dev == 'cuda')
    print(dev, 'tham số', sum(p.numel() for p in net.parameters()), flush=True); t0 = time.time(); i = 0; avg = 0.
    def save(): torch.save({'net': ema, 'step': at + i}, work / 'merge.tmp'); (work / 'merge.tmp').replace(work / 'merge.pt')
    while (u := (time.time() - t0) / secs) < 1:
        for g in opt.param_groups: g['lr'] = lr * min(1, (i + 1) / 100) * (.05 + .95 * (.5 + .5 * math.cos(math.pi * u)))
        x, lo, hi = (v.to(dev, memory_format=torch.channels_last) for v in batch(pool, np.random.default_rng(7 * 10 ** 6 + at + i), n, size))
        with amp():
            with torch.no_grad(): teach = teacher(lo)
            p, mid = net(x)
        l = loss_fn(p.float(), mid.float(), lo, hi, teach.float()); opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(), .5); opt.step(); i += 1; avg += l.item(); b = min(.998, i / (i + 20))
        for k, v in net.state_dict().items(): ema[k].lerp_(v, 1 - b)
        if i % 50 == 0: print(at + i, round(avg / 50, 5), int(time.time() - t0), 's', flush=True); avg = 0.
        if i % 200 == 0: save()
    save(); print('xong', at + i, 'bước')

if __name__ == '__main__': main()
