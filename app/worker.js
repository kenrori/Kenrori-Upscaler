/* Kenrori Upscaler P5 - luồng phụ: chạy AI trên từng ô ảnh và lọc sau khi ghép.
   Nhận: {type:"init",base,gpu,model,wasm} | {type:"tile",id,data,size,out,gray} | {type:"filter",...} | {type:"lines",id,data,w,h,from,rows,scale,level} */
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

/* Vẽ lại nét cho đỡ mờ, không dùng AI. Vuốt dọc theo đường nét cho hết gợn, dồn điểm ảnh về hai phía mép nét, tăng tương phản
   nhưng chặn trong khoảng sáng tối quanh đó để không sinh viền trắng, rồi khử răng cưa. Chỗ ít tương phản (da, khói, nền) để nguyên.
   Các số đo theo ảnh phóng 4 lần, f đổi sang mức phóng khác. Trả về các dòng from..from+rows của dải ảnh. */
function gauss(src, dst, w, h, sig, T) {
  const r = Math.max(1, Math.ceil(2.6 * sig)), k = new Float32Array(r + 1); let sum = 0
  for (let i = 0; i <= r; i++) { k[i] = Math.exp(-i * i / 2 / sig / sig); sum += i ? 2 * k[i] : k[i] }
  for (let i = 0; i <= r; i++) k[i] /= sum
  const row = new Float32Array(w + 2 * r), k0 = k[0]
  for (let y = 0; y < h; y++) {
    const o = y * w; row.fill(src[o], 0, r); row.set(src.subarray(o, o + w), r); row.fill(src[o + w - 1], r + w)
    for (let x = 0; x < w; x++) { let v = row[x + r] * k0; for (let i = 1; i <= r; i++) v += (row[x + r - i] + row[x + r + i]) * k[i]; T[o + x] = v }
  }
  for (let y = 0; y < h; y++) {
    const o = y * w; for (let x = 0; x < w; x++) dst[o + x] = T[o + x] * k0
    for (let i = 1; i <= r; i++) { const a = Math.max(0, y - i) * w, b = Math.min(h - 1, y + i) * w, q = k[i]; for (let x = 0; x < w; x++) dst[o + x] += (T[a + x] + T[b + x]) * q }
  }
  return dst
}
/* Sáng nhất (dir 1) hoặc tối nhất (dir -1) trong ô vuông bán kính r */
function reach(src, dst, w, h, r, dir) {
  const n = 2 * r + 1, H = h + 2 * r, B = new Float32Array(H * w), row = new Float32Array(w + 2 * r)
  const join = (A, len, d) => { for (let i = 0; i + d < len; i++) { const v = A[i + d]; if ((v - A[i]) * dir > 0) A[i] = v } }
  for (let y = 0; y < h; y++) {
    const o = y * w; row.fill(src[o], 0, r); row.set(src.subarray(o, o + w), r); row.fill(src[o + w - 1], r + w)
    let L = 1; for (; 2 * L <= n; L *= 2) join(row, w + 2 * r, L); if (n > L) join(row, w + 2 * r, n - L)
    B.set(row.subarray(0, w), (y + r) * w)
  }
  for (let y = 0; y < r; y++) { B.copyWithin(y * w, r * w, (r + 1) * w); B.copyWithin((r + h + y) * w, (r + h - 1) * w, (r + h) * w) }
  let L = 1; for (; 2 * L <= n; L *= 2) join(B, H * w, L * w); if (n > L) join(B, H * w, (n - L) * w)
  dst.set(B.subarray(0, w * h)); return dst
}
const LINE = { 1: [14, 1, .45], 2: [25, 2, .42] } // lực dồn mép, lực tương phản, độ mịn mép
function redraw({ data, w: W, h: H, from, rows, scale, level }) {
  const f = scale / 4, M = 36 * f, C = 256, [K, A, aa] = LINE[level] || LINE[1], out = data.slice(4 * W * from, 4 * W * (from + rows))
  const F = () => new Float32Array((C + 2 * M) * H), T = F(), y0 = F(), Y = F(), t = F(), a = F(), b = F(), c = F(), hi = F(), lo = F(), P = [F(), F(), F()], Q = [F(), F(), F()], cap = 1.5 * f, reach5 = Math.round(5 * f + .4)
  for (let X = 0; X < W; X += C) {
    const x0 = Math.max(0, X - M), w = Math.min(W, X + C + M) - x0, n = w * H
    const luma = (p, d) => { for (let i = 0; i < n; i++) d[i] = p[0][i] * .299 + p[1][i] * .587 + p[2][i] * .114 }
    for (let y = 0; y < H; y++) for (let x = 0; x < w; x++) { const i = y * w + x, j = 4 * (y * W + x0 + x); P[0][i] = data[j]; P[1][i] = data[j + 1]; P[2][i] = data[j + 2] }
    // Chỗ nào có tương phản như nét thì mới sửa
    luma(P, y0); gauss(y0, Y, w, H, f, T); const r7 = Math.round(7 * f + .4); reach(Y, hi, w, H, r7, 1); reach(Y, lo, w, H, r7, -1)
    let any = false; for (let i = 0; i < n; i++) { const v = (hi[i] - lo[i] - 20) / 30; t[i] = v <= 0 ? 0 : v >= 1 ? 1 : v; if (v > 0) any = true }
    if (!any) continue; gauss(t, t, w, H, 2 * f, T)
    // Hướng của nét ở từng điểm
    for (let y = 0; y < H; y++) for (let x = 0; x < w; x++) { const i = y * w + x, gx = (Y[y * w + Math.min(w - 1, x + 1)] - Y[y * w + Math.max(0, x - 1)]) * .5 * f, gy = (Y[Math.min(H - 1, y + 1) * w + x] - Y[Math.max(0, y - 1) * w + x]) * .5 * f; a[i] = gx * gx; b[i] = gx * gy; c[i] = gy * gy }
    gauss(a, a, w, H, 3 * f, T); gauss(b, b, w, H, 3 * f, T); gauss(c, c, w, H, 3 * f, T)
    const tx = hi, ty = lo, sm = 3 * f, steps = Math.ceil(2 * sm), G = Array.from({ length: steps + 1 }, (_, i) => Math.exp(-i * i / 2 / sm / sm)) // mượn lại bộ nhớ
    for (let i = 0; i < n; i++) { const th = .5 * Math.atan2(2 * b[i], a[i] - c[i]); tx[i] = -Math.sin(th); ty[i] = Math.cos(th) }
    for (let y = 0; y < H; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x, e = a[i] + c[i]; let k = 0
      if (t[i] > .004) k = bound01((Math.sqrt((a[i] - c[i]) ** 2 + 4 * b[i] * b[i]) / (e + 1e-3) - .35) / .3) * bound01((Math.sqrt(e) - 2) / 4)
      if (k === 0) { Q[0][i] = P[0][i]; Q[1][i] = P[1][i]; Q[2][i] = P[2][i]; continue }
      let s = 1, r = P[0][i], g = P[1][i], u = P[2][i]
      for (let sg = -1; sg <= 1; sg += 2) {
        let px = x, py = y, vx = tx[i] * sg, vy = ty[i] * sg
        for (let j = 1; j <= steps; j++) {
          px = Math.min(w - 1.001, Math.max(0, px + vx)); py = Math.min(H - 1.001, Math.max(0, py + vy))
          const ix = px | 0, iy = py | 0, q = iy * w + ix, dx = px - ix, dy = py - iy, k11 = dx * dy, k01 = dx - k11, k10 = dy - k11, k00 = 1 - dx - k10, m = G[j]
          r += m * (P[0][q] * k00 + P[0][q + 1] * k01 + P[0][q + w] * k10 + P[0][q + w + 1] * k11); g += m * (P[1][q] * k00 + P[1][q + 1] * k01 + P[1][q + w] * k10 + P[1][q + w + 1] * k11); u += m * (P[2][q] * k00 + P[2][q + 1] * k01 + P[2][q + w] * k10 + P[2][q + w + 1] * k11); s += m
          const z = (py + .5 | 0) * w + (px + .5 | 0), d = tx[z] * vx + ty[z] * vy < 0 ? -1 : 1; vx = tx[z] * d; vy = ty[z] * d
        }
      }
      Q[0][i] = P[0][i] + (r / s - P[0][i]) * k; Q[1][i] = P[1][i] + (g / s - P[1][i]) * k; Q[2][i] = P[2][i] + (u / s - P[2][i]) * k
    }
    // Dồn điểm ảnh ra xa mép: mép dốc hơn mà không thêm màu nào mới
    luma(Q, y0); gauss(y0, Y, w, H, f, T)
    for (let y = 0; y < H; y++) for (let x = 0; x < w; x++) { const gx = Y[y * w + Math.min(w - 1, x + 1)] - Y[y * w + Math.max(0, x - 1)], gy = Y[Math.min(H - 1, y + 1) * w + x] - Y[Math.max(0, y - 1) * w + x]; a[y * w + x] = Math.min(1, Math.sqrt(gx * gx + gy * gy) * .5 * f / 24) }
    gauss(a, a, w, H, 1.6 * f, T)
    const R = P; for (let y = 0; y < H; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x; let ex = 0, ey = 0
      if (t[i] > .004) { ex = (a[y * w + Math.min(w - 1, x + 1)] - a[y * w + Math.max(0, x - 1)]) * .5 * K * f * f; ey = (a[Math.min(H - 1, y + 1) * w + x] - a[Math.max(0, y - 1) * w + x]) * .5 * K * f * f }
      const m = Math.sqrt(ex * ex + ey * ey); if (m < .02) { R[0][i] = Q[0][i]; R[1][i] = Q[1][i]; R[2][i] = Q[2][i]; continue }
      const z = m > cap ? cap / m : 1, px = Math.min(w - 1.001, Math.max(0, x - ex * z)), py = Math.min(H - 1.001, Math.max(0, y - ey * z)), ix = px | 0, iy = py | 0, q = iy * w + ix, dx = px - ix, dy = py - iy
      for (let j = 0; j < 3; j++) { const s = Q[j], u = s[q] + (s[q + 1] - s[q]) * dx, v = s[q + w] + (s[q + w + 1] - s[q + w]) * dx; R[j][i] = u + (v - u) * dy }
    }
    luma(R, y0); gauss(y0, Y, w, H, 1.5 * f, T); reach(y0, hi, w, H, reach5, 1); reach(y0, lo, w, H, reach5, -1)
    for (let i = 0; i < n; i++) { const v = y0[i]; a[i] = (Math.min(hi[i], Math.max(lo[i], v + A * (v - Y[i]))) - v) * bound01((hi[i] - lo[i] - 6) / 18) }
    const e1 = Math.exp(-1 / 2 / aa / aa), k1 = e1 / (1 + 2 * e1), k0 = 1 - 2 * k1, x9 = Math.min(W, X + C) - x0
    for (let j = 0; j < 3; j++) {
      const p = R[j]; reach(p, hi, w, H, reach5, 1); reach(p, lo, w, H, reach5, -1); for (let i = 0; i < n; i++) p[i] = Math.min(hi[i], Math.max(lo[i], p[i] + a[i]))
      for (let y = from; y < from + rows; y++) for (let x = X - x0; x < x9; x++) {
        const i = y * w + x; if (t[i] <= .004) continue
        const l = x ? -1 : 0, r = x < w - 1 ? 1 : 0, u = y ? -w : 0, d = y < H - 1 ? w : 0, o = 4 * ((y - from) * W + x0 + x) + j, L = i => p[i + l] * k1 + p[i] * k0 + p[i + r] * k1
        out[o] = out[o] + (L(i + u) * k1 + L(i) * k0 + L(i + d) * k1 - out[o]) * t[i]
      }
    }
  }
  return out
}
const bound01 = v => v < 0 ? 0 : v > 1 ? 1 : v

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
  const input = new ort_.Tensor('float32', data, [1, data.length / size / size, size, size])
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
    else if (data.type === 'lines') { const px = redraw(data); postMessage({ id: data.id, px }, [px.buffer]) }
    else if (data.type === 'filter') {
      if (data.profile === 'jpeg') deblock(data.out, data.scale)
      if (data.profile === 'ink') ink(data.input, data.out, data.scale)
      postMessage({ out: data.out }, [data.out.data.buffer])
    }
  } catch (e) { postMessage({ error: String(e && e.message || e).slice(0, 200), id: data.id }) }
}
