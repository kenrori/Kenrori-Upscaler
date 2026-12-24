"""Khôi phục đúng từng byte các model và thư viện chạy AI vào app/.

Gói model chính thức nặng hơn 700 MB nên chỉ tải đúng phần cần bằng HTTP Range.
Mỗi tệp đều được đối chiếu SHA-256 trong app/models.lock.json trước khi ghi ra.

Thêm --best-effort để bỏ qua model không tải được (build.py sẽ loại nó khỏi danh sách).
"""
from pathlib import Path
import hashlib, io, json, subprocess, sys, tarfile, zipfile

BLOCK = 4 << 20

def digest(data):
    return hashlib.sha256(data).hexdigest()

def ready(path, sha):
    return path.exists() and digest(path.read_bytes()) == sha

def curl(url, *args):
    return subprocess.run(['curl', '-sSfL', '--retry', '4', '--retry-all-errors', '--proto', '=https', *args, url], check=True, capture_output=True).stdout

class Remote(io.RawIOBase):
    """Đọc một tệp trên mạng theo từng khối, đủ cho zipfile."""
    def __init__(self, url, size):
        self.url, self.size, self.pos, self.blocks = url, size, 0, {}
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos
    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0: return 0
        k = self.pos // BLOCK
        if k not in self.blocks:
            a, b = k * BLOCK, min(self.size, (k + 1) * BLOCK)
            data = curl(self.url, '-r', f'{a}-{b - 1}')
            if len(data) != b - a: raise ValueError('Máy chủ không trả đúng đoạn dữ liệu')
            self.blocks = {**dict(list(self.blocks.items())[-3:]), k: data}
        part = self.blocks[k][self.pos - k * BLOCK:][:n]
        buf[:len(part)] = part
        self.pos += len(part)
        return len(part)

def put(path, data, sha):
    if digest(data) != sha: raise ValueError('Sai mã kiểm tra: ' + path.name)
    path.write_bytes(data)
    print('OK', path.name, len(data))

def restore(best_effort=False):
    app, lock = Path('app'), json.loads(Path('app/models.lock.json').read_text(encoding='utf-8'))
    archive = None
    for m in lock['models']:
        path = app / m['file']
        if ready(path, m['sha256']): continue
        if m['sourcePath'].startswith('train/'): raise ValueError(f"{m['file']} nằm sẵn trong git nhưng sai mã kiểm tra. Lấy lại bằng git checkout.")
        if m['sourcePath'].startswith('https://'):
            try:
                put(path, curl(m['sourcePath']), m['sha256'])
            except (subprocess.CalledProcessError, ValueError) as e:
                if not best_effort: raise
                print('BỎ QUA', m['file'], str(e)[:80])
        else:
            archive = archive or zipfile.ZipFile(Remote(lock['source'], lock['sourceBytes']))
            put(path, archive.read(m['sourcePath']), m['sha256'])
    rt = lock['runtimeFiles']
    if all(ready(app / n, h) for n, h in rt.items()): return
    data = curl(lock['runtimeSource'])
    if digest(data) != lock['runtimeSourceSHA256']: raise ValueError('Sai mã kiểm tra: onnxruntime-web')
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for name, sha in rt.items():
            put(app / name, tar.extractfile('package/dist/' + name).read(), sha)

if __name__ == '__main__':
    restore('--best-effort' in sys.argv)
