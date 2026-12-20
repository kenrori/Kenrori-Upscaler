import http.server,threading,functools,os,base64
from playwright.sync_api import sync_playwright
server=http.server.ThreadingHTTPServer(('127.0.0.1',8099),functools.partial(http.server.SimpleHTTPRequestHandler,directory='app'))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.getenv('CHROME'),args=['--no-sandbox','--enable-unsafe-webgpu','--enable-features=Vulkan','--use-vulkan=swiftshader','--use-angle=vulkan','--disable-vulkan-surface','--ignore-gpu-blocklist'])
 errors=[];net=[]
 def page(w):
  p=browser.new_page(viewport={'width':w,'height':900},is_mobile=w<800,has_touch=w<800)
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('request',lambda r:net.append((r.method,r.url)))
  p.on('console',lambda m:print(m.text[:120]) if m.type=='error' else None)
  p.goto('http://127.0.0.1:8099');p.wait_for_selector('#run:enabled')
  assert p.evaluate('document.documentElement.scrollWidth')<=w,w
  return p
 def upload(p,w,h,alpha=False):
  data=p.evaluate("""([w,h,alpha])=>{let c=document.createElement('canvas');c.width=w;c.height=h;let d=c.getContext('2d');if(!alpha){d.fillStyle='white';d.fillRect(0,0,w,h);d.fillStyle='black';d.fillText('Ổn!',3,16)}return c.toDataURL().split(',')[1]}""",[w,h,alpha])
  p.set_input_files('#file',dict(name='test.png',mimeType='image/png',buffer=base64.b64decode(data)))
  p.wait_for_function("([w,h])=>document.querySelector('#before').width===w&&document.querySelector('#before').height===h||document.querySelector('#hint').textContent.length>0",arg=[w,h])
 def process(p):
  p.click('#run');p.wait_for_function("document.querySelector('#run').textContent!='Hủy xử lý'",timeout=150000)
  print(p.inner_text('#details'))
 for w in [320,360,390,430,768,1024,1363]:
  p=page(w);p.close();print('width',w)
 p=page(390)
 upload(p,1001,1000);assert 'megapixel' in p.inner_text('#hint')
 p.click('#sample');p.wait_for_function("!document.querySelector('#hint').textContent")
 upload(p,39,33,True);process(p);assert 'trong suốt' in p.inner_text('#details')
 upload(p,41,31);p.select_option('#profile','ink')
 print('adapter',p.evaluate('async()=>!!(await navigator.gpu?.requestAdapter())'))
 process(p);assert p.is_enabled('#save')
 p.select_option('#backend','cpu');p.select_option('#model','0');process(p);assert p.is_enabled('#save')
 p.check('#compare');assert p.is_visible('#alternate');p.uncheck('#compare');assert p.is_visible('#before')
 p.click('#reset');assert p.is_hidden('#compare')
 p.route('**/v3-scale2x.onnx',lambda r:r.fulfill(body=b'bad model'))
 p.select_option('#backend','cpu');process(p);assert 'Sai mã' in p.inner_text('#details')
 print('Errors',errors);assert not errors
 assert all(m=='GET' and u.startswith(('http://127.0.0.1:8099/','blob:','data:')) for m,u in net)
 print('PASS')
