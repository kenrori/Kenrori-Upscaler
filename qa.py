"""Kiểm thử bản dựng trong dist/ bằng Chromium thật. Thêm --gpu để bật WebGPU giả lập (SwiftShader)."""
import base64, functools, http.server, io, os, struct, sys, threading, zlib
from playwright.sync_api import sync_playwright

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')  # giống GitHub Pages
        super().end_headers()
    def log_message(self, *a): pass

def serve(port):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Handler, directory='dist'))
    threading.Thread(target=s.serve_forever, daemon=True).start()

http.server.ThreadingHTTPServer.handle_error = lambda *a: None  # trình duyệt ngắt tải giữa chừng khi bấm dừng
serve(8098); serve(8099)
URL, GPU = 'http://127.0.0.1:8098/', '--gpu' in sys.argv
FLAGS = ['--no-sandbox'] + (['--enable-unsafe-webgpu', '--enable-features=Vulkan', '--use-vulkan=swiftshader', '--use-angle=vulkan', '--ignore-gpu-blocklist'] if GPU else [])

def png(w, h, px):
    raw = b''.join(b'\0' + b''.join(bytes(px(x, y)) for x in range(w)) for y in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

noise = lambda x, y: ((x * 37 + y * 11) % 256, (x * 5 + y * 53) % 256, (x * y) % 256, 255)
disc = lambda x, y: (220, 40, 90, 255) if (x - 24) ** 2 + (y - 20) ** 2 < 200 else (0, 0, 0, 0)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROME'), args=FLAGS)
    errors, net = [], []

    def page(w, ctx=None):
        p = (ctx or browser.new_context(viewport={'width': w, 'height': 900}, is_mobile=w < 800, has_touch=w < 800, accept_downloads=True)).new_page()
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.on('request', lambda r: net.append((r.method, r.url)))
        p.goto(URL); p.wait_for_selector('.ku-drop')
        assert p.evaluate('document.documentElement.scrollWidth') <= w, w
        return p
    r = lambda p, k: p.locator(f'[data-r={k}]')
    def upload(p, data, name='thử.png', mime='image/png'):
        p.set_input_files('[data-r=file]', dict(name=name, mimeType=mime, buffer=data))
    def choose(p, k, v): p.click(f'[data-seg={k}] [data-v="{v}"]')
    def run(p, timeout=180000):
        p.click('[data-a=run]')
        p.wait_for_function("document.querySelector('[data-r=pr]').hidden && document.querySelector('[data-r=msg]').textContent", timeout=timeout)
        return r(p, 'msg').inner_text()
    def saved(p, kind='png'):
        with p.expect_download() as d: p.click(f'[data-a={kind}]')
        return d.value.suggested_filename, open(d.value.path(), 'rb').read()
    size = lambda b: struct.unpack('>II', b[16:24])

    for w in (320, 360, 390, 768, 1024, 1363):
        p = page(w); p.click('[data-a=sample]'); p.wait_for_selector('.ku-set:not([hidden])'); p.wait_for_timeout(200)
        assert p.evaluate('document.documentElement.scrollWidth') <= w, w
        p.context.close()
    print('Bề rộng: đạt')

    p = page(390)
    upload(p, b'khong phai anh', 'a.txt', 'text/plain'); assert 'không phải ảnh' in r(p, 'err').inner_text()
    upload(p, b'hong', 'a.png'); p.wait_for_function("document.querySelector('[data-r=err]').textContent.includes('Không mở được')")
    upload(p, png(41, 31, noise)); p.wait_for_selector('.ku-set:not([hidden])')
    r(p, 'backend').evaluate("e=>{e.closest('details').open=true}"); p.select_option('[data-r=backend]', 'cpu')
    choose(p, 'quality', 'lite'); m = run(p); print('Nhẹ 2x:', m); assert m.startswith('Xong')
    name, data = saved(p); assert name == 'thử-2x.png' and size(data) == (82, 62), (name, size(data))
    name, data = saved(p, 'webp'); assert name == 'thử-2x.webp' and data[8:12] == b'WEBP'
    n = len([u for _, u in net if u.endswith('.onnx')]); m = run(p); assert len([u for _, u in net if u.endswith('.onnx')]) == n, 'phải dùng lại AI đã tải'
    p.check('[data-r=cmp]'); assert r(p, 'prev').is_visible(); p.uncheck('[data-r=cmp]')
    p.focus('[data-r=div]'); p.keyboard.press('End'); assert r(p, 'div').get_attribute('aria-valuenow') == '100'
    print('Tải về, dùng lại AI, so sánh, bàn phím: đạt')

    upload(p, png(48, 40, disc), 'trong suốt.png'); p.wait_for_function("document.querySelector('[data-r=name]').textContent=='trong suốt.png'")
    assert run(p).startswith('Xong')
    a = p.evaluate("()=>{const c=document.querySelector('[data-r=after]'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,at=(x,y)=>[...d.slice(4*(y*c.width+x),4*(y*c.width+x)+4)];let dark=0;for(let i=0;i<d.length;i+=4)if(d[i+3]>40&&d[i]<150)dark++;return [c.width,c.height,at(2,2),at(48,40),dark]}")
    print('Nền trong suốt:', a); assert a[:2] == [96, 80] and a[2][3] == 0 and a[3][3] == 255 and abs(a[3][0] - 220) < 14 and a[4] == 0, 'không được có viền đen'

    upload(p, png(41, 31, noise), 'b.png'); p.wait_for_function("document.querySelector('[data-r=name]').textContent=='b.png'")
    for prof in ('ink', 'jpeg'): choose(p, 'profile', prof); m = run(p); print(prof + ':', m); assert m.startswith('Xong')
    choose(p, 'profile', 'art'); choose(p, 'noise', 0); choose(p, 'scale', 4); m = run(p); print('4x:', m); assert m.startswith('Xong')
    name, data = saved(p); assert name == 'b-4x.png' and size(data) == (164, 124)
    choose(p, 'scale', 2); choose(p, 'quality', 'best'); have = p.evaluate("async()=>(await(await fetch('models.lock.json')).json()).models.map(m=>m.id)")
    m = run(p); print('Đẹp nhất' + (' (V3)' if 'v3-2x' in have else ' (Art, bản dựng này không có V3)') + ':', m); assert m.startswith('Xong')

    p.click('[data-a=run]'); p.wait_for_selector('[data-r=pr]:not([hidden])'); p.click('[data-a=run]'); p.wait_for_function("document.querySelector('[data-r=msg]').textContent=='Đã dừng.'"); assert r(p, 'done').is_hidden()
    p.evaluate("()=>caches.keys().then(k=>Promise.all(k.map(x=>caches.delete(x))))"); p.route('**/cunet-scale2x.onnx', lambda x: x.fulfill(body=b'bad model')); choose(p, 'quality', 'lite')
    m = run(p); print('Sai mã:', m); assert 'Sai mã' in m; print('Dừng, chặn AI sai mã: đạt')
    # Ghép ô: chạy một luồng và hai luồng phải ra đúng một ảnh, kể cả khi nạp từ tên miền khác
    same = p.evaluate("""async()=>{const d=new ImageData(300,260);for(let i=0;i<d.data.length;i+=4){const x=(i/4)%300,y=i/1200|0;d.data[i]=128+90*Math.sin(x/9);d.data[i+1]=128+90*Math.sin(y/7);d.data[i+2]=(x*y)%255;d.data[i+3]=255}
      const go=async(base,n)=>{const E=KUEngine.create(base),r=await E.run(d,{scale:2,quality:'lite',noise:1,backend:'cpu',workers:n});E.dispose();return r.out.data};const a=await go('./',1),b=await go('http://127.0.0.1:8099/',2);let m=0;for(let i=0;i<a.length;i++)m=Math.max(m,Math.abs(a[i]-b[i]));return m}""")
    print('Chênh lệch 1 và 2 luồng, khác tên miền:', same); assert same == 0
    if GPU:
        p.unroute('**/cunet-scale2x.onnx')
        print('GPU giả lập:', p.evaluate("""async()=>{const a=await navigator.gpu?.requestAdapter();if(!a)return 'không có';const d=new ImageData(60,50);for(let i=0;i<d.data.length;i++)d.data[i]=i%4==3?255:(i*7)%251;
          const go=async backend=>{const st=[],E=KUEngine.create('./'),r=await E.run(d,{scale:2,quality:'lite',noise:0,backend,gpuWait:240000,onStage:(s,g,m)=>st.push(s+(m?': '+m:''))});E.dispose();return [r,st]},[g,st]=await go('gpu'),[c]=await go('cpu');let m=0;for(let i=0;i<g.out.data.length;i++)m=Math.max(m,Math.abs(g.out.data[i]-c.out.data[i]));return {gpu:g.gpu,st,ms:Math.round(g.ms),'lệch so với CPU':m}}"""))
    print('Lỗi trang:', errors); assert not errors
    bad = [(m, u) for m, u in net if m != 'GET' or not u.startswith((URL, 'http://127.0.0.1:8099/', 'blob:', 'data:'))]
    assert not bad, bad
    print('ĐẠT')
