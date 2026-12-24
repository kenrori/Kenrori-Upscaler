"""Đổi trọng số sang ONNX: python train/export.py <dots.pt> app/dots.onnx. Đầu ra đã cắt viền PAD như model waifu2x.
Lấy ngược trọng số từ bản đã phát hành để học tiếp: python train/export.py --nguoc app/dots.onnx <dots.pt>
Xuất phần phóng của AI gộp: python train/export.py --gop <merge.pt> <up.onnx>. Phần xóa chấm đứng yên khi học nên web dùng lại app/dots.onnx;
tệp này nhận 6 kênh: ảnh đã xóa chấm rồi tới ảnh gốc."""
import sys
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, str(Path(__file__).parent))
from dots import Dots

PAD = 24

class Web(nn.Module):
    """Gộp bước xếp lại điểm ảnh vào lớp chập đầu để WebGPU của trình duyệt chạy được, kết quả không đổi"""
    def __init__(s, net):
        super().__init__(); s.n = net; w = net.i.weight; c = w.shape[0]; s.i = nn.Conv2d(3, c, 6, 2, 2); s.i.bias.data = net.i.bias.data
        s.i.weight.data = w.reshape(c, 3, 2, 2, 3, 3).permute(0, 1, 4, 2, 5, 3).reshape(c, 3, 6, 6)
    def forward(s, x):
        n, y, k = s.n, s.i(x), []
        for e, d in zip(n.e, n.d): y = e(y); k.append(y); y = F.relu(d(y))
        y = n.m(y)
        for i in (2, 1, 0): y = n.f[i](F.pixel_shuffle(n.u[i](y), 2) + k[i])
        return (x + F.pixel_shuffle(n.o(n.z(y)), 2))[:, :, PAD:-PAD, PAD:-PAD]

class WebUp(nn.Module):
    PAD = 16
    def __init__(s, up): super().__init__(); s.up = up
    def forward(s, x): p = 4 * s.PAD; return s.up(x)[:, :, p:-p, p:-p]

def merged(src, out):
    from merge import Merge
    net = Merge(); net.load_state_dict(torch.load(src, map_location='cpu', weights_only=True)['net']); web = WebUp(net.up).eval(); x = torch.rand(1, 6, 96, 96); axes = {2: 'h', 3: 'w'}
    same = all(torch.allclose(v, net.dots.state_dict()[k], atol=1e-3) for k, v in back(str(Path(__file__).parents[1] / 'app/dots.onnx')).state_dict().items()); assert same, 'Phần xóa chấm khác app/dots.onnx, phải xuất cả hai'
    torch.onnx.export(web, x, out, input_names=['x'], output_names=['y'], opset_version=17, dynamo=False, dynamic_axes={'x': axes, 'y': axes})

def back(path):
    """Đọc trọng số từ tệp ONNX do chính mã này xuất ra"""
    import onnx
    from onnx import numpy_helper as h
    d = {t.name: torch.from_numpy(h.to_array(t).copy()) for t in onnx.load(path).graph.initializer}; net = Dots(); w = {k: d['n.' + k] for k in net.state_dict() if 'n.' + k in d}
    c = d['i.weight'].shape[0]; w['i.weight'] = d['i.weight'].reshape(c, 3, 3, 2, 3, 2).permute(0, 1, 3, 5, 2, 4).reshape(c, 12, 3, 3); w['i.bias'] = d['i.bias']; net.load_state_dict(w); return net

if __name__ == '__main__' and sys.argv[1] == '--nguoc': torch.save(back(sys.argv[2]).state_dict(), sys.argv[3]); print(sys.argv[3])
elif __name__ == '__main__' and sys.argv[1] == '--gop': merged(*sys.argv[2:4]); print(sys.argv[3], Path(sys.argv[3]).stat().st_size)
elif __name__ == '__main__':
    net = Dots(); net.load_state_dict(torch.load(sys.argv[1], weights_only=True)); net.eval(); web = Web(net).eval(); x = torch.rand(1, 3, 160, 160)
    with torch.no_grad(): assert (web(x) - net(x)[:, :, PAD:-PAD, PAD:-PAD]).abs().max() < 1e-4
    torch.onnx.export(web, x, sys.argv[2], input_names=['x'], output_names=['y'], opset_version=17, dynamo=False, dynamic_axes={'x': {2: 'h', 3: 'w'}, 'y': {2: 'h', 3: 'w'}})
    print(sys.argv[2], Path(sys.argv[2]).stat().st_size)
