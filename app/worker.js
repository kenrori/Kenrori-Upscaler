const bound=(x,n)=>Math.min(Math.max(x,0),n-1)
const mix=(a,b,t)=>a+(b-a)*t
// Smooth chroma, not luminance, near JPEG block borders with similar brightness.
function deblock(out){
 const {width:w,height:h,data:p}=out
 const stride=w*4
 const lum=i=>(p[i]*.299+p[i+1]*.587+p[i+2]*.114)
 for(let y=2;y<h-2;y++)for(let x=2;x<w-2;x++){
  if(x%16>3&&x%16<12&&y%16>3&&y%16<12)continue
  const i=4*(w*y+x),l=lum(i)
  let r=0,g=0,b=0,n=0
  for(const j of [i-8,i+8,i-2*stride,i+2*stride]){
   const diff=lum(j)-l
   if(Math.abs(diff)>12)continue
   r+=p[j]-diff;g+=p[j+1]-diff;b+=p[j+2]-diff;n++
  }
  if(n>=3){p[i]=mix(p[i],r/n,.35);p[i+1]=mix(p[i+1],g/n,.35);p[i+2]=mix(p[i+2],b/n,.35)}
 }
}
// Back-project only missing contrast. Preserve the model's subpixel geometry.
function ink(input,out){
 const {width:w,height:h,data:p}=input,q=out.data
 const g=(x,y)=>p[4*(bound(y,h)*w+bound(x,w))+1]
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const i=(y*w+x)*4
  if(Math.abs(p[i]-p[i+1])+Math.abs(p[i+2]-p[i+1])>12)continue
  const v=g(x,y),local=(g(x-1,y)+g(x+1,y)+g(x,y-1)+g(x,y+1))*.25
  if(Math.abs(v-local)<18)continue
  const a=4*(2*y*out.width+2*x),b=a+4*out.width
  const delta=v-(q[a+1]+q[a+5]+q[b+1]+q[b+5])*.25
  if(Math.abs(delta)<14||delta*(v-local)<=0)continue
  const change=Math.sign(delta)*Math.min(28,(Math.abs(delta)-14)*.6)
  for(const j of [a,a+4,b,b+4])for(let c=0;c<3;c++)q[j+c]+=change
 }
}
onmessage=async({data:{input,mode,gpu,small,profile}})=>{
 try {
  if(gpu && (!navigator.gpu||!await navigator.gpu.requestAdapter()))throw Error('WebGPU không khả dụng')
  importScripts(gpu?'ort.webgpu.min.js':'ort.wasm.min.js')
  ort.env.wasm.numThreads=1
  const manifest=await (await fetch('models.lock.json')).json()
  const m=manifest.models[mode]
  if(m.status!=='test-approved')throw Error('Model chưa được duyệt thử')
  const bytes=await (await fetch(m.file)).arrayBuffer()
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('')
  if(hash!==m.sha256)throw Error('Sai mã kiểm tra model')
  const session=await ort.InferenceSession.create(new Uint8Array(bytes),{executionProviders:gpu?['webgpu','wasm']:['wasm']})
  const {width:w,height:h,data:p}=input

  const out=new ImageData(2*w,2*h)
  const tile=mode>=2?(small?96:160):(small?112:160)
  const side=tile*2-32,step=tile-24,area=tile*tile
  const rgb=new Float32Array(area*3)
  const count=n=>Math.max(1,Math.ceil((n-8)/step))
  let done=0,total=count(w)*count(h)
  for(let y=0;y<count(h)*step;y+=step)for(let x=0;x<count(w)*step;x+=step){
   for(let j=0;j<tile;j++)for(let i=0;i<tile;i++){
    const at=4*(bound(j+y-8,h)*w+bound(i+x-8,w))
    for(let c=0;c<3;c++)rgb[c*area+j*tile+i]=p[at+c]/255
   }
   const result=await session.run({[session.inputNames[0]]:new ort.Tensor('float32',rgb,[1,3,tile,tile])})
   const t=result[session.outputNames[0]]
   if(t.dims.join()!=[1,3,side,side].join()||!Number.isFinite(t.data[0]))throw Error('Đầu ra AI không hợp lệ')
   // Feather the 16 output pixels shared by adjacent tiles.
   for(let j=0;j<Math.min(side,2*(h-y));j++)for(let i=0;i<Math.min(side,2*(w-x));i++){
    const at=4*((2*y+j)*2*w+2*x+i)
    const weight=(x?Math.min(1,(i+1)/17):1)*(y?Math.min(1,(j+1)/17):1)
    for(let c=0;c<3;c++)out.data[at+c]=mix(out.data[at+c],255*t.data[c*side*side+j*side+i],weight)
    out.data[at+3]=255
   }
   t.dispose()
   postMessage({done:++done,total,tile})
  }
  await session.release()
  if(profile==='jpeg')deblock(out)
  if(profile==='ink')ink(input,out)
  postMessage({out},[out.data.buffer])
 }catch(e){postMessage({error:String(e.message).slice(0,200)})}
}
