from playwright.sync_api import sync_playwright
from pathlib import Path
import os,base64
scores={line.split()[0].split('/')[1]:float(line.split()[1]) for line in Path('results/psnr.txt').read_text().splitlines()}
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME'),args=['--no-sandbox'])
 for id,title,mode in [('manga','Chữ Việt & chấm tram','2-ink'),('anime','Tranh anime','2-art'),('jpeg','JPEG nén mạnh','3-jpeg')]:
  p=b.new_page(viewport={'width':416,'height':100},device_scale_factor=2)
  html="""<meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;padding:16px;background:#101317;color:#f4f5f7;font:15px Arial}header,section{display:flex;align-items:center;justify-content:space-between}header{font-weight:bold;font-size:19px}header span{font-size:14px;color:#67e9d1}section{margin:14px 0 7px}small{font-size:13px;color:#aab8c9}img{display:block;width:384px;height:224px;border-radius:6px}footer{text-align:center;color:#aab8c9;margin-top:13px;font-size:12px}</style>"""
  html+=f'<header>{title}<span>Kenrori / 2×</span></header>'
  for label,file in [('Đầu vào','lo'),('waifu2x · V3','swin_unet_v3-'+('noise0_' if id=='jpeg' else '')+'scale2x'),('Kenrori P2 · PC','P2-'+mode+'-pc'),('Kenrori P2 · Di động mô phỏng','P2-'+mode+'-mobile')]:
   name=id+'-'+file+'.png'
   val='192 × 112 px' if file=='lo' else f'{scores[name]:.3f} dB'.replace('.',',')
   src=base64.b64encode(Path('results/'+name).read_bytes()).decode()
   html+=f'<section><b>{label}</b><small>{val}</small></section><img src="data:image/png;base64,{src}">'
  p.set_content(html+'<footer>Đầu ra 384 × 224 px · PSNR so với ảnh tham chiếu</footer>')
  p.screenshot(path='Kenrori-'+id+'.png',full_page=True);p.close()
