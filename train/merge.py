"""AI gộp: xóa chấm và phóng 4 lần trong một lượt. Khởi đầu từ dots.pt và Real-ESRGAN anime_6B (BSD-3-Clause, xinntao).

    python train/merge.py <thư mục làm việc> [giây] [số tranh] [--anh <thư mục ảnh bạn có quyền dùng>] [--kho <nơi để tranh tự vẽ>]

Thư mục làm việc cần có dots.pt và RealESRGAN_x4plus_anime_6B.pth (bản phát hành v0.2.2.4 của xinntao/Real-ESRGAN).
Có card đồ họa NVIDIA thì tự dùng. merge.pt được ghi đều đặn, chạy lại lệnh là học tiếp.

Cả hai giai đoạn so thêm đặc trưng VGG19 của torchvision; máy không tải được thì đặt sẵn vgg19.pth vào thư mục làm việc.
Thêm --sac để vào giai đoạn hai: học tiếp từ merge.pt với một AI giám khảo chê ảnh mềm, giả, ghi ra sac.pt,
không đụng merge.pt. Nặng, chỉ nên chạy bằng card đồ họa.

Đích học luôn là bản gốc to và sắc nét. Real-ESRGAN chỉ là điểm bắt đầu: chép theo ảnh nó phóng ra thì học luôn cả nét bịa và màu lệch.
"""
import math, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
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

class Judge(nn.Module):
    """Giám khảo dạng U-Net chấm từng điểm ảnh: thật hay do AI phóng ra"""
    def __init__(s, c=48):
        super().__init__(); n = nn.utils.parametrizations.spectral_norm; q = lambda a, b, k=3, t=1: n(nn.Conv2d(a, b, k, t, 1, bias=False))
        s.a = nn.Conv2d(3, c, 3, 1, 1); s.d = nn.ModuleList(q(c * 2 ** i, c * 2 ** (i + 1), 4, 2) for i in range(3)); s.u = nn.ModuleList(q(c * 2 ** (i + 1), c * 2 ** i) for i in (2, 1, 0)); s.z = nn.Sequential(q(c, c), nn.LeakyReLU(.2), nn.Conv2d(c, 1, 3, 1, 1))
    def forward(s, x):
        f = lambda v: F.leaky_relu(v, .2); y = f(s.a(x)); k = []
        for d in s.d: k.append(y); y = f(d(y))
        for u in s.u: y = f(u(F.interpolate(y, scale_factor=2, mode='bilinear'))) + k.pop()
        return s.z(y)

class Look(nn.Module):
    """So hai ảnh bằng đặc trưng VGG19 đã học ImageNet, gần với cách mắt nhìn hơn so từng điểm"""
    def __init__(s, f=None):
        super().__init__(); from torchvision.models import vgg19; v = vgg19(weights=None if f else 'DEFAULT').features[:27]
        if f: v.load_state_dict({k[9:]: t for k, t in torch.load(f, map_location='cpu', weights_only=True).items() if k.startswith('features.') and int(k.split('.')[1]) < 27})
        for m in v: m.inplace = False
        s.v = v.eval().requires_grad_(False); s.w = {2: .1, 7: .1, 16: 1., 25: 1.}; s.register_buffer('m', torch.tensor([.485, .456, .406]).view(1, 3, 1, 1)); s.register_buffer('d', torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))
    def forward(s, a, b):
        x = (torch.cat([a, b]) - s.m) / s.d; l = 0
        for i, m in enumerate(s.v):
            x = m(x)
            if i in s.w: p, q = x.chunk(2); l = l + s.w[i] * (p - q.detach()).abs().mean()
        return l

def make(seed): a = data.clean(seed, 160, raw=True, S=8); return ((a.reshape(640, 2, 640, 2, 4).astype(np.uint16).sum((1, 3)) + 2) // 4).astype(np.uint8)

def batch(pool, r, n, size):
    data.GEN.manual_seed(int(r.integers(2 ** 31))); out = []
    for _ in range(n):
        a = pool[int(r.integers(len(pool)))]; z = 4 * size; y, x = r.integers(0, a.shape[0] - z + 1, 2); a = np.rot90(a[y:y + z, x:x + z], int(r.integers(4)))
        if r.random() < .5: a = a[:, ::-1]
        t = torch.from_numpy(a.copy()).permute(2, 0, 1).float() / 255; out.append(data.spoil(t[:3][torch.from_numpy(r.permutation(3))] if r.random() < .6 else t[:3], t[3:], 4, r.random))
    return tuple(torch.stack(v) for v in zip(*out))

class Stream(torch.utils.data.IterableDataset):
    """Tạo bài học song song trên nhiều nhân CPU để card đồ họa khỏi chờ"""
    def __init__(s, pool, at, n, size): s.v = pool, at, n, size
    def __iter__(s):
        pool, at, n, size = s.v; w = torch.utils.data.get_worker_info(); k, m = (w.id, w.num_workers) if w else (0, 1); torch.set_num_threads(1) if w else None; i = at + k
        while True: yield batch(pool, np.random.default_rng(7 * 10 ** 6 + i), n, size); i += m

edge = lambda d: (d[..., 1:] - d[..., :-1]).abs().mean() + (d[..., 1:, :] - d[..., :-1, :]).abs().mean()
def loss_fn(p, mid, lo, hi):
    d = p - hi; return d.abs().mean() + edge(d) + (F.avg_pool2d(p, 4) - lo).abs().mean() + .5 * F.avg_pool2d(mid - lo, 12).abs().mean() + .25 * (mid - lo).abs().mean()

def main():
    args = sys.argv[1:]; sac = '--sac' in args and not args.remove('--sac'); extra = args[args.index('--anh') + 1] if '--anh' in args else None
    store = args[args.index('--kho') + 1] if '--kho' in args else None  # tranh tự vẽ nặng vài GB, để ở ổ nhanh trên máy, đừng để trên Drive
    for k in ('--anh', '--kho'):
        if k in args: i = args.index(k); del args[i:i + 2]
    work, secs, count = Path(args[0]), float(args[1]) if len(args) > 1 else 3600, int(args[2]) if len(args) > 2 else 600
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'; n, size, lr = (16, 64, 2e-4) if dev == 'cuda' else (3, 48, 1e-4); f = Path(store or work) / f'gop{count}.npy'
    if not f.exists():
        with ProcessPoolExecutor() as ex: np.save(f, np.stack(list(ex.map(make, range(5 * 10 ** 6, 5 * 10 ** 6 + count), chunksize=4))))
    pool = np.load(f, mmap_mode='r')
    if extra: R = data.real(extra, 640, 240); pool = [*pool, *(R * math.ceil(len(pool) / len(R)))]  # nửa tranh vẽ, nửa tranh thật
    get = lambda p: torch.load(work / p, map_location='cpu', weights_only=True); esr = get('RealESRGAN_x4plus_anime_6B.pth')['params_ema']; net = Merge(); at = 0
    out = 'sac.pt' if sac else 'merge.pt'; first = 'sac.pt' if sac and (work / 'sac.pt').exists() else 'merge.pt'
    if sac and not (work / first).exists(): raise SystemExit('Cần học xong giai đoạn một (merge.pt) trước')
    if (work / first).exists(): st = get(first); net.load_state_dict(st['net']); at = st['step']; print('học tiếp từ bước', at)
    else: net.dots.load_state_dict(get('dots.pt')); net.up.load_state_dict(esr)
    net = net.to(dev, memory_format=torch.channels_last)
    opt = torch.optim.AdamW(net.parameters(), lr, betas=(.9, .99), weight_decay=0); ema = {k: v.clone() for k, v in net.state_dict().items()}; half = dev == 'cuda' and torch.cuda.get_device_capability()[0] < 8  # card đời cũ như T4 không có bf16, phải dùng fp16 kèm nhân tỉ lệ
    amp = lambda: torch.autocast(dev, torch.float16 if half else torch.bfloat16, enabled=dev == 'cuda'); scale = torch.amp.GradScaler(dev, enabled=half)
    look = Look(work / 'vgg19.pth' if (work / 'vgg19.pth').exists() else None).to(dev)
    if sac:
        lr /= 2; judge = Judge(); judge.load_state_dict(st['judge']) if 'judge' in st else None; judge = judge.to(dev); od = torch.optim.AdamW(judge.parameters(), lr, betas=(.9, .99), weight_decay=0); bce = F.binary_cross_entropy_with_logits
    print(dev, 'tham số', sum(p.numel() for p in net.parameters()), flush=True); t0 = time.time(); i = 0; avg = 0.
    feed = iter(torch.utils.data.DataLoader(Stream(pool, at, n, size), None, num_workers=(os.cpu_count() or 2) if dev == 'cuda' else 0, pin_memory=dev == 'cuda'))
    def save(): torch.save({'net': ema, 'step': at + i, **({'judge': judge.state_dict()} if sac else {})}, work / 'luu.tmp'); (work / 'luu.tmp').replace(work / out)
    while (u := (time.time() - t0) / secs) < 1:
        for g in opt.param_groups: g['lr'] = lr * min(1, (i + 1) / 100) * (.05 + .95 * (.5 + .5 * math.cos(math.pi * u)))
        x, lo, hi = (v.to(dev, memory_format=torch.channels_last, non_blocking=True) for v in next(feed))
        with amp(): p, mid = net(x); v = look(p, hi)
        l = loss_fn(p.float(), mid.float(), lo, hi) + (.1 if sac else .04) * v.float()
        if sac:
            judge.requires_grad_(False)
            with amp(): j = judge(p)
            l = l + .04 * bce(j.float(), torch.ones_like(j).float())  # trọng số giám khảo thấp để khỏi bịa nét
        opt.zero_grad(); scale.scale(l).backward(); scale.unscale_(opt); nn.utils.clip_grad_norm_(net.parameters(), .5); scale.step(opt)
        if sac:
            judge.requires_grad_(True); od.zero_grad()
            with amp(): a, z = judge(hi), judge(p.detach())
            scale.scale(bce(a.float(), torch.ones_like(a).float()) + bce(z.float(), torch.zeros_like(z).float())).backward(); scale.step(od)
        scale.update(); i += 1; avg += l.item(); b = min(.998, i / (i + 20))
        for k, v in net.state_dict().items(): ema[k].lerp_(v, 1 - b)
        if i % 50 == 0: print(at + i, round(avg / 50, 5), int(time.time() - t0), 's', flush=True); avg = 0.
        if i % 200 == 0: save()
    save(); print('xong', at + i, 'bước')

if __name__ == '__main__': main()
