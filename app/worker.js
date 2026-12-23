/* Kenrori Upscaler P5 - luồng phụ: chạy AI trên từng ô ảnh và lọc sau khi ghép.
   Nhận: {type:"init",base,gpu,model,wasm} | {type:"tile",id,data,size,out,gray} | {type:"filter",...} */
let session = null, ort_ = null
const bound = (x, n) => Math.min(Math.max(x, 0), n - 1)
const mix = (a, b, t) => a + (b - a) * t

/* JPEG nén: làm mượt màu ở biên khối 8 px, không đổi độ sáng */
function deblock(out, s) {
  const { width: w, height: h, data: p } = out, stride = w * 4, N = 8 * s, a = 2 * s - 1, b = N - 2 * s
  const lum = i => p[i] * .299 + p[i + 1] * .587 + p[i + 2] * .114
  for (let y = s; y < h - s; y++) for (let x = s; x < w - s; x++) {
    if (x % N > a && x % N < b && y % N > a && y % N < b) continue
    const i = 4 * (w * y + x), l = lum(i); let r = 0, g = 0, bl = 0, n = 0
    for (const j of [i - 4 * s, i + 4 * s, i - s * stride, i + s * stride]) {
      const d = lum(j) - l; if (Math.abs(d) > 12) continue
      r += p[j] - d; g += p[j + 1] - d; bl += p[j + 2] - d; n++
    }
    if (n >= 3) { p[i] = mix(p[i], r / n, .35); p[i + 1] = mix(p[i + 1], g / n, .35); p[i + 2] = mix(p[i + 2], bl / n, .35) }
  }
}
/* Manga, chữ: bù lại phần tương phản của nét xám bị AI làm nhạt, giữ nguyên hình nét */
function ink(input, out, s) {
  const { width: w, height: h, data: p } = input, q = out.data, W = out.width, area = s * s
  const g = (x, y) => p[4 * (bound(y, h) * w + bound(x, w)) + 1]
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = (y * w + x) * 4
    if (Math.abs(p[i] - p[i + 1]) + Math.abs(p[i + 2] - p[i + 1]) > 12) continue
    const v = g(x, y), local = (g(x - 1, y) + g(x + 1, y) + g(x, y - 1) + g(x, y + 1)) * .25
    if (Math.abs(v - local) < 18) continue
    let sum = 0
    for (let b = 0; b < s; b++) for (let a = 0; a < s; a++) sum += q[4 * ((s * y + b) * W + s * x + a) + 1]
    const delta = v - sum / area
    if (Math.abs(delta) < 14 || delta * (v - local) <= 0) continue
    const c = Math.sign(delta) * Math.min(28, (Math.abs(delta) - 14) * .6)
    for (let b = 0; b < s; b++) for (let a = 0; a < s; a++) { const k = 4 * ((s * y + b) * W + s * x + a); q[k] += c; q[k + 1] += c; q[k + 2] += c }
  }
}

async function init({ base, gpu, model, wasm }) {
  importScripts(base + (gpu ? 'ort.webgpu.min.js' : 'ort.wasm.min.js'))
  ort_ = self.ort
  ort_.env.wasm.numThreads = 1
  ort_.env.wasm.wasmPaths = base
  if (wasm) ort_.env.wasm.wasmBinary = wasm
  session = await ort_.InferenceSession.create(new Uint8Array(model), { executionProviders: gpu ? ['webgpu', 'wasm'] : ['wasm'] })
  postMessage({ ready: true })
}
async function tile({ id, data, size, out, gray }) {
  const input = new ort_.Tensor('float32', data, [1, 3, size, size])
  const result = await session.run({ [session.inputNames[0]]: input }), t = result[session.outputNames[0]]
  const v = t.data, n = out * out
  if (t.dims.join() !== [1, 3, out, out].join() || !Number.isFinite(v[0]) || !Number.isFinite(v[v.length - 1])) throw Error('Đầu ra AI không hợp lệ')
  const px = new Uint8ClampedArray(gray ? n : n * 3)
  if (gray) for (let i = 0; i < n; i++) px[i] = (v[i] + v[n + i] + v[2 * n + i]) * 85
  else for (let i = 0; i < n; i++) { px[3 * i] = v[i] * 255; px[3 * i + 1] = v[n + i] * 255; px[3 * i + 2] = v[2 * n + i] * 255 }
  t.dispose()
  postMessage({ id, px }, [px.buffer])
}
onmessage = async ({ data }) => {
  try {
    if (data.type === 'init') await init(data)
    else if (data.type === 'tile') await tile(data)
    else if (data.type === 'filter') {
      if (data.profile === 'jpeg') deblock(data.out, data.scale)
      if (data.profile === 'ink') ink(data.input, data.out, data.scale)
      postMessage({ out: data.out }, [data.out.data.buffer])
    }
  } catch (e) { postMessage({ error: String(e && e.message || e).slice(0, 200), id: data.id }) }
}
