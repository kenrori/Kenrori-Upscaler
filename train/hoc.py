"""Cho AI gộp học trên máy có card NVIDIA. Trên Windows chỉ cần bấm đúp HOC-AI.bat.

    python train/hoc.py [giờ giai đoạn một] [giờ giai đoạn hai]

Tự cài thư viện vào một thư mục riêng, tải trọng số và tranh có giấy phép mở, học hai giai đoạn rồi gói kết quả vào
kenrori-ai-ket-qua.zip. Dừng bằng Ctrl+C, chạy lại là học tiếp. Không gửi gì ra ngoài. Xóa thư mục kenrori-ai là sạch.
"""
import hashlib, os, shutil, signal, subprocess, sys, time, urllib.request, venv, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent; NEED = 15  # GB trống tối thiểu
ESR = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth', 'f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da'
# Pepper&Carrot của David Revoy, CC BY 4.0, ghim đúng bản. Tập 16 để thi nên không có ở đây.
ART = {'03': 'a787763e48ef6e7c2e0975aa703409f601155b72', '06': '060a173989b11642c69d3ab0148577d6be615a60', '08': '06c3853f71e5c4f4a814e4867278e1aae5519068',
       '10': '5ce0ebb86179f4ebc38519c1fb75ec8623b11d32', '12': '163519f2d999d3b24d4cb90550431896443ec152', '14': '44bbd344f5917ac5c3b22c90eb5f93bb169784f0', '18': '412cd76e5f38aae9ea44441d8fcc5a3fb15f4acf'}

def stop(text): print('\n' + text, flush=True); raise SystemExit(1)

def card():
    exe = shutil.which('nvidia-smi') or str(Path(os.getenv('WINDIR') or 'C:/Windows') / 'System32/nvidia-smi.exe')
    def ask(what):
        try: return subprocess.run([exe, '--query-gpu=' + what, '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True).stdout.strip().splitlines()
        except (OSError, subprocess.CalledProcessError): return []
    rows = ask('name,memory.total,driver_version,compute_cap')
    if not rows and ask('name'): stop('Driver NVIDIA quá cũ. Hãy cập nhật ở nvidia.com, khởi động lại máy rồi chạy lại.')
    if not rows: stop('Không thấy card NVIDIA. Card AMD, Intel hoặc máy không có card thì dùng Google Colab (xem README). Nếu máy có card NVIDIA, hãy cài lại driver từ nvidia.com.')
    name, mem, driver, cap = [v.strip() for v in rows[0].split(',')]; print(f'Card: {name}, {int(mem) / 1024:.0f} GB, driver {driver}')
    if int(mem) < 3500: stop('Card dưới 4 GB bộ nhớ không đủ để học. Hãy dùng Google Colab (xem README).')
    return float(cap)

def place():
    """Thư mục đã học dở thì dùng tiếp, chưa có thì chọn ổ đầu tiên đủ chỗ"""
    spots = [Path.home() / 'kenrori-ai'] + ([Path(f'{c}:/kenrori-ai') for c in 'DEFGH' if Path(f'{c}:/').exists()] if os.name == 'nt' else [])
    for p in spots:
        if (p / 'dang-hoc.txt').exists(): return p
    for p in spots:
        if shutil.disk_usage(p.anchor if os.name == 'nt' else p.parent).free > NEED * 2 ** 30:
            p.mkdir(exist_ok=True); (p / 'dang-hoc.txt').write_text('Thư mục học của Kenrori Upscaler. Xóa cả thư mục này là gỡ sạch.', encoding='utf-8'); return p
    stop(f'Cần khoảng {NEED} GB trống trên một ổ đĩa.')

def fetch(url, path, sha=None):
    if path.exists() and (not sha or hashlib.sha256(path.read_bytes()).hexdigest() == sha): return
    tmp = path.with_suffix('.tai')
    for t in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
            if sha and hashlib.sha256(tmp.read_bytes()).hexdigest() != sha: raise OSError('sai mã kiểm tra')
            return tmp.replace(path)
        except OSError as e: print(f'Tải {path.name} lỗi ({e}), thử lại', flush=True); time.sleep(3 * (t + 1))
    stop(f'Không tải được {url}')

def art(work):
    d = work / 'tranh'; d.mkdir(exist_ok=True)
    for ep, sha in ART.items():
        if (work / f'tranh-{ep}.xong').exists(): continue
        z = work / f'tranh-{ep}.zip'; fetch(f'https://codeload.github.com/Deevad/peppercarrot_ep{ep}_translation/zip/{sha}', z); n = 0
        with zipfile.ZipFile(z) as a:
            for i in a.namelist():
                name = i.rsplit('/', 1)[-1]
                if name.startswith('gfx_') and name.endswith('.png') and f'E{ep}P' in name and not name.endswith('P00.png'): (d / name).write_bytes(a.read(i)); n += 1
        if not n: stop(f'Gói tranh tập {ep} không như mong đợi')
        z.unlink(); (work / f'tranh-{ep}.xong').touch(); print('Tranh tập', ep, n, 'trang', flush=True)
    return d

def python(work, cap):
    """Môi trường riêng, không đụng tới Python của máy"""
    py = work / 'venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python'); done = work / 'cai-xong.txt'
    if not (done.exists() and py.exists()):
        print('Cài thư viện, tải khoảng 3 GB, chỉ làm một lần', flush=True); venv.create(work / 'venv', with_pip=True, clear=True)
        pip = [str(py), '-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir']; cu = 'cu128' if cap >= 12 else 'cu126'  # RTX 50 cần cu128, còn cu128 thì bỏ card GTX 10 trở về trước
        for a in (['torch==2.7.1', 'torchvision==0.22.1', '--index-url', f'https://download.pytorch.org/whl/{cu}'], ['numpy<2.4', 'pillow<13', 'onnx<1.20']):
            if subprocess.call(pip + a): stop('Cài thư viện bị lỗi. Kiểm tra mạng rồi chạy lại.')
        done.touch()
    if subprocess.call([str(py), '-c', 'import torch,torchvision,onnx,PIL,sys;sys.exit(not torch.cuda.is_available())']): stop('PyTorch chưa dùng được card. Hãy cập nhật driver NVIDIA, khởi động lại máy rồi chạy lại.')
    return str(py)

def awake(on):
    if os.name == 'nt': import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)  # giữ máy không ngủ, màn hình vẫn được tắt

def learn(cmd):
    """Để tiến trình học tự nhận Ctrl+C và lưu bài, ở đây chỉ chờ"""
    old = signal.signal(signal.SIGINT, lambda *_: None)
    try: code = subprocess.Popen(cmd).wait()
    finally: signal.signal(signal.SIGINT, old)
    if code == 3: print('\nBài học đã được lưu. Chạy lại là học tiếp.'); raise SystemExit(0)
    if code: stop('Lượt học bị lỗi. Hãy chụp lại phần chữ phía trên. Bài học lưu lần gần nhất vẫn còn, chạy lại là học tiếp.')

PACK = """import sys,torch
for a in sys.argv[2:]:
    s=torch.load(sys.argv[1]+'/'+a+'.pt',map_location='cpu',weights_only=True)
    torch.save({'net':{k:v.half() for k,v in s['net'].items()},'step':s['step'],'cach':3,'giay':s.get('giay',0.)},sys.argv[1]+'/'+a+'-nho.pt'); print(a,'đã học',s['step'],'bước')"""

def pack(py, work, got):
    if subprocess.call([py, '-c', PACK, str(work), *got]): stop('Không gói được kết quả')
    out = work / 'kenrori-ai-ket-qua.zip'
    with zipfile.ZipFile(out, 'w') as z: [z.write(work / f'{g}-nho.pt', f'{g}.pt') for g in got]
    [(work / f'{g}-nho.pt').unlink() for g in got]; print(f'\nHỌC XONG. Gửi lại tệp này: {out} ({out.stat().st_size / 1e6:.0f} MB)', flush=True); return out

def main():
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    if not (3, 10) <= sys.version_info[:2] <= (3, 13) or sys.maxsize < 2 ** 32: stop('Cần Python 64-bit từ 3.10 đến 3.13 (nên dùng 3.12).')
    one, two = (float(v) for v in (sys.argv[1:] + ['5', '3'][len(sys.argv[1:]):])[:2]); cap = card(); work = place(); print('Thư mục học:', work, flush=True); awake(True); os.environ.update(PYTHONUTF8='1', TORCH_HOME=str(work / 'torch'))
    try:
        py = python(work, cap); fetch(ESR[0], work / 'RealESRGAN_x4plus_anime_6B.pth', ESR[1]); pics = art(work)
        if subprocess.call([py, str(HERE / 'export.py'), '--nguoc', str(HERE.parent / 'app/dots.onnx'), str(work / 'dots.pt')]): stop('Không đọc được trọng số AI xóa chấm')
        run = lambda hours, *more: learn([py, '-u', str(HERE / 'merge.py'), str(work), str(hours * 3600), '600', '--anh', str(pics), '--tong', *more])
        print(f'\nGiai đoạn một: {one:g} giờ. Bấm Ctrl+C để dừng lúc nào cũng được, bài học vẫn được lưu.', flush=True); run(one); got = ['merge']
        if two > 0: print(f'\nGiai đoạn hai: {two:g} giờ, học nét gọn hơn', flush=True); run(two, '--sac'); got.append('sac')
        pack(py, work, got)
    finally: awake(False)

if __name__ == '__main__': main()
