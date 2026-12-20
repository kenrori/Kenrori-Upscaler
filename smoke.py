import http.server,threading,functools
server=http.server.ThreadingHTTPServer(("127.0.0.1",8096),functools.partial(http.server.SimpleHTTPRequestHandler,directory="app"))
threading.Thread(target=server.serve_forever,daemon=True).start()
from playwright.sync_api import sync_playwright
import time,struct
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=__import__('os').getenv('CHROME'),args=['--no-sandbox'])
 for i,w in enumerate([390,1363]):
  p=browser.new_page(viewport={'width':w,'height':950})
  p.on('pageerror',lambda e:print(e))
  p.on('console',lambda m:print(m.text[:180]))
  p.on('request',lambda r:print(r.method,r.url[:60]))
  p.goto('http://127.0.0.1:8096')
  p.wait_for_selector('#run:enabled')
  assert p.evaluate('document.documentElement.scrollWidth')<=w
  if i:p.locator('#noise button').nth(1).click()
  p.select_option("#backend","cpu");p.select_option("#model","0");p.click('#run');p.click('#run');assert p.inner_text('#details')=='Đã hủy'
  start=time.time();p.click('#run')
  p.wait_for_function("!document.querySelector('#save').disabled || document.querySelector('#run').textContent!='Hủy xử lý'",timeout=240000)
  print(p.inner_text('#details'),time.time()-start,flush=True)
  assert p.is_enabled('#save')
  with p.expect_download() as dl:p.click('#save')
  name=['Kenrori-Net.png','Kenrori-Nhe.png'][i]
  dl.value.save_as('./'+name)
  assert struct.unpack('>II',open('./'+name,'rb').read(24)[16:])==(768,512)
  p.locator('#split').fill('50')
  p.locator('#stage').screenshot(path='./So-sanh-'+str(i)+'.png')
  p.click('#reset');assert p.is_disabled('#save')
  p.close()
