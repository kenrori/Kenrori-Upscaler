import os,base64,threading,http.server,functools
from pathlib import Path
from playwright.sync_api import sync_playwright
server=http.server.ThreadingHTTPServer(('127.0.0.1',8094),functools.partial(http.server.SimpleHTTPRequestHandler,directory='app'))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME'),args=['--no-sandbox'])
 p=b.new_page();p.goto('http://127.0.0.1:8094')
 for small in [False,True]:
  for id,mode,profile in [('manga',2,'ink'),('jpeg',3,'jpeg'),('anime',2,'art'),('manga',2,'art'),('jpeg',3,'art'),('anime',0,'art')]:
   url='data:image/png;base64,'+base64.b64encode(Path('results/'+id+'-lo.png').read_bytes()).decode()
   path='results/'+id+'-P2-'+str(mode)+'-'+profile+('-mobile' if small else '-pc')+'.png'
   value=p.evaluate("""async ([url,mode,profile,small])=>{
     let im=new Image;im.src=url;await im.decode()
     let c=document.createElement('canvas');c.width=192;c.height=112;let d=c.getContext('2d');d.drawImage(im,0,0)
     const input=d.getImageData(0,0,192,112)
     return new Promise((resolve,reject)=>{
     let worker=new Worker('worker.js');worker.onerror=e=>reject(e.message)
     worker.onmessage=({data})=>{if(data.error)reject(data.error)
      if(data.out){worker.terminate();c.width=384;c.height=224;d.putImageData(data.out,0,0);resolve(c.toDataURL())}}
     worker.postMessage({input,mode,profile,small})})
   }""",[url,mode,profile,small])
   Path(path).write_bytes(base64.b64decode(value.split(',')[1]));print(path)
