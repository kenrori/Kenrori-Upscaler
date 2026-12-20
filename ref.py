import http.server,threading,functools,base64,os
from pathlib import Path
from playwright.sync_api import sync_playwright
server=http.server.ThreadingHTTPServer(('127.0.0.1',8093),functools.partial(http.server.SimpleHTTPRequestHandler,directory='bench'))
threading.Thread(target=server.serve_forever,daemon=True).start()
def save(name,url):Path('results/'+name+'.png').write_bytes(base64.b64decode(url.split(',')[1]))
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME'),args=['--no-sandbox'])
 for arch in ['swin_unet_v3','swin_unet']:
  for method in ['scale2x','noise0_scale2x']:
   p=b.new_page();p.on('console',lambda m:print(m.text[:450]));p.goto('http://127.0.0.1:8093')
   for id in ['manga','jpeg','anime']:
    hi,lo=p.evaluate('id=>fixture(id)',id);save(id+'-hi',hi);save(id+'-lo',lo)
    try:save(id+'-'+arch+'-'+method,p.evaluate('a=>reference(...a)',[lo,arch,method]))
    except Exception as e:print(e);break
   p.close()
