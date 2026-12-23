"""Huấn luyện AI xóa chấm: python train/dots.py <thư mục làm việc> [giây] [số tranh]. Chạy bằng CPU được.
Có sẵn start.pt trong thư mục làm việc thì học tiếp từ đó. Thêm --fine để luyện kỹ chấm nhỏ bằng mảng ảnh lớn hơn."""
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

def batch(pool, r, n, size):
    data.GEN.manual_seed(int(r.integers(2 ** 31))); U = r.random; X, Y = [], []
    for _ in range(n):
        a = pool[int(r.integers(len(pool)))]; y, x = r.integers(0, a.shape[0] - size + 1, 2); a = np.rot90(a[y:y + size, x:x + size], int(r.integers(4)))
        if U() < .5: a = a[:, ::-1]
        t = torch.from_numpy(a.copy()).permute(2, 0, 1).float() / 255; I, L = t[:3][torch.from_numpy(r.permutation(3))], t[3]; k = U()
        O, G = (I, I) if k < .18 else data.screen(I, L, U)
        if U() < .3: s = .3 + .5 * U(); g = torch.exp(-torch.arange(-2, 3) ** 2 / (2 * s * s)); g = (g[:, None] * g / g.sum() ** 2).expand(3, 1, 5, 5); O = F.conv2d(F.pad(O[None], (2,) * 4, mode='replicate'), g, groups=3)[0]
        if U() < .4: O = decode_jpeg(encode_jpeg((O.clamp(0, 1) * 255 + .5).byte().contiguous(), int(r.integers(65, 98)))).float() / 255
        X.append((O.clamp(0, 1) * 255).round() / 255); Y.append(G)
    return torch.stack(X), torch.stack(Y)

def loss_fn(p, y):
    d = p - y; low = F.avg_pool2d(d, 4)
    return (d * d + 1e-6).sqrt().mean() + .5 * low.abs().mean() + .5 * ((d[..., 1:] - d[..., :-1]).abs().mean() + (d[..., 1:, :] - d[..., :-1, :]).abs().mean())

def main():
    data.FINE = '--fine' in sys.argv and not sys.argv.remove('--fine'); n, size, lr, seed = (6, 192, 5e-4, 3) if data.FINE else (12, 128, 1e-3, 2)
    work, secs, count = Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 3000, int(sys.argv[3]) if len(sys.argv) > 3 else 1600
    work.mkdir(exist_ok=True); f = work / f'tranh{count}.npy'
    if not f.exists():
        with ProcessPoolExecutor() as ex: np.save(f, np.stack(list(ex.map(data.clean, range(count), chunksize=8))))
    pool = np.load(f, mmap_mode='r'); torch.manual_seed(1); net = Dots()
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
