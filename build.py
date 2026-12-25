"""Gom bản phát hành vào dist/: chỉ gồm tệp cần cho người dùng, kèm giấy phép.

Model nào chưa có trong app/ thì bị loại khỏi danh sách để công cụ không gọi tới tệp thiếu.
"""
from pathlib import Path
import json, shutil, sys
from restore import ready

KEEP = ['index.html', 'engine.js', 'worker.js', 'ui.js', 'ui.css', 'sample.webp', 'ORT-LICENSE', 'ORT-ThirdPartyNotices.txt', 'THIRD_PARTY_NOTICES.txt', 'WAIFU-LICENSE', 'ESRGAN-LICENSE']

def build():
    app, dist = Path('app'), Path('dist')
    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir()
    lock = json.loads((app / 'models.lock.json').read_text(encoding='utf-8'))
    have = [m for m in lock['models'] if ready(app / m['file'], m['sha256'])]
    for m in lock['models']:
        if m not in have: print('THIẾU', m['file'])
    for style in ('art', 'scan', 'photo'):
        for scale in (2, 4):
            for level in range(4):
                if not any((m['style'], m['scale'], m['level']) == (style, scale, level) for m in have): sys.exit(f'Không còn model {style} {scale}x mức {level}')
    if not any(m['style'] == 'dots' for m in have): sys.exit('Thiếu AI xóa lưới chấm')
    if not any(m['style'] == 'gop' for m in have): sys.exit('Thiếu AI nét gọn')
    lock['models'] = have
    for name in KEEP: shutil.copy(app / name, dist / name)
    for name, sha in lock['runtimeFiles'].items():
        if not ready(app / name, sha): sys.exit('Thiếu ' + name)
        shutil.copy(app / name, dist / name)
    for m in have: shutil.copy(app / m['file'], dist / m['file'])
    (dist / 'models.lock.json').write_text(json.dumps(lock, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (dist / '.nojekyll').write_text('')
    size = sum(p.stat().st_size for p in dist.iterdir())
    big = max(p.stat().st_size for p in dist.iterdir())
    print(f'dist/ {len(have)} model, {size / 1e6:.0f} MB, tệp lớn nhất {big / 1e6:.1f} MB')
    if big > 25 * 1024 * 1024: sys.exit('Có tệp vượt 25 MiB, Cloudflare Pages không nhận')

if __name__ == '__main__':
    build()
