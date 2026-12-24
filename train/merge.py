"""AI gộp: xóa chấm và phóng 4 lần trong một lượt. Khởi đầu từ dots.pt và Real-ESRGAN anime_6B (BSD-3-Clause, xinntao).

    python train/merge.py <thư mục làm việc> [giây] [số tranh] [--anh <thư mục ảnh bạn có quyền dùng>] [--kho <nơi để tranh tự vẽ>] [--nhan <số tiến trình tạo bài>]

Thư mục làm việc cần có dots.pt và RealESRGAN_x4plus_anime_6B.pth (bản phát hành v0.2.2.4 của xinntao/Real-ESRGAN).
Có card đồ họa NVIDIA thì tự dùng. merge.pt được ghi đều đặn, chạy lại lệnh là học tiếp. Thêm --tong thì số giây là
tổng cho cả giai đoạn, tính cả những lần học trước.

Cả hai giai đoạn so thêm đặc trưng VGG19 của torchvision; máy không tải được thì đặt sẵn vgg19.pth vào thư mục làm việc.
Thêm --sac để vào giai đoạn hai: học tiếp từ merge.pt với một AI giám khảo chê ảnh mềm, giả, ghi ra sac.pt,
không đụng merge.pt. Nặng, chỉ nên chạy bằng card đồ họa.

Đích học luôn là bản gốc to và sắc nét. Real-ESRGAN chỉ là điểm bắt đầu: chép theo ảnh nó phóng ra thì học luôn cả nét bịa và màu lệch.
"""
import hashlib, math, os, signal, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, str(Path(__file__).parent))
import data, dots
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
    def __init__(s, ch=3):
        super().__init__(); s.ch = ch; c = lambda a, b: nn.Conv2d(a, b, 3, 1, 1); s.conv_first = c(ch, 64); s.body = nn.Sequential(*[RRDB() for _ in range(6)])
        s.conv_body, s.conv_up1, s.conv_up2, s.conv_hr, s.conv_last = c(64, 64), c(64, 64), c(64, 64), c(64, 64), c(64, 3)
    def _load_from_state_dict(s, d, at, *a):  # trọng số chỉ có 3 kênh vào thì thêm kênh trống, kết quả lúc đầu không đổi
        k = at + 'conv_first.weight'; w = d.get(k)
        if w is not None and w.shape[1] < s.ch: d[k] = F.pad(w, (0, 0, 0, 0, 0, s.ch - w.shape[1]))
        super()._load_from_state_dict(d, at, *a)
    def forward(s, x):
        a = s.conv_first(x); a = a + s.conv_body(s.body(a)); f = lambda v: F.leaky_relu(v, .2)
        a = f(s.conv_up1(F.interpolate(a, scale_factor=2))); a = f(s.conv_up2(F.interpolate(a, scale_factor=2))); return s.conv_last(f(s.conv_hr(a)))
class Merge(nn.Module):
    """Phần phóng nhìn cả ảnh đã xóa chấm lẫn ảnh gốc, để lấy lại chi tiết thật mà bước xóa chấm lỡ vuốt mất"""
    def __init__(s): super().__init__(); s.dots, s.up = Dots(), Up(6)
    def forward(s, x):
        with torch.set_grad_enabled(torch.is_grad_enabled() and not s.training): y = s.dots(x)  # lúc học, phần phóng không được sửa phần xóa chấm (xem step)
        return s.up(torch.cat([y, x], 1)), y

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

class Half:
    """Tranh thu nhỏ một nửa, để phần xóa chấm gặp cả nét dày lẫn nét mảnh"""
    def __init__(s, a): s.a, s.shape = a, (a.shape[0] // 2, a.shape[1] // 2, 4)
    def __getitem__(s, k): h, w, c = s.shape; return ((s.a.reshape(h, 2, w, 2, c).astype(np.uint16).sum((1, 3)) + 2) // 4).astype(np.uint8)[k]
class Stream(torch.utils.data.IterableDataset):
    """Tạo bài học song song trên nhiều nhân CPU để card đồ họa khỏi chờ. Chỉ giữ đường dẫn kho tranh: Windows chép cả đối tượng này sang từng tiến trình con."""
    def __init__(s, files, at, n, size): s.v = files, at, n, size
    def __iter__(s):
        files, at, n, size = s.v; pool = [a for f, times in files for _ in range(times) for a in np.load(f, mmap_mode='r')]; both = [*pool, *map(Half, pool)]
        w = torch.utils.data.get_worker_info(); k, m = (w.id, w.num_workers) if w else (0, 1); torch.set_num_threads(1) if w else None; i = at + k
        while True:
            r = np.random.default_rng(7 * 10 ** 6 + i); data.FINE = False; small = batch(pool, r, n, size); data.FINE = bool(r.random() < .6); yield *small, *dots.batch(both, r, max(2, n // 4), WIDE); i += m
def quiet(_): signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C chỉ để tiến trình chính xử lý, kịp lưu bài học

def drawings(f, count):
    """Vẽ kho tranh, ghi thẳng ra đĩa cho đỡ tốn RAM"""
    tmp = f.with_suffix('.tmp'); a = np.lib.format.open_memmap(tmp, 'w+', np.uint8, (count, 640, 640, 4))
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        for i, t in enumerate(ex.map(make, range(5 * 10 ** 6, 5 * 10 ** 6 + count), chunksize=4), 1):
            a[i - 1] = t
            if i % 100 == 0: print('đã vẽ', i, '/', count, 'tranh để học', flush=True)
    a.flush(); del a; tmp.replace(f)
def pages(folder, store, count):
    """Cắt tranh thật thành mảng rồi cất vào kho; đổi tranh trong thư mục thì cắt lại"""
    key = hashlib.sha1('|'.join(f'{p.name} {p.stat().st_size}' for p in sorted(Path(folder).rglob('*')) if p.is_file()).encode()).hexdigest()[:8]; f = store / f'that{count}-{key}.npy'
    if not f.exists(): print('đang cắt tranh thật', flush=True); tmp = store / 'that.tmp.npy'; np.save(tmp, np.stack(data.real(folder, 640, count))); tmp.replace(f)
    return f

WIDE = 160  # bề rộng mảng dạy phần xóa chấm
edge = lambda d: (d[..., 1:] - d[..., :-1]).abs().mean() + (d[..., 1:, :] - d[..., :-1, :]).abs().mean()
def loss_fn(p, lo, hi): d = p - hi; return d.abs().mean() + edge(d) + (F.avg_pool2d(p, 4) - lo).abs().mean()

def main():
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]; flag = lambda k: k in args and not args.remove(k)
    def value(k):
        if k in args: i = args.index(k); v = args[i + 1]; del args[i:i + 2]; return v
    sac, whole, extra, store, hands = flag('--sac'), flag('--tong'), value('--anh'), value('--kho'), value('--nhan'); work, secs, count = Path(args[0]), float(args[1]) if len(args) > 1 else 3600, int(args[2]) if len(args) > 2 else 600
    cuda = torch.cuda.is_available(); dev = 'cuda' if cuda else 'cpu'; n, size, lr = (16, 64, 2e-4) if cuda else (3, 48, 1e-4); store = Path(store or work); half = plain = False
    if cuda:
        card = torch.cuda.get_device_properties(0); gb = card.total_memory / 2 ** 30; n = 16 if gb > 11 else 12 if gb > 9 else 8 if gb > 7 else 4 if gb > 5 else 2; torch.backends.cudnn.benchmark = True
        plain = 'GTX 16' in card.name; half = not plain and torch.cuda.get_device_capability()[0] < 8  # đời cũ không có bf16 thì dùng fp16 kèm nhân tỉ lệ; GTX 16xx tính fp16 hay ra số hỏng nên để nguyên
        print(card.name, f'{gb:.0f} GB,', n, 'mảng mỗi bước', flush=True)
    get = lambda p: torch.load(work / p, map_location='cpu', weights_only=True); net = Merge(); at = 0; past = 0.
    out = 'sac.pt' if sac else 'merge.pt'; first = 'sac.pt' if sac and (work / 'sac.pt').exists() else 'merge.pt'
    if sac and not (work / first).exists(): raise SystemExit('Cần học xong giai đoạn một (merge.pt) trước')
    if (work / first).exists():
        st = get(first); net.load_state_dict(st['net']); at = st['step']; print('học tiếp từ bước', at)
        if st.get('cach') != 2: net.dots.load_state_dict(get('dots.pt')); st.pop('giay', 0); print('Bản học cũ làm phần xóa chấm kém đi: lấy lại phần đó từ dots.pt, tính giờ lại từ đầu')
        if whole and first == out: past = st.get('giay', 0.)
        if past >= secs: return print('Giai đoạn này đã học đủ giờ')
    else: net.dots.load_state_dict(get('dots.pt')); net.up.load_state_dict(get('RealESRGAN_x4plus_anime_6B.pth')['params_ema'])
    f = store / f'gop{count}.npy'; drawings(f, count) if not f.exists() else None; files = [(str(f), 1)]
    if extra: g = pages(extra, store, 480 if cuda else 240); files.append((str(g), math.ceil(count / len(np.load(g, mmap_mode='r')))))  # nửa tranh vẽ, nửa tranh thật
    net = net.to(dev, memory_format=torch.channels_last); opt = torch.optim.AdamW(net.parameters(), lr, betas=(.9, .99), weight_decay=0); ema = {k: v.clone() for k, v in net.state_dict().items()}
    amp = lambda: torch.autocast(dev, torch.float16 if half else torch.bfloat16, enabled=cuda and not plain); scaler = lambda: torch.amp.GradScaler(dev, enabled=half); scale = scaler()
    look = Look(work / 'vgg19.pth' if (work / 'vgg19.pth').exists() else None).to(dev)
    if sac:
        lr /= 2; judge = Judge(); judge.load_state_dict(st['judge']) if 'judge' in st else None; judge = judge.to(dev); od = torch.optim.AdamW(judge.parameters(), lr, betas=(.9, .99), weight_decay=0); bce = F.binary_cross_entropy_with_logits
    print(dev, 'tham số', sum(p.numel() for p in net.parameters()), flush=True); t0 = time.time(); i = 0; avg = 0.; hands = int(hands) if hands else min(4 if os.name == 'nt' else 8, max(2, (os.cpu_count() or 2) - 1)) if cuda else 0
    lessons = lambda: iter(torch.utils.data.DataLoader(Stream(files, at + i, n, size), None, num_workers=hands, pin_memory=cuda, worker_init_fn=quiet)); feed = lessons()
    def save():
        torch.save({'net': ema, 'step': at + i, 'cach': 2, 'giay': past + time.time() - t0, **({'judge': judge.state_dict()} if sac else {})}, work / 'luu.tmp')
        for t in range(9):  # phần mềm diệt virus có thể giữ tệp trong chốc lát
            try: return (work / 'luu.tmp').replace(work / out)
            except PermissionError: time.sleep(1)
        print('Chưa ghi được', out, 'sẽ thử lại sau', flush=True)
    def step():
        # Hai phần học riêng trong cùng một bước. Phần xóa chấm phải nhìn rộng mới phân biệt được chấm với vân khói, dạy bằng mảng nhỏ của phần phóng thì nó quên dần.
        x, lo, hi, X, Y = (v.to(dev, memory_format=torch.channels_last, non_blocking=True) for v in next(feed))
        with amp(): p, _ = net(x); v = look(p, hi); q = net.dots(X)
        l = loss_fn(p.float(), lo, hi) + (.1 if sac else .04) * v.float() + dots.loss_fn(q.float(), Y)
        if sac:
            judge.requires_grad_(False)
            with amp(): j = judge(p)
            l = l + .04 * bce(j.float(), torch.ones_like(j).float())  # trọng số giám khảo thấp để khỏi bịa nét
        got = l.item(); opt.zero_grad()
        if not math.isfinite(got) and not half: return 0.  # bỏ bước hỏng; với fp16 thì bộ nhân tỉ lệ tự bỏ
        scale.scale(l).backward(); scale.unscale_(opt); nn.utils.clip_grad_norm_(net.parameters(), .5); scale.step(opt)
        if sac:
            judge.requires_grad_(True); od.zero_grad()
            with amp(): a, z = judge(hi), judge(p.detach())
            scale.scale(bce(a.float(), torch.ones_like(a).float()) + bce(z.float(), torch.zeros_like(z).float())).backward(); scale.step(od)
        scale.update(); return got if math.isfinite(got) else 0.
    try:
        while (u := (past + time.time() - t0) / secs) < 1:
            for g in opt.param_groups: g['lr'] = lr * min(1, (i + 1) / 100) * (.05 + .95 * (.5 + .5 * math.cos(math.pi * u)))
            try: got = step()
            except torch.cuda.OutOfMemoryError:
                if n <= 1: raise SystemExit('Card đồ họa không đủ bộ nhớ. Hãy đóng game, trình duyệt rồi chạy lại.')
                full = True
            else: full = False
            if full: n //= 2; opt.zero_grad(); torch.cuda.empty_cache(); scale = scaler(); feed = lessons(); print('Thiếu bộ nhớ card, giảm còn', n, 'mảng mỗi bước', flush=True); continue
            i += 1; avg += got; b = min(.998, i / (i + 20))
            for k, v in net.state_dict().items(): ema[k].lerp_(v, 1 - b)
            if i % 50 == 0: t = time.time() - t0; print(at + i, round(avg / 50, 5), int(t), 's, còn', round((secs - past - t) / 60), 'phút', flush=True); avg = 0.
            if i % 200 == 0: save()
    except KeyboardInterrupt: save(); print('Đã dừng và lưu ở bước', at + i, flush=True); sys.exit(3)
    save(); print('xong', at + i, 'bước')

if __name__ == '__main__': main()
