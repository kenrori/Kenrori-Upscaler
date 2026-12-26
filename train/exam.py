"""Chấm Kenrori với waifu2x và Real-ESRGAN trên tranh AI chưa từng học, nhiều kiểu hỏng, phóng 4 lần.

    python train/exam.py <thư mục tranh thi> --re <thư mục .pth của Real-ESRGAN> --ra <thư mục kết quả>
        [--dots dots.pt] [--merge merge.pt] [--lpips <alexnet.pth> <lpips_alex.pth>] [--phan 0/2]
        [--v3 <thư mục có v3-*.onnx>] [--chi doi-thu | kenrori | v3] [--nhan 2]
    python train/exam.py --bang <thư mục kết quả>
    python train/exam.py --khoi <merge.pt> [merge khác...] --lpips <alexnet.pth> <lpips_alex.pth>   # 20 ảnh khói tự vẽ phủ chấm li ti, không dùng để dạy

Luật: Kenrori dùng đúng một thiết lập tự chọn. Đối thủ được thử nhiều thiết lập, kể cả làm mờ chấm trước,
rồi lấy bản tốt nhất (kể cả waifu2x V3, chạy 2 lần liên tiếp vì chỉ có bản 2x) trên TỪNG ảnh và TỪNG thước đo. PSNR, SSIM càng cao càng tốt, LPIPS càng thấp càng tốt.
"""
import json, math, sys
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F, onnxruntime as ort
from PIL import Image
from skimage.metrics import structural_similarity
sys.path.insert(0, str(Path(__file__).parent))
import data
from dots import Dots
from merge import Merge, Up, RRDB
APP = Path(__file__).parents[1] / 'app'

class Lpips:
    def __init__(s, net, lin):
        w = torch.load(net, map_location='cpu', weights_only=True); l = torch.load(lin, map_location='cpu', weights_only=True)
        s.c = [(w[f'features.{i}.weight'], w[f'features.{i}.bias'], a, b, p) for i, a, b, p in ((0, 4, 2, 1), (3, 1, 2, 1), (6, 1, 1, 0), (8, 1, 1, 0), (10, 1, 1, 0))]; s.l = [l[f'lin{i}.model.1.weight'] for i in range(5)]
        s.m, s.d = torch.tensor([-.030, -.088, -.188]).view(1, 3, 1, 1), torch.tensor([.458, .448, .450]).view(1, 3, 1, 1)
    def f(s, x):
        x = (x * 2 - 1 - s.m) / s.d; out = []
        for w, b, st, p, pool in s.c: x = F.relu(F.conv2d(x, w, b, st, p)); out.append(x / (x.pow(2).sum(1, keepdim=True).sqrt() + 1e-10)); x = F.max_pool2d(x, 3, 2) if pool else x
        return out
    def __call__(s, a, b): return float(sum(F.conv2d((x - y) ** 2, l).mean() for x, y, l in zip(s.f(a), s.f(b), s.l)))

def tiled(f, x, core=176, pad=16, z=4):
    _, _, h, w = x.shape; o = torch.zeros(1, 3, h * z, w * z); q = -(-max(h, w) // core) * core; X = F.pad(F.pad(x, (pad, pad, pad, pad), mode='reflect'), (0, q - w, 0, q - h), mode='replicate')
    for a in range(0, h, core):
        for b in range(0, w, core):
            y = f(X[:, :, a:a + core + 2 * pad, b:b + core + 2 * pad]); y = y[:, :, pad * z:-pad * z, pad * z:-pad * z] if y.shape[-1] == (core + 2 * pad) * z else y; k = (y.shape[-1] - core * z) // 2; y = y[:, :, k:y.shape[2] - k, k:y.shape[3] - k]
            o[:, :, a * z:(a + core) * z, b * z:(b + core) * z] = y[:, :, :h * z - a * z, :w * z - b * z]
    return o.clamp(0, 1)
def onnx(name, cache={}):
    if name not in cache: s = ort.SessionOptions(); s.intra_op_num_threads = torch.get_num_threads(); q = ort.InferenceSession(str(APP / name), s, providers=['CPUExecutionProvider']); n = q.get_inputs()[0].name; cache[name] = lambda t: torch.from_numpy(q.run(None, {n: t.numpy()})[0])
    return cache[name]

def halftone(x, p, ang, soft):
    """Chấm mực kiểu tô màu lên manga; công thức riêng, khác bộ sinh chấm dùng để dạy"""
    _, _, h, w = x.shape; y, z = np.mgrid[0:h, 0:w] + .37; a = math.radians(ang); u = (z * math.cos(a) + y * math.sin(a)) / p % 1 - .5; v = (-z * math.sin(a) + y * math.cos(a)) / p % 1 - .5
    s = np.abs(u) + np.abs(v); r = np.sort(s.ravel())[::97]; th = torch.from_numpy(np.searchsorted(r, s) / len(r)).float(); t = (1 - x.amax(1, keepdim=True)).clamp(0, .95) * .9
    return (x / (1 - t)).clamp(0, 1) * (1 - ((t - th) * soft + .5).clamp(0, 1) * (t > .02))

def cases(hi):
    q8 = lambda v: (v.clamp(0, 1) * 255).round() / 255; g = torch.Generator().manual_seed(0); lo = F.interpolate(hi, scale_factor=.25, mode='bicubic', antialias=True).clamp(0, 1)
    yield 'sạch', q8(lo), 0
    yield 'răng cưa', q8(hi[:, :, 1::4, 2::4]), 0
    yield 'JPG nát', data.jpeg(lo[0], 45)[None], 0
    yield 'nhòe + hạt', data.jpeg((data.blur(lo[0], .7) + torch.randn(lo.shape[1:], generator=g) * .025), 80)[None], 0
    yield 'chấm nhỏ', q8(halftone(lo, 2.89, 45, 60)), 1
    yield 'chấm to + JPG', data.jpeg(halftone(lo, 4.6, 30, 8)[0], 80)[None], 1

def main():
    A = sys.argv; opt = lambda k, n=1: (A[A.index(k) + 1:A.index(k) + 1 + n] if k in A else None); out = Path(opt('--ra')[0]); out.mkdir(parents=True, exist_ok=True); only = (opt('--chi') or ['tat-ca'])[0]; part, parts = map(int, (opt('--phan') or ['0/1'])[0].split('/'))
    torch.set_num_threads(int((opt('--nhan') or ['2'])[0])); load = lambda p: torch.load(p, map_location='cpu', weights_only=True); lp = Lpips(*opt('--lpips', 2)) if '--lpips' in A else None
    a6, a23 = Up().eval(), Up().eval(); a6.load_state_dict(load(Path(opt('--re')[0]) / 'RealESRGAN_x4plus_anime_6B.pth')['params_ema']); a23.body = nn.Sequential(*[RRDB() for _ in range(23)]); a23.load_state_dict(load(Path(opt('--re')[0]) / 'RealESRGAN_x4plus.pth')['params_ema'])
    dots = merge = None
    if '--dots' in A: dots = Dots(); dots.load_state_dict(load(opt('--dots')[0])); dots.eval()
    if '--merge' in A: merge = Merge(); merge.load_state_dict(load(opt('--merge')[0])['net']); merge.eval()
    clean = (lambda x: one(dots, x)) if dots else lambda x: web(x)
    def one(net, x): _, _, h, w = x.shape; return net(F.pad(x, (24, 24 + (-w - 48) % 16, 24, 24 + (-h - 48) % 16), mode='reflect'))[:, :, 24:24 + h, 24:24 + w].clamp(0, 1)
    def web(x): _, _, h, w = x.shape; return onnx('dots.onnx')(F.pad(x, (24, 24 + (-w - 48) % 16, 24, 24 + (-h - 48) % 16), mode='reflect'))[:, :, :h, :w].clamp(0, 1)
    img = lambda t: Image.fromarray((t[0].permute(1, 2, 0).numpy() * 255 + .5).astype(np.uint8)); rows = []; shots = []
    for i, p in enumerate(sorted(Path(A[1]).glob('*.png'))):  # mỗi trang lấy một mảng 512x512 nhiều chi tiết nhất
        im = Image.open(p).convert('RGBA'); w = Image.new('RGBA', im.size, 'white'); w.alpha_composite(im); im = w.convert('RGB'); g = np.asarray(im.convert('L'), np.float32); e = np.abs(np.diff(g, axis=0))[:, 1:] + np.abs(np.diff(g, axis=1))[1:]; best = max(((e[y:y + 512, x:x + 512].clip(0, 60).mean() - 60 * (g[y:y + 512, x:x + 512] > 250).mean(), y, x) for y in range(0, im.height - 511, 32) for x in range(0, im.width - 511, 32)))
        shots.append((p.stem[-6:], im.crop((best[2], best[1], best[2] + 512, best[1] + 512))))
    for i, (name, im) in enumerate(shots):
        if i % parts != part: continue
        hi = torch.from_numpy(np.asarray(im, np.float32) / 255).permute(2, 0, 1)[None]; H = np.asarray(im)
        for kind, x, dotted in cases(hi):
            res = {}
            def put(who, how, y):
                Y = np.asarray(img(y)); s = dict(psnr=-10 * math.log10(((Y / 255. - H / 255.) ** 2).mean() + 1e-12), ssim=structural_similarity(Y, H, channel_axis=2), **({'lpips': lp(y, hi)} if lp else {}))
                b = res.setdefault(who, {})
                for k, v in s.items():
                    if k not in b or (v < b[k][0] if k == 'lpips' else v > b[k][0]): b[k] = (round(float(v), 4), how)
                    if b[k][1] == how and k == ('lpips' if lp else 'psnr'): img(y).save(out / f'{name}-{kind}-{who}.png')
            with torch.inference_mode():
                for d in () if only in ('kenrori', 'v3') else (0, 1, 1.6) if dotted else (0,):
                    b = data.blur(x[0], d)[None] if d else x; tag = f', làm mờ {d}' if d else ''
                    for f in ('scale4x', 'noise0_scale4x', 'noise1_scale4x', 'noise2_scale4x', 'noise3_scale4x', 'scan-scale4x', 'scan-noise1_scale4x', 'scan-noise3_scale4x'):
                        if (APP / f'{f}.onnx').exists(): put('waifu2x', f + tag, tiled(onnx(f'{f}.onnx'), b, 144, 8))
                    put('Real-ESRGAN', 'anime_6B' + tag, tiled(a6, b)); put('Real-ESRGAN', 'x4plus' + tag, tiled(a23, b)) if d in (0, 1) else 0
                for d in () if '--v3' not in A or only == 'kenrori' else (0, 1, 1.6) if dotted else (0,):
                    for n in ('', 'noise0_', 'noise1_', 'noise2_', 'noise3_'):
                        f = Path(opt('--v3')[0]).resolve() / f'v3-{n}scale2x.onnx'
                        if f.exists(): put('waifu2x', f'V3 {n}hai lượt' + (f', làm mờ {d}' if d else ''), tiled(onnx(f.with_name('v3-scale2x.onnx')), tiled(onnx(f), data.blur(x[0], d)[None] if d else x, 144, 8, 2), 144, 8, 2))
                if only in ('doi-thu', 'v3'): k = None
                else: k = clean(x) if dotted else x; put('Kenrori hiện tại', 'tự chọn', tiled(onnx('scan-noise1_scale4x.onnx' if dotted else 'noise1_scale4x.onnx' if kind in ('JPG nát', 'nhòe + hạt') else 'scale4x.onnx'), k, 144, 8))
                if merge and only not in ('doi-thu', 'v3'): put('Kenrori gộp', 'tự chọn', tiled(lambda t: merge(t)[0], x, 176, 24))
            img(x).save(out / f'{name}-{kind}-vào.png'); im.save(out / f'{name}-{kind}-gốc.png')
            for who, b in res.items(): rows.append(dict(anh=name, kieu=kind, ai=who, **{k: v[0] for k, v in b.items()}, cach={k: v[1] for k, v in b.items()}))
            print(name, kind, {w: [b[k][0] for k in b] for w, b in res.items()}, flush=True); (out / f'diem-{only}-{part}.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1))

def fumes(paths, lp):
    torch.set_num_threads(4); data.FUME = 1.; Q = []
    for i in range(20): r = np.random.default_rng(990000 + i); data.GEN.manual_seed(990000 + i); Q.append(data.spoil(torch.ones(3, 448, 448), torch.zeros(1, 448, 448), 4, r.random))
    for p in paths:
        m = Merge(); m.load_state_dict(torch.load(p, map_location='cpu', weights_only=True)['net']); m.eval(); R = []
        with torch.inference_mode():
            for x, _, hi in Q: u = m(x[None])[0].clamp(0, 1)[:, :, 32:-32, 32:-32]; h = hi[None, :, 32:-32, 32:-32]; R.append((float(-10 * torch.log10(((u - h) ** 2).mean())), lp(u, h)))
        print(p, 'đề khói: PSNR %.2f, LPIPS %.4f' % tuple(np.mean(R, 0)), flush=True)

def table(out):
    rows = [r for f in sorted(Path(out).glob('diem-*.json')) for r in json.loads(f.read_text())]; one = {}
    for r in rows:  # cùng ảnh, cùng AI mà chấm nhiều đợt thì giữ điểm tốt nhất
        q = one.setdefault((r['anh'], r['kieu'], r['ai']), dict(r)); q.update({k: (min if k == 'lpips' else max)(q[k], r[k]) for k in ('psnr', 'ssim', 'lpips') if k in r})
    rows = list(one.values()); who = list(dict.fromkeys(r['ai'] for r in rows)); kinds = list(dict.fromkeys(r['kieu'] for r in rows)); keys = [k for k in ('psnr', 'ssim', 'lpips') if k in rows[0]]
    for k in keys:
        print(f'\n| {k.upper()} | ' + ' | '.join(who) + ' |\n|' + '---|' * (len(who) + 1))
        for t in [*kinds, 'trung bình']: print(f'| {t} | ' + ' | '.join(f"{np.mean([r[k] for r in rows if r['ai'] == w and t in (r['kieu'], 'trung bình')]):.{2 if k == 'psnr' else 3}f}" for w in who) + ' |')

if __name__ == '__main__':
    if sys.argv[1] == '--bang': table(sys.argv[2])
    elif sys.argv[1] == '--khoi': k = sys.argv.index('--lpips'); fumes(sys.argv[2:k], Lpips(*sys.argv[k + 1:k + 3]))
    else: main()
