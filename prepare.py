import shutil
from pathlib import Path
for p in Path('app').iterdir():
 if p.name.startswith('ort') and 'jsep' not in p.name and 'webgpu' not in p.name or p.name=='art.png':shutil.copy(p,'bench/'+p.name)
 if p.suffix=='.onnx':
  dest=Path('bench/models')/('swin_unet_v3' if p.name.startswith('v3-') else 'swin_unet')/'art'
  dest.mkdir(exist_ok=True,parents=True)
  shutil.copy(p,dest/p.name.removeprefix('v3-'))
