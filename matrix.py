"""Chạy các mẫu trong results/ qua bộ máy hiện tại để đối chiếu với ảnh tham chiếu và waifu2x."""
import base64, functools, http.server, os, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

server = http.server.ThreadingHTTPServer(('127.0.0.1', 8094), functools.partial(http.server.SimpleHTTPRequestHandler, directory='dist'))
threading.Thread(target=server.serve_forever, daemon=True).start()
CASES = [('manga', 'best', 0, 'ink'), ('manga', 'best', 0, 'art'), ('anime', 'best', 0, 'art'), ('anime', 'art', 0, 'art'), ('anime', 'lite', 0, 'art'), ('manga', 'lite', 0, 'ink'), ('jpeg', 'best', 1, 'jpeg'), ('jpeg', 'lite', 1, 'jpeg')]
with sync_playwright() as pw:
    p = pw.chromium.launch(executable_path=os.getenv('CHROME'), args=['--no-sandbox']).new_page()
    p.goto('http://127.0.0.1:8094'); p.wait_for_selector('.ku-drop')
    for id, quality, noise, profile in CASES:
        url = 'data:image/png;base64,' + base64.b64encode(Path(f'results/{id}-lo.png').read_bytes()).decode()
        out, model = p.evaluate("""async([url,quality,noise,profile])=>{const im=new Image;im.src=url;await im.decode();const c=document.createElement('canvas');c.width=im.width;c.height=im.height;const x=c.getContext('2d');x.drawImage(im,0,0)
          const r=await KUEngine.create('./').run(x.getImageData(0,0,c.width,c.height),{scale:2,quality,noise,profile,backend:'cpu'});c.width=r.out.width;c.height=r.out.height;x.putImageData(r.out,0,0);return [c.toDataURL(),r.model.id]}""", [url, quality, noise, profile])
        path = f'results/{id}-P4-{model}-{profile}.png'
        Path(path).write_bytes(base64.b64decode(out.split(',')[1])); print(path)
