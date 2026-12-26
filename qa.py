"""Kiểm thử bản dựng trong dist/ bằng Chromium thật. Thêm --gpu để bật WebGPU giả lập (SwiftShader)."""
import functools, hashlib, http.server, io, json, os, struct, sys, threading, zipfile, zlib
from playwright.sync_api import sync_playwright

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')  # giống GitHub Pages
        super().end_headers()
    def log_message(self, *a): pass

class Swap(Handler):
    """Máy chủ cho trình duyệt giữ tệp 10 phút như GitHub Pages. Bật new thì thay AI mà tên tệp vẫn cũ, giống lúc vừa đăng bản mới."""
    new, OLD, NEW = False, 'cunet-noise0_scale2x.onnx', 'cunet-noise1_scale2x.onnx'
    def end_headers(self):
        self.send_header('Cache-Control', 'max-age=600'); super().end_headers()
    def translate_path(self, path):
        return super().translate_path(path.replace(self.OLD, self.NEW) if Swap.new else path)
    def do_GET(self):
        if not self.path.startswith('/models.lock.json'): return super().do_GET()
        lock = json.loads(open('dist/models.lock.json', encoding='utf-8').read())
        if Swap.new: next(m for m in lock['models'] if m['file'] == self.OLD)['sha256'] = hashlib.sha256(open('dist/' + self.NEW, 'rb').read()).hexdigest()
        body = json.dumps(lock).encode(); self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

def serve(port, handler=Handler):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(handler, directory='dist'))
    threading.Thread(target=s.serve_forever, daemon=True).start()

http.server.ThreadingHTTPServer.handle_error = lambda *a: None  # trình duyệt ngắt tải giữa chừng khi bấm dừng
serve(8098); serve(8099); serve(8100, Swap)
URL, GPU = 'http://127.0.0.1:8098/', '--gpu' in sys.argv
FLAGS = ['--no-sandbox'] + (['--enable-unsafe-webgpu', '--enable-features=Vulkan', '--use-vulkan=swiftshader', '--use-angle=vulkan', '--ignore-gpu-blocklist'] if GPU else [])

def png(w, h, px):
    raw = b''.join(b'\0' + b''.join(bytes(px(x, y)) for x in range(w)) for y in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

noise = lambda x, y: ((x * 37 + y * 11) % 256, (x * 5 + y * 53) % 256, (x * y) % 256, 255)
def halftone(x, y):  # màu đỏ phủ chấm mực đen nghiêng 45 độ, một nét dọc đen, mép phải trong suốt
    if x >= 212: return (0, 0, 0, 0)
    if 107 <= x <= 113: return (12, 10, 10, 255)
    u, v = ((x + y) / 4.1) % 1 - .5, ((x - y) / 4.1) % 1 - .5
    return (10, 5, 5, 255) if abs(u) + abs(v) < .42 else (225, 60, 50, 255)
def faint(x, y, k=9):  # chấm rất nhạt nằm cạnh nét mực đậm: nét át gần hết năng lượng, k=0 thì chỉ còn nét
    a, b = abs((x + y * y / 160) % 64 - 32), abs((y - x / 3) % 90 - 45); ink = min(1, max(0, 5 - a, 4 - b))
    d = k if ((x + y) / 4) % 1 < .5 and ((x - y) / 4) % 1 < .5 else -k
    return (*[round((c + d) * (1 - ink) + 8 * ink) for c in (225, 170, 140)], 255)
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
    def upload(p, *files):
        p.set_input_files('[data-r=file]', [dict(name=n, mimeType=m, buffer=b) for b, n, m in ((*f, 'image/png')[:3] for f in files)])
    def only(p, data, name):  # bỏ hết ảnh cũ rồi mở đúng một ảnh
        while p.locator('.ku-rm').count(): p.locator('.ku-rm').first.click(); p.wait_for_timeout(60)
        upload(p, (data, name)); p.wait_for_function("n=>document.querySelector('[data-r=name]').textContent==n&&!document.querySelector('.ku-set').hidden", arg=name)
    states = lambda p: p.eval_on_selector_all('.ku-list li:not(.add)', "L=>L.map(x=>x.className.replace(' on',''))")
    jpeg = lambda p, w, h, q: bytes(p.evaluate("""async([w,h,q])=>{const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');for(let i=0;i<60;i++){g.fillStyle=`hsl(${i*47} 70% ${30+i%50}%)`;g.beginPath();g.arc(i*37%w,i*53%h,8+i%23,0,7);g.fill()}
      const b=await new Promise(o=>c.toBlob(o,'image/jpeg',q/100));return [...new Uint8Array(await b.arrayBuffer())]}""", [w, h, q]))
    def choose(p, k, v): p.click(f'[data-seg={k}] [data-v="{v}"]')
    def run(p, timeout=180000):
        p.click('[data-a=run]')
        p.wait_for_function("document.querySelector('[data-r=pr]').hidden && document.querySelector('[data-r=msg]').textContent", timeout=timeout)
        return r(p, 'msg').inner_text()
    def saved(p, kind='save'):
        with p.expect_download() as d: p.click(f'[data-a={kind}]')
        return d.value.suggested_filename, open(d.value.path(), 'rb').read()
    size = lambda b: struct.unpack('>II', b[16:24])

    for w in (320, 360, 390, 768, 1024, 1363):
        p = page(w); p.click('[data-a=sample]'); p.wait_for_selector('.ku-set:not([hidden])'); p.wait_for_timeout(200)
        assert p.evaluate('document.documentElement.scrollWidth') <= w, w
        p.context.close()
    print('Bề rộng: đạt')

    p = page(390)
    upload(p, (b'khong phai anh', 'a.txt', 'text/plain')); p.wait_for_function("document.querySelector('[data-r=err]').textContent"); assert 'không phải ảnh' in r(p, 'err').inner_text()
    upload(p, (b'hong', 'a.png')); p.wait_for_function("document.querySelector('[data-r=err]').textContent.includes('Không mở được')")
    only(p, png(41, 31, noise), 'thử.png')
    r(p, 'backend').evaluate("e=>{e.closest('details').open=true}"); p.select_option('[data-r=backend]', 'cpu')
    choose(p, 'quality', 'lite'); m = run(p); print('Nhẹ 2x:', m); assert m.startswith('Xong')
    name, data = saved(p); assert name == 'thử-2x.png' and size(data) == (82, 62), (name, size(data))
    p.select_option('[data-r=fmt]', 'webp'); name, data = saved(p); assert name == 'thử-2x.webp' and data[8:12] == b'WEBP'
    p.select_option('[data-r=fmt]', 'jpg'); name, data = saved(p); assert name == 'thử-2x.jpg' and data[:3] == b'\xff\xd8\xff'; p.select_option('[data-r=fmt]', 'png')
    onnx = lambda: len([u for _, u in net if '.onnx' in u]); n = onnx(); assert n; m = run(p); assert onnx() == n, 'phải dùng lại AI đã tải'
    p.check('[data-r=cmp]'); assert r(p, 'prev').is_visible(); p.uncheck('[data-r=cmp]')
    p.focus('[data-r=div]'); p.keyboard.press('End'); assert r(p, 'div').get_attribute('aria-valuenow') == '100'
    print('Tải về, dùng lại AI, so sánh, bàn phím: đạt')

    only(p, png(48, 40, disc), 'trong suốt.png')
    assert run(p).startswith('Xong')
    a = p.evaluate("()=>{const c=document.querySelector('[data-r=after]'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,at=(x,y)=>[...d.slice(4*(y*c.width+x),4*(y*c.width+x)+4)];let dark=0;for(let i=0;i<d.length;i+=4)if(d[i+3]>40&&d[i]<150)dark++;return [c.width,c.height,at(2,2),at(48,40),dark]}")
    print('Nền trong suốt:', a); assert a[:2] == [96, 80] and a[2][3] == 0 and a[3][3] == 255 and abs(a[3][0] - 220) < 14 and a[4] == 0, 'không được có viền đen'

    only(p, png(41, 31, noise), 'b.png')
    for prof, lv in (('ink', 1), ('art', 2), ('art', 3)): choose(p, 'profile', prof); choose(p, 'noise', lv); m = run(p); print(prof, lv, m); assert m.startswith('Xong')
    for prof in ('scan', 'photo'):
        choose(p, 'profile', prof); choose(p, 'noise', 'auto'); assert p.locator('[data-seg=quality] [data-v=lite]').is_disabled(); m = run(p); print(prof + ':', m); assert m.startswith('Xong')
    choose(p, 'profile', 'art'); choose(p, 'noise', 0); choose(p, 'scale', 4); m = run(p); print('4x:', m); assert m.startswith('Xong')
    name, data = saved(p); assert name == 'b-4x.png' and size(data) == (164, 124)
    choose(p, 'scale', 2); choose(p, 'quality', 'best'); have = p.evaluate("async()=>(await(await fetch('models.lock.json')).json()).models.map(m=>m.id)")
    m = run(p); print('Đẹp nhất' + (' (V3)' if 'v3-2x' in have else ' (Art, bản dựng này không có V3)') + ':', m); assert m.startswith('Xong')

    p.click('[data-a=run]'); p.wait_for_selector('[data-r=pr]:not([hidden])'); p.click('[data-a=run]'); p.wait_for_function("document.querySelector('[data-r=msg]').textContent=='Đã dừng.'"); assert states(p) == ['done'] and r(p, 'done').is_visible(), 'dừng khi chạy lại thì giữ kết quả cũ'
    only(p, png(41, 31, noise), 'd.png')
    p.click('[data-a=run]'); p.wait_for_selector('[data-r=pr]:not([hidden])'); p.click('[data-a=run]'); p.wait_for_function("document.querySelector('[data-r=msg]').textContent=='Đã dừng.'"); assert r(p, 'done').is_hidden()

    # Tự chọn theo từng ảnh
    choose(p, 'scale', 2); choose(p, 'profile', 'auto'); choose(p, 'noise', 'auto'); choose(p, 'quality', 'lite'); est = lambda: r(p, 'est').inner_text()
    for q, want in ((97, 'không khử nhiễu'), (85, 'khử nhiễu nhẹ'), (60, 'khử nhiễu vừa'), (30, 'khử nhiễu mạnh')):
        only(p, jpeg(p, 120, 90, q), f'q{q}.jpg'); p.wait_for_timeout(150); assert want in est(), (q, est())
    only(p, png(160, 120, lambda x, y: (0, 0, 0, 255) if (x // 6 + y // 9) % 5 == 0 else (255, 255, 255, 255)), 'manga.png'); p.wait_for_timeout(150); assert 'Manga, chữ' in est(), est()
    print('Tự chọn mức khử nhiễu và loại ảnh: đạt')

    # Lưới chấm: tự nhận ra, xóa được chấm mà giữ màu, giữ nét và giữ nền trong suốt; ảnh thường và manga đen trắng thì để yên
    choose(p, 'noise', 0); only(p, png(220, 180, halftone), 'chấm.png'); p.wait_for_timeout(150); assert 'xóa lưới chấm' in est(), est()
    choose(p, 'dots', 0); p.wait_for_timeout(150); assert 'xóa lưới chấm' not in est(); choose(p, 'dots', 'auto')
    m = run(p); print('Ảnh có chấm:', m); assert m.startswith('Xong')
    look = """()=>{const c=document.querySelector('[data-r=after]'),W=c.width,d=c.getContext('2d').getImageData(0,0,W,c.height).data,s=W/220,A=[0,0,0];let n=0,v=0,q=0;for(let y=20*s;y<150*s;y++)for(let x=20*s;x<90*s;x++){const i=4*(y*W+x),l=(d[i]+d[i+1]+d[i+2])/3;for(let k=0;k<3;k++)A[k]+=d[i+k];v+=l;q+=l*l;n++}
      const at=(x,y)=>[...d.slice(4*(y*s*W+x*s),4*(y*s*W+x*s)+4)];return {mau:A.map(a=>Math.round(a/n)),gon:+Math.sqrt(q/n-(v/n)**2).toFixed(1),net:at(110,90),trong:at(216,90)[3]}}"""
    a = p.evaluate(look); choose(p, 'dots', 0); run(p); b = p.evaluate(look); print('Xóa chấm:', a, '| giữ chấm:', b)
    assert a['gon'] < 4 < 25 < b['gon'] and max(abs(x - y) for x, y in zip(a['mau'], b['mau'])) < 12 and max(a['net'][:3]) < 70 and a['trong'] == 0; choose(p, 'dots', 'auto')
    only(p, png(220, 180, lambda x, y: (*[halftone(x, y)[0]] * 3, 255)), 'manga chấm.png'); p.wait_for_timeout(150); assert 'xóa lưới chấm' not in est(), est()
    only(p, png(256, 256, faint), 'chấm nhạt.png'); p.wait_for_timeout(150); assert 'xóa lưới chấm' in est(), est()
    only(p, png(256, 256, lambda x, y: faint(x, y, 0)), 'nét đậm.png'); p.wait_for_timeout(150); assert 'xóa lưới chấm' not in est(), est()
    only(p, png(41, 31, noise), 'e.png'); p.wait_for_timeout(150); assert 'xóa lưới chấm' not in est(), est(); choose(p, 'noise', 'auto'); print('Tự nhận ra lưới chấm đậm và nhạt, để yên ảnh thường và ảnh đen trắng: đạt')

    # Vẽ lại nét: tự bật khi ảnh nén nát hoặc có chấm, để yên ảnh sạch và manga; mép nét dốc hơn mà không sinh màu mới, chỗ phẳng và nền trong suốt giữ nguyên
    for f, on in ((jpeg(p, 120, 90, 60), True), (jpeg(p, 120, 90, 97), False), (png(220, 180, halftone), True), (png(160, 120, lambda x, y: (0, 0, 0, 255) if (x // 6 + y // 9) % 5 == 0 else (255, 255, 255, 255)), False)):
        only(p, f, f'nét{len(f)}.png'); p.wait_for_timeout(150); assert ('vẽ lại nét' in est()) == on, (on, est())
    d = p.evaluate("""async()=>{const w=300,h=240,d=new ImageData(w,h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=4*(y*w+x),v=Math.min(1,Math.max(0,(Math.abs((x+y*.4)%60-30)-3)/3));d.data[i]=30+200*v;d.data[i+1]=20+150*v;d.data[i+2]=20+120*v;d.data[i+3]=x>280?0:255}
      const E=KUEngine.create('./'),go=(lines,workers)=>E.run(d,{scale:2,quality:'lite',noise:1,backend:'cpu',workers,lines}).then(r=>r.out),A=await go(0,2),B=await go(1,2),C=await go(2,1),D=await go(2,3),r={x:90,y:70,w:100,h:90},P=(await E.sample(d,r,{scale:2,quality:'lite',noise:1,backend:'cpu',lines:2})).out;
      let stop='';const t=E.run(d,{scale:2,quality:'lite',noise:1,backend:'cpu',lines:1,onStage:s=>s==='lines'&&setTimeout(()=>E.cancel())}).catch(e=>e.name);stop=await t;const again=(await go(1,2)).data.every((v,i)=>v===B.data[i]);E.dispose()
      const dốc=o=>{let s=0;for(let y=40;y<440;y++){let m=0;for(let x=40;x<500;x++)m=Math.max(m,Math.abs(o.data[4*(y*600+x+1)+1]-o.data[4*(y*600+x)+1]));s+=m}return Math.round(s/400)},range=o=>{let a=255,b=0;for(let y=20;y<460;y++)for(let x=20;x<540;x++){const v=o.data[4*(y*600+x)+1];a=Math.min(a,v);b=Math.max(b,v)}return [a,b]}
      let seam=0,alpha=0,part=0;for(let i=0;i<C.data.length;i++)seam=Math.max(seam,Math.abs(C.data[i]-D.data[i]));for(let i=3;i<A.data.length;i+=4)alpha=Math.max(alpha,Math.abs(A.data[i]-C.data[i]));for(let y=16;y<164;y++)for(let x=16;x<184;x++)for(let k=0;k<3;k++)part+=Math.abs(P.data[4*(y*200+x)+k]-D.data[4*((y+140)*600+x+180)+k])/(148*168*3);
      const one=await new Promise(o=>{const k=new Worker('worker.js');k.onmessage=e=>{k.terminate();o(e.data.px)};k.postMessage({type:'lines',id:0,data:A.data.slice(),w:600,h:480,from:0,rows:480,scale:2,level:2})});let whole=0;for(let i=0;i<C.data.length;i++)whole=Math.max(whole,Math.abs(C.data[i]-one[i]))
      return {doc:[A,B,C].map(dốc),khoang:[A,B,C].map(range),seam,whole,alpha,part:+part.toFixed(2),stop,again}}""")
    print('Vẽ lại nét (không, vừa, mạnh):', d); assert d['doc'][0] * 1.15 < d['doc'][1] <= d['doc'][2] and d['seam'] == d['whole'] == d['alpha'] == 0 and d['part'] < 1 and d['stop'] == 'Cancelled' and d['again']
    assert all(lo >= d['khoang'][0][0] - 1 and hi <= d['khoang'][0][1] + 1 for lo, hi in d['khoang'][1:]), 'không được sinh viền sáng hơn hoặc tối hơn ảnh'
    only(p, png(41, 31, noise), 'g.png')

    # Nét gọn (AI Kenrori, 4 lần): chỉ mở khi dùng được, trang đen trắng tự về AI cũ, xóa sạch chấm mà giữ màu, nét và nền trong suốt; chia luồng không đổi kết quả
    seg = lambda v: p.locator(f'[data-seg=quality] [data-v={v}]'); picked = lambda: p.eval_on_selector('[data-seg=quality] [aria-checked=true]', 'b=>b.dataset.v')
    assert seg('gop').is_disabled(); choose(p, 'scale', 4); p.wait_for_timeout(100); assert seg('lite').is_disabled(); choose(p, 'quality', 'gop'); p.wait_for_timeout(100); assert picked() == 'gop'
    for f, on in ((png(160, 120, lambda x, y: (0, 0, 0, 255) if (x // 6 + y // 9) % 5 == 0 else (255, 255, 255, 255)), False), (png(220, 180, lambda x, y: (*[halftone(x, y)[0]] * 3, 255)), False), (jpeg(p, 120, 90, 60), True)):
        only(p, f, f'gọn{len(f)}.png'); p.wait_for_timeout(150); assert ('nét gọn' in est()) == on, (on, est())
    for k, v in (('dots', 0), ('profile', 'photo'), ('profile', 'ink')): choose(p, k, v); p.wait_for_timeout(100); assert seg('gop').is_disabled() and picked() == 'best' and 'nét gọn' not in est(), k; choose(p, k, 'auto')
    choose(p, 'scale', 2); p.wait_for_timeout(100); assert picked() == 'best' and 'nét gọn' not in est(); choose(p, 'scale', 4)
    only(p, png(160, 70, lambda x, y: halftone(x + 60, y)), 'gọn.png'); p.wait_for_timeout(150); assert 'nét gọn' in est(); m = run(p); name, data = saved(p); assert m.startswith('Xong') and name == 'gọn-4x.png' and size(data) == (640, 280), (m, name)
    a = p.evaluate("""async()=>{const d=document.querySelector('[data-r=after]').getContext('2d').getImageData(0,0,640,280).data,L=(x,y)=>{const i=4*(y*640+x);return (d[i]+d[i+1]+d[i+2])/3},I=new Float64Array(641*281),A=[0,0,0],B=[0,0,0];let n=0,m=0,q=0
      for(let y=0;y<280;y++)for(let x=0;x<640;x++)I[(y+1)*641+x+1]=L(x,y)+I[y*641+x+1]+I[(y+1)*641+x]-I[y*641+x];const box=(x,y,r)=>(I[(y+r+1)*641+x+r+1]-I[(y-r)*641+x+r+1]-I[(y+r+1)*641+x-r]+I[(y-r)*641+x-r])/(2*r+1)**2
      for(let y=40;y<240;y++)for(let x=24;x<160;x++){for(let k=0;k<3;k++)A[k]+=d[4*(y*640+x)+k];q+=(L(x,y)-box(x,y,16))**2;n++}
      const src=document.querySelector('[data-r=before]').getContext('2d').getImageData(0,0,160,70);for(let y=10;y<60;y++)for(let x=6;x<40;x++){for(let k=0;k<3;k++)B[k]+=src.data[4*(y*160+x)+k];m++}
      const E=KUEngine.create('./'),go=async workers=>{const r=await E.run(src,{scale:4,quality:'gop',profile:'art',noise:0,backend:'cpu',workers});return [r.out.data,r.model.id]},[u,ai]=await go(1),[v]=await go(2);E.dispose();let w=0;for(let i=0;i<u.length;i++)w=Math.max(w,Math.abs(u[i]-v[i]))
      const at=(x,y)=>[...d.slice(4*(y*640+x),4*(y*640+x)+4)];return {mau:A.map(a=>Math.round(a/n)),goc:B.map(b=>Math.round(b/m)),sot:+Math.sqrt(q/n).toFixed(2),net:at(200,140),trong:at(628,140)[3],luong:w,ai}}""")
    # sot: chấm còn sót sau khi trừ màu đậm nhạt chậm có sẵn trong ảnh. Đo ngày 24/12/2026: ảnh gốc 50, xóa chấm rồi phóng bằng AI cũ 0,7
    print('Nét gọn 4x:', m, a); assert a['sot'] < 2 and max(abs(x - y) for x, y in zip(a['mau'], a['goc'])) < 12 and max(a['net'][:3]) < 70 and a['trong'] == 0 and a['luong'] == 0 and a['ai'] == 'gop-4x'
    choose(p, 'scale', 2); choose(p, 'quality', 'lite'); only(p, png(41, 31, noise), 'h.png')

    # Nhiều ảnh: tệp hỏng không làm hỏng cả lô, dừng giữa chừng rồi làm tiếp, ZIP đủ ảnh và tên không trùng
    p.locator('.ku-rm').first.click(); A, B = png(41, 31, noise), png(60, 44, noise)
    upload(p, (A, 'trang 1.png'), (b'hong', 'hong.png'), (B, 'trang 2.png'), (A, 'trang 1.png'), (B, 'Bìa.png')); p.wait_for_function("document.querySelectorAll('.ku-list li').length==5")
    p.wait_for_function("document.querySelector('[data-r=msg]').textContent.includes('hong.png')"); p.wait_for_timeout(200)
    p.click('[data-a=run]'); p.wait_for_function("document.querySelectorAll('.ku-list .done').length>=1", timeout=120000); p.click('[data-a=run]')
    p.wait_for_function("document.querySelector('[data-r=pr]').hidden"); n = states(p).count('done'); print('Dừng giữa lô:', states(p), r(p, 'msg').inner_text()); assert 1 <= n < 4 and 'còn lại' in p.locator('[data-a=run]').inner_text()
    print('Làm nốt:', run(p)); assert states(p) == ['done'] * 4, states(p)
    name, data = saved(p, 'zip'); z = zipfile.ZipFile(io.BytesIO(data)); got = {i.filename: size(z.read(i)) for i in z.infolist()}; print(name, got)
    assert z.testzip() is None and got == {'trang 1-2x.png': (82, 62), 'trang 2-2x.png': (120, 88), 'trang 1-2x (2).png': (82, 62), 'Bìa-2x.png': (120, 88)}, got
    choose(p, 'noise', 1); p.wait_for_timeout(200); assert states(p) == ['old'] * 4, 'đổi thiết lập thì ảnh cũ phải được đánh dấu'
    choose(p, 'noise', 'auto'); p.wait_for_timeout(200); assert states(p) == ['done'] * 4
    p.locator('.ku-list li').nth(3).locator('.ku-th').click(); p.wait_for_function("document.querySelector('[data-r=name]').textContent=='trang 1.png'"); assert r(p, 'after').evaluate('c=>[c.width,c.height]') == [82, 62]
    print('Nhiều ảnh và ZIP: đạt')

    # Thử một vùng: ra đúng phần đó của ảnh chạy đầy đủ (trừ rìa vì thiếu ảnh xung quanh)
    d = p.evaluate("""async()=>{const w=420,h=300,d=new ImageData(w,h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=4*(y*w+x);d.data[i]=128+90*Math.sin(x/9);d.data[i+1]=128+90*Math.sin(y/7);d.data[i+2]=128+80*Math.sin((x+y)/11);d.data[i+3]=255}
      const E=KUEngine.create('./'),o={scale:2,quality:'lite',noise:1,backend:'cpu'},r={x:101,y:63,w:160,h:120},s=(await E.sample(d,r,o)).out,f=(await E.run(d,o)).out;E.dispose();let m=0,t=0,n=0;for(let y=16;y<s.height-16;y++)for(let x=16;x<s.width-16;x++)for(let k=0;k<3;k++){const e=Math.abs(s.data[4*(y*s.width+x)+k]-f.data[4*((y+r.y*2)*f.width+x+r.x*2)+k]);m=Math.max(m,e);t+=e;n++}return [s.width,s.height,m,t/n]}""")
    print('Thử vùng so với cả ảnh (rộng, cao, lệch lớn nhất, lệch trung bình):', d); assert d[:2] == [320, 240] and d[3] < 1
    only(p, png(400, 300, lambda x, y: (x * 3 % 256, y * 5 % 256, (x + y) % 256, 255)), 'lớn.png')
    done = "document.querySelector('[data-r=pr]').hidden&&/Thử xong/.test(document.querySelector('[data-r=msg]').textContent)"
    p.click('[data-a=try]'); p.wait_for_function(done, timeout=120000); assert r(p, 'tnew').is_visible() and r(p, 'done').is_hidden() and r(p, 'cmpw').is_hidden()
    choose(p, 'noise', 3); p.click('[data-a=try]'); p.wait_for_function("document.querySelector('[data-r=pr]').hidden&&!document.querySelector('[data-r=cmpw]').hidden", timeout=120000)
    p.check('[data-r=cmp]'); assert r(p, 'told').is_visible() and 'không khử' in r(p, 'tl').inner_text() and 'mạnh' in r(p, 'tr').inner_text()
    print('Thử một vùng: đạt')
    # Toàn màn hình: chế độ của trình duyệt, và cách phủ kín trang cho máy không có (iPhone)
    BOX = """()=>{const q=s=>document.querySelector(s),b=q('[data-r=before]').getBoundingClientRect(),s=q('[data-r=stage]').getBoundingClientRect();return {full:q('.ku-view').classList.contains('full'),api:!!document.fullscreenElement,w:s.width,h:s.height,W:innerWidth,H:innerHeight,mid:[(s.x+s.width/2-b.x)/b.width,(s.y+s.height/2-b.y)/b.height],r:b.width/b.height,over:document.documentElement.style.overflow}}"""
    for way in ('api', 'css'):
        if way == 'css': p.evaluate("Element.prototype._rf=Element.prototype.requestFullscreen;Element.prototype.requestFullscreen=undefined")
        only(p, png(400, 300, lambda x, y: (x * 3 % 256, y * 5 % 256, (x + y) % 256, 255)), f'{way}.png'); assert r(p, 'z').is_disabled()
        bx = r(p, 'stage').bounding_box(); p.mouse.dblclick(bx['x'] + bx['width'] * .3, bx['y'] + bx['height'] * .3); p.wait_for_timeout(100); a = p.evaluate(BOX); assert r(p, 'z').is_enabled()
        p.click('[data-a=full]'); p.wait_for_selector('.ku-view.full'); p.wait_for_timeout(300); b = p.evaluate(BOX); print('Toàn màn hình', way, b)
        assert b['api'] == (way == 'api') and b['w'] == b['W'] and b['h'] > b['H'] * .8 and abs(b['r'] - 4 / 3) < .01 and max(abs(i - j) for i, j in zip(a['mid'], b['mid'])) < .08, (a, b)
        r(p, 'z').click(); p.wait_for_timeout(100); assert all(abs(v - .5) < .01 for v in p.evaluate(BOX)['mid']) and r(p, 'z').is_disabled(), 'về vừa khung thì ảnh nằm giữa'
        p.mouse.move(b['W'] / 2, b['H'] / 2); p.mouse.wheel(0, -300); p.wait_for_timeout(100); assert r(p, 'z').is_enabled(), 'toàn màn hình lăn chuột là phóng'
        p.click('[data-a=full]') if way == 'api' else p.keyboard.press('Escape'); p.wait_for_function("!document.querySelector('.ku-view').classList.contains('full')&&!document.fullscreenElement"); p.wait_for_timeout(150); e = p.evaluate(BOX); assert e['over'] == '' and e['w'] < e['W'], e
    assert p.evaluate("""()=>{const h=document.createElement('div');document.body.append(h);const k=KUpscaler.mount(h,{base:'./'});h.querySelector('.ku-view').hidden=false;h.querySelector('[data-a=full]').click();return new Promise(o=>setTimeout(()=>{const on=document.documentElement.style.overflow;k.dispose();h.remove();o([on,document.documentElement.style.overflow])},200))}""") == ['hidden', ''], 'gỡ công cụ lúc đang toàn màn hình phải trả trang lại như cũ'
    p.evaluate("Element.prototype.requestFullscreen=Element.prototype._rf;0"); print('Toàn màn hình: đạt')
    # Cách gắn cũ của web Kenrori vẫn chạy: open, busy, dispose, onSend
    old = p.evaluate("""async()=>{const h=document.createElement('div');document.body.append(h);let got;const k=KUpscaler.mount(h,{base:'./',onSend:(b,n)=>got=[b.type,n],sendLabel:'Gửi'});const c=document.createElement('canvas');c.width=30;c.height=24;c.getContext('2d').fillRect(4,4,9,9);
      await k.open(await new Promise(o=>c.toBlob(o)),'cũ.png');h.querySelector('[data-a=run]').click();const b=k.busy();while(k.busy())await new Promise(o=>setTimeout(o,100));await new Promise(o=>setTimeout(o,300));h.querySelector('[data-a=send]').click();for(let i=0;i<50&&!got;i++)await new Promise(o=>setTimeout(o,50));k.dispose();const n=h.childNodes.length;h.remove();return [b,got,n]}""")
    print('Cách gắn cũ:', old); assert old == [True, ['image/png', 'cũ-2x.png'], 0]; choose(p, 'noise', 0)
    p.evaluate("()=>caches.keys().then(k=>Promise.all(k.map(x=>caches.delete(x))))"); p.route('**/cunet-scale2x.onnx*', lambda x: x.fulfill(body=b'bad model')); choose(p, 'quality', 'lite')
    only(p, png(41, 31, noise), 'c.png'); m = run(p); print('Sai mã:', m); assert 'Sai mã' in m; print('Dừng, chặn AI sai mã: đạt')

    # Vừa dùng xong thì công cụ thay AI: phải tải đúng bản mới ngay, và bỏ bản cũ khỏi máy
    q = browser.new_context().new_page(); q.goto('http://127.0.0.1:8100/'); fresh = """async()=>{const g=document.createElement('canvas').getContext('2d');g.fillStyle='#a53';g.fillRect(4,4,20,20);const E=KUEngine.create('./')
      try{const r=await E.run(g.getImageData(0,0,40,32),{scale:2,quality:'lite',noise:1,backend:'cpu',workers:1}),c=await caches.open('kenrori-upscaler-v1');return [r.model.sha256.slice(0,16),(await c.keys()).map(k=>k.url).filter(u=>u.includes('cunet')).map(u=>u.split('?sha=')[1])]}catch(e){return e.message}finally{E.dispose()}}"""
    a = q.evaluate(fresh); Swap.new = True; b = q.evaluate(fresh); q.context.close(); print('Thay AI khi trình duyệt còn giữ bản cũ:', a, b)
    assert a[1] == [a[0]] and b[1] == [b[0]] and a[0] != b[0]; print('Thay AI cùng tên: đạt')
    # Ghép ô: chạy một luồng và hai luồng phải ra đúng một ảnh, kể cả khi nạp từ tên miền khác
    same = p.evaluate("""async()=>{const d=new ImageData(300,260);for(let i=0;i<d.data.length;i+=4){const x=(i/4)%300,y=i/1200|0;d.data[i]=128+90*Math.sin(x/9);d.data[i+1]=128+90*Math.sin(y/7);d.data[i+2]=(x*y)%255;d.data[i+3]=255}
      const go=async(base,n)=>{const E=KUEngine.create(base),r=await E.run(d,{scale:2,quality:'lite',noise:1,backend:'cpu',workers:n});E.dispose();return r.out.data};const a=await go('./',1),b=await go('http://127.0.0.1:8099/',2);let m=0;for(let i=0;i<a.length;i++)m=Math.max(m,Math.abs(a[i]-b[i]));return m}""")
    print('Chênh lệch 1 và 2 luồng, khác tên miền:', same); assert same == 0
    if GPU:
        p.unroute('**/cunet-scale2x.onnx*')
        print('GPU giả lập:', p.evaluate("""async()=>{const a=await navigator.gpu?.requestAdapter();if(!a)return 'không có';const d=new ImageData(60,50);for(let i=0;i<d.data.length;i++)d.data[i]=i%4==3?255:(i*7)%251;
          const go=async(backend,o={scale:2,quality:'lite'})=>{const st=[],E=KUEngine.create('./'),r=await E.run(d,{...o,noise:0,backend,gpuWait:240000,onStage:(s,g,m)=>st.push(s+(m?': '+m:''))});E.dispose();return [r,st]},[g,st]=await go('gpu'),[c]=await go('cpu'),G={scale:4,quality:'gop'},[g2,s2]=await go('gpu',G),[c2]=await go('cpu',G);let m=0,m2=0;for(let i=0;i<g2.out.data.length;i++)m2=Math.max(m2,Math.abs(g2.out.data[i]-c2.out.data[i]));for(let i=0;i<g.out.data.length;i++)m=Math.max(m,Math.abs(g.out.data[i]-c.out.data[i]));return {gpu:g.gpu,st,ms:Math.round(g.ms),'lệch so với CPU':m,'nét gọn':{gpu:g2.gpu,st:s2,ms:Math.round(g2.ms),'lệch so với CPU':m2}}}"""))
    print('Lỗi trang:', errors); assert not errors
    bad = [(m, u) for m, u in net if m != 'GET' or not u.startswith((URL, 'http://127.0.0.1:8099/', 'blob:', 'data:'))]
    assert not bad, bad
    print('ĐẠT')
