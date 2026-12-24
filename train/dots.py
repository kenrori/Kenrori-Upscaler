"""Huấn luyện AI xóa chấm: python train/dots.py <thư mục làm việc> [giây] [số tranh]. Chạy bằng CPU được.
Có sẵn start.pt trong thư mục làm việc thì học tiếp từ đó. Thêm --fine để luyện kỹ chấm nhỏ bằng mảng ảnh lớn hơn,
--anh <thư mục> để học thêm từ tranh thật mà bạn có quyền dùng."""
import math, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, torch
import torch.nn as nn, torch.nn.functional as F
from torchvision.io import decode_jpeg, encode_jpeg
sys.path.insert(0, str(Path(__file__).parent))
import data

class Block(nn.Module):
    def __init__(s, c): super().__init__(); s.a, s.b = nn.Conv2d(c, c, 3, 1, 1), nn.Conv2d(c, c, 3, 1, 1)
    def forward(s, x): return x + s.b(F.relu(s.a(x)))

class Dots(nn.Module):
    """U-Net nhỏ, vào ra cùng cỡ, cạnh phải chia hết cho 16"""
    def __init__(s, c=(48, 80, 112, 144)):
        super().__init__(); s.i = nn.Conv2d(12, c[0], 3, 1, 1)
        s.e = nn.ModuleList(Block(x) for x in c[:3]); s.d = nn.ModuleList(nn.Conv2d(a, b, 2, 2) for a, b in zip(c, c[1:])); s.m = nn.Sequential(Block(c[3]), Block(c[3]))
        s.u = nn.ModuleList(nn.Conv2d(b, a * 4, 1) for a, b in zip(c, c[1:])); s.f = nn.ModuleList(Block(x) for x in c[:3]); s.z = Block(c[0]); s.o = nn.Conv2d(c[0], 12, 3, 1, 1); nn.init.zeros_(s.o.weight); nn.init.zeros_(s.o.bias)
    def forward(s, x):
        y = s.i(F.pixel_unshuffle(x, 2)); k = []
        for e, d in zip(s.e, s.d): y = e(y); k.append(y); y = F.relu(d(y))
        y = s.m(y)
        for i in (2, 1, 0): y = s.f[i](F.pixel_shuffle(s.u[i](y), 2) + k[i])
        return x + F.pixel_shuffle(s.o(s.z(y)), 2)

def make(seed): return data.clean(seed, raw=True)

def batch(pool, r, n, size):
    data.GEN.manual_seed(int(r.integers(2 ** 31))); U = r.random; X, Y = [], []
    for _ in range(n):
        a = pool[int(r.integers(len(pool)))]; y, x = r.integers(0, a.shape[0] - 2 * size + 1, 2); a = np.rot90(a[y:y + 2 * size, x:x + 2 * size], int(r.integers(4)))
        if U() < .5: a = a[:, ::-1]
        t = torch.from_numpy(a.copy()).permute(2, 0, 1).float() / 255; t = torch.cat([t[:3][torch.from_numpy(r.permutation(3))], t[3:]]); fog = U() < .15; t = torch.cat([data.smoke(t[:3], t[3:], 2 * size, 2, U), t[3:]]) if fog else t; drawn = U() < .15; t = torch.cat(data.hatch(t[:3], t[3:], 2 * size, 2, U)) if drawn else t; fine = F.avg_pool2d(t, 2); k = U()
        # Ảnh thật hay bị răng cưa: lấy mẫu thô làm đầu vào, đích vẫn là bản mượt
        raw = t[:, int(U() * 2)::2, int(U() * 2)::2] if U() < .4 and not drawn else fine; O, gray = (raw[:3], False) if k < .18 else data.screen(raw[:3], raw[3], U, fog and U() < .75, drawn); G = fine[:3].mean(0).expand(3, size, size) if gray else fine[:3]
        if U() < .3: s = .3 + .5 * U(); g = torch.exp(-torch.arange(-2, 3) ** 2 / (2 * s * s)); g = (g[:, None] * g / g.sum() ** 2).expand(3, 1, 5, 5); O = F.conv2d(F.pad(O[None], (2,) * 4, mode='replicate'), g, groups=3)[0]
        if U() < .4: O = decode_jpeg(encode_jpeg((O.clamp(0, 1) * 255 + .5).byte().contiguous(), int(r.integers(65, 98)))).float() / 255
        X.append((O.clamp(0, 1) * 255).round() / 255); Y.append(G)
    return torch.stack(X), torch.stack(Y)

def loss_fn(p, y):
    # beat: chênh sáng giữa hai chỗ cách nhau 12 điểm ảnh, bắt vân ca-rô rộng sinh ra khi lưới chấm gần khớp lưới điểm ảnh
    d = p - y; low = F.avg_pool2d(d, 4); wide = F.avg_pool2d(d, 12); b = F.avg_pool2d(d, 8, 4); beat = (b[..., 3:] - b[..., :-3]).abs().mean() + (b[..., 3:, :] - b[..., :-3, :]).abs().mean()
    return (d * d + 1e-6).sqrt().mean() + .5 * low.abs().mean() + wide.abs().mean() + beat + .5 * ((d[..., 1:] - d[..., :-1]).abs().mean() + (d[..., 1:, :] - d[..., :-1, :]).abs().mean())

def main():
    art = sys.argv.index('--anh') if '--anh' in sys.argv else 0; art = art and [sys.argv.pop(art), sys.argv.pop(art)][1]
    data.FINE = '--fine' in sys.argv and not sys.argv.remove('--fine'); n, size, lr, seed = (6, 192, 5e-4, 5) if data.FINE else (12, 128, 1e-3, 4)
    work, secs, count = Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 3000, int(sys.argv[3]) if len(sys.argv) > 3 else 900
    work.mkdir(exist_ok=True); f = work / f'tranh2x{count}.npy'
    if not f.exists():
        with ProcessPoolExecutor() as ex: np.save(f, np.stack(list(ex.map(make, range(count), chunksize=4))))
    pool = np.load(f, mmap_mode='r')
    if art: R = data.real(art, 768, 240); pool = [*pool, *(R * math.ceil(len(pool) * .8 / len(R)))]; print('mảng tranh thật', len(R), flush=True)  # khoảng 45% số mảng
    torch.manual_seed(1); net = Dots()
    if (work / 'start.pt').exists(): net.load_state_dict(torch.load(work / 'start.pt', weights_only=True))
    net = net.to(memory_format=torch.channels_last); opt = torch.optim.AdamW(net.parameters(), 1e-3, betas=(.9, .98), weight_decay=1e-4)
    print('tham số', sum(p.numel() for p in net.parameters()), flush=True); ema = {k: v.clone() for k, v in net.state_dict().items()}
    t0 = time.time(); i = 0; avg = 0; from concurrent.futures import ThreadPoolExecutor
    while (u := (time.time() - t0) / secs) < 1:
        for g in opt.param_groups: g['lr'] = lr * min(1, (i + 1) / 200) * (.02 + .98 * (.5 + .5 * math.cos(math.pi * u)))
        x, y = batch(pool, np.random.default_rng(seed * 10 ** 6 + i), n, size); l = loss_fn(net(x.to(memory_format=torch.channels_last)), y); opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); i += 1; avg += l.item()
        b = min(.998, i / (i + 20))
        for k, v in net.state_dict().items(): ema[k].lerp_(v, 1 - b)
        if i % 200 == 0: print(i, round(avg / 200, 5), int(time.time() - t0), 's', flush=True); avg = 0; torch.save(ema, work / 'dots.pt')
    torch.save(ema, work / 'dots.pt'); print('xong', i, 'bước')

if __name__ == '__main__': main()
