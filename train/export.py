"""Đổi trọng số sang ONNX: python train/export.py <dots.pt> app/dots.onnx. Đầu ra đã cắt viền PAD như model waifu2x."""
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

if __name__ == '__main__':
    net = Dots(); net.load_state_dict(torch.load(sys.argv[1], weights_only=True)); net.eval(); web = Web(net).eval(); x = torch.rand(1, 3, 160, 160)
    with torch.no_grad(): assert (web(x) - net(x)[:, :, PAD:-PAD, PAD:-PAD]).abs().max() < 1e-4
    torch.onnx.export(web, x, sys.argv[2], input_names=['x'], output_names=['y'], opset_version=17, dynamo=False, dynamic_axes={'x': {2: 'h', 3: 'w'}, 'y': {2: 'h', 3: 'w'}})
    print(sys.argv[2], Path(sys.argv[2]).stat().st_size)
