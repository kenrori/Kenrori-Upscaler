"""Cho AI gộp học trên Google Colab. Sổ colab.ipynb gọi tệp này, không cần chạy tay.

    python train/colab_hoc.py <thư mục học ở ổ máy> <nơi cất bài, hoặc -> <giờ> [--sac] [--tranh <số tranh tự vẽ>]

Học ở ổ máy, cứ 10 phút chép bài sang nơi cất (Google Drive) một lần. Đừng để merge.py ghi thẳng lên Drive: bản bị thay
nằm lại trong thùng rác, vài giờ là hết dung lượng. Hai bản cất xen kẽ để đứt mạng giữa chừng vẫn còn một bản lành.
"""
import shutil, subprocess, sys, threading
from pathlib import Path
import hoc

def restore(name, work, keep):
    """Máy Colab bị thu hồi thì lấy lại bản cất mới nhất còn đọc được"""
    import torch
    for f in sorted(keep.glob(f'{name}-[01].pt'), key=lambda f: -f.stat().st_mtime):
        try: step = torch.load(f, map_location='cpu', weights_only=True)['step']
        except Exception as e: print('Bỏ qua bản cất hỏng', f.name, type(e).__name__, flush=True); continue
        shutil.copyfile(f, work / f'{name}.pt'); return print('Lấy lại bài đã cất:', name, 'bước', step, flush=True)

def main():
    args = sys.argv[1:]; sac = '--sac' in args and not args.remove('--sac'); count = '300'
    if '--tranh' in args: i = args.index('--tranh'); count = args[i + 1]; del args[i:i + 2]
    work, keep, hours = Path(args[0]), None if args[1] == '-' else Path(args[1]), float(args[2]); name = 'sac' if sac else 'merge'; end = threading.Event()
    for d in filter(None, (work, keep)): d.mkdir(parents=True, exist_ok=True)
    for n in ('merge', 'sac'):
        if keep and not (work / f'{n}.pt').exists(): restore(n, work, keep)
    hoc.fetch(hoc.ESR[0], work / 'RealESRGAN_x4plus_anime_6B.pth', hoc.ESR[1]); pics = hoc.art(work)
    if subprocess.call([sys.executable, str(hoc.HERE / 'export.py'), '--nguoc', str(hoc.HERE.parent / 'app/dots.onnx'), str(work / 'dots.pt')]): hoc.stop('Không đọc được trọng số AI xóa chấm')
    def store():
        if keep and (work / f'{name}.pt').exists():
            old = min((keep / f'{name}-{k}.pt' for k in '01'), key=lambda f: f.stat().st_mtime if f.exists() else 0)
            try: shutil.copyfile(work / f'{name}.pt', old)
            except OSError as e: print('Chưa cất được bài:', e, flush=True)
    def loop():
        while not end.wait(600): store()
    threading.Thread(target=loop, daemon=True).start()
    try: hoc.learn([sys.executable, '-u', str(hoc.HERE / 'merge.py'), str(work), str(hours * 3600), count, '--anh', str(pics), '--tong', *(['--sac'] if sac else [])])
    finally: end.set(); store()
    out = hoc.pack(sys.executable, work, [n for n in ('merge', 'sac') if (work / f'{n}.pt').exists()]); shutil.copyfile(out, keep / out.name) if keep else None

if __name__ == '__main__': main()
