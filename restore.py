"""Restore byte-identical dependencies from the release and npm archives."""
from pathlib import Path
import hashlib, json, tarfile, zipfile, subprocess

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def fetch(url, path, expected):
    if path.exists() and digest(path)==expected:
        return
    tmp=path.with_suffix('.partial')
    subprocess.run(['curl','--fail','--location','--retry','3','--proto','=https','--output',str(tmp),url],check=True)
    if digest(tmp)!=expected:
        tmp.unlink()
        raise ValueError('Checksum mismatch for '+url)
    tmp.replace(path)

def restore():
    cache=Path('.cache')
    cache.mkdir(exist_ok=True)
    manifest=json.loads(Path('app/models.lock.json').read_text())
    for m in manifest['models']:
        p=Path('app')/m['file']
        if p.exists() and digest(p)==m['sha256']:
            continue
        if m['sourcePath'].startswith('https://'):
            fetch(m['sourcePath'],p,m['sha256'])
        else:
            archive=cache/'models.zip'
            fetch(manifest['source'],archive,manifest['sourceSHA256'])
            with zipfile.ZipFile(archive) as z:
                data=z.read(m['sourcePath'])
                if hashlib.sha256(data).hexdigest()!=m['sha256']:
                    raise ValueError(m['file'])
                p.write_bytes(data)
    checks={p:h for h,p in (s.split(None,1) for s in Path('SHA256SUMS').read_text().splitlines())}
    ort=cache/'ort.tgz'
    for name,h in checks.items():
        if not name.startswith('app/ort'):
            continue
        path=Path(name)
        if path.exists() and digest(path)==h:
            continue
        fetch('https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.22.0.tgz',ort,'e293551f9d36d003e293d0f2937fee7b3dfdcef76d71d1449b55e2d4157c7aea')
        with tarfile.open(ort) as tar:
            data=tar.extractfile('package/dist/'+path.name).read()
            if hashlib.sha256(data).hexdigest()!=h:
                raise ValueError(name)
            path.write_bytes(data)

if __name__=='__main__':
    restore()
