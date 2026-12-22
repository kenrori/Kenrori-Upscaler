"""Chép model và thư viện sang bench/ để chạy bản đối chứng waifu2x."""
import shutil
from pathlib import Path
for name in ['ort.wasm.min.js', 'ort-wasm-simd-threaded.mjs', 'ort-wasm-simd-threaded.wasm', 'art.png']:
    shutil.copy(Path('app') / name, Path('bench') / name)
for name in ['scale2x.onnx', 'noise0_scale2x.onnx', 'v3-scale2x.onnx', 'v3-noise0_scale2x.onnx']:
    dest = Path('bench/models') / ('swin_unet_v3' if name.startswith('v3-') else 'swin_unet') / 'art'
    dest.mkdir(exist_ok=True, parents=True)
    shutil.copy(Path('app') / name, dest / name.removeprefix('v3-'))
