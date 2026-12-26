/* Kenrori Upscaler P5 - bộ máy phóng ảnh, dùng chung cho trang riêng và web Kenrori.
   KUEngine.create(base) -> { models(), plan(), run(), sample(), trySize(), cancel(), dispose(), cached(), clearCache() }
   Lựa chọn: scale 2|4, profile art|ink|scan|photo (jpeg là tên cũ), noise 0..3, quality best|art|lite|gop (gop: AI Kenrori tự khử nhiễu, xóa chấm rồi phóng cho nét gọn, chỉ có ở 4 lần; mức khác thì dùng best), backend auto|cpu|gpu, dots true: xóa lưới chấm trước khi phóng, lines 0|1|2: vẽ lại nét sau khi phóng (không, vừa, mạnh)
   KUEngine.guess(tệp, ImageData) đoán loại ảnh, mức khử nhiễu, có lưới chấm (dots) và đen trắng hoàn toàn (mono) hay không.
   Ảnh chỉ nằm trong máy: mạng chỉ dùng để tải thư viện và model. */
(() => {
  const CACHE = 'kenrori-upscaler-v1', OVER = 8 // số điểm ảnh đầu vào hai ô liền nhau dùng chung
  const hex = b => Array.from(new Uint8Array(b), v => v.toString(16).padStart(2, '0')).join('')
  const bound = (x, n) => x < 0 ? 0 : x >= n ? n - 1 : x
  const mirror = (x, n) => bound(x < 0 ? -x : x >= n ? 2 * n - 2 - x : x, n) // lưới chấm phải nối tiếp qua mép ảnh, lặp lại điểm ở mép thì AI tưởng là nét
  class Cancelled extends Error { constructor() { super('Đã hủy'); this.name = 'Cancelled' } }

  const device = () => {
    const mobile = navigator.userAgentData?.mobile ?? (/Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent)))
    const cores = navigator.hardwareConcurrency || (mobile ? 4 : 4), mem = navigator.deviceMemory || (mobile ? 4 : 8)
    return { mobile, cores, mem, small: mobile || mem <= 4, workers: mobile ? (cores >= 6 && mem >= 4 ? 2 : 1) : Math.max(1, Math.min(mem <= 4 ? 2 : 4, cores - 1)), maxOut: mobile ? 16.7e6 : 50e6 }
  }

  /* Ảnh trong suốt: loang màu ở mép ra vùng trong suốt để AI không kéo viền đen vào */
  function bleed(img) {
    const { width: w, height: h, data: p } = img, n = w * h, R = 10, out = new Uint8ClampedArray(p)
    let a = new Float32Array(n * 4)
    for (let i = 0; i < n; i++) { const k = p[4 * i + 3] / 255; a[4 * i] = p[4 * i] * k; a[4 * i + 1] = p[4 * i + 1] * k; a[4 * i + 2] = p[4 * i + 2] * k; a[4 * i + 3] = k }
    const pass = (src, len, lines, step, jump) => {
      const dst = new Float32Array(src.length)
      for (let l = 0; l < lines; l++) for (let c = 0; c < 4; c++) {
        const o = l * jump + c; let s = 0
        for (let i = 0; i <= Math.min(R, len - 1); i++) s += src[o + i * step]
        for (let i = 0; i < len; i++) { dst[o + i * step] = s; if (i + R + 1 < len) s += src[o + (i + R + 1) * step]; if (i - R >= 0) s -= src[o + (i - R) * step] }
      }
      return dst
    }
    a = pass(a, w, h, 4, 4 * w); a = pass(a, h, w, 4 * w, 4)
    for (let i = 0; i < n; i++) if (!p[4 * i + 3]) { const k = a[4 * i + 3]; for (let c = 0; c < 3; c++) out[4 * i + c] = k > .01 ? a[4 * i + c] / k : 0 }
    return out
  }

  /* Chất lượng JPG đọc từ bảng lượng tử trong tệp (công thức của libjpeg), không cần nhìn điểm ảnh */
  const LUM = [16, 11, 12, 14, 12, 10, 16, 14, 13, 14, 18, 17, 16, 19, 24, 40, 26, 24, 22, 22, 24, 49, 35, 37, 29, 40, 58, 51, 61, 60, 57, 51, 56, 55, 64, 72, 92, 78, 64, 68, 87, 69, 55, 56, 80, 109, 81, 87, 95, 98, 103, 104, 103, 62, 77, 113, 121, 112, 100, 120, 92, 101, 103, 99]
  function jpegQ(b) {
    if (b[0] !== 255 || b[1] !== 216) return 0
    for (let i = 2; i + 4 < b.length && b[i] === 255;) {
      const k = b[i + 1], n = b[i + 2] << 8 | b[i + 3]; if (k === 218 || n < 2) break
      if (k === 219) for (let o = i + 4; o < i + 2 + n;) { const w = b[o] >> 4 ? 2 : 1, id = b[o] & 15; if (!id && o + 64 * w < b.length) { let t = 0; for (let j = 0; j < 64; j++) t += (w === 2 ? b[o + 1 + 2 * j] << 8 | b[o + 2 + 2 * j] : b[o + 1 + j]) / LUM[j]; const s = t / 64 * 100; return Math.max(1, Math.min(100, Math.round(s <= 100 ? (200 - s) / 2 : 5000 / s))) } o += 1 + 64 * w }
      i += 2 + n
    }
    return 0
  }
  /* Ảnh từng là JPG rồi lưu lại thành PNG: bước nhảy ở biên khối 8 điểm lớn hơn chỗ khác */
  function blocky({ width: w, height: h, data: p }) {
    if (w < 64 || h < 64) return 1; const X = new Float64Array(8), Y = new Float64Array(8), L = (x, y) => p[4 * (y * w + x) + 1]
    for (let y = 0; y < h - 1; y += 1) for (let x = 0; x < w - 1; x += 1) { const v = L(x, y); X[x & 7] += Math.min(24, Math.abs(L(x + 1, y) - v)); Y[y & 7] += Math.min(24, Math.abs(L(x, y + 1) - v)) }
    const k = w * h / 8, f = A => { const M = [...A].map(v => v / k), S = M.slice().sort((a, b) => a - b); return M[7] / ((S[3] + S[4]) / 2 + .15) }
    return (f(X) + f(Y)) / 2
  }
  /* Tìm lưới chấm (halftone, dither): chấm lặp đều thành đỉnh nhọn trong phổ, và mọi chỗ trong ảnh cùng một nhịp.
     Hai cách đo: chấm đậm chiếm phần lớn năng lượng của ô; chấm nhỏ mà nhạt thì bị nét mực át, nên tìm cặp đỉnh
     vuông góc nhô hẳn lên so với xung quanh. Trả về phần diện tích có chấm (0..1). Nét gạch một chiều và hoa văn lặp thưa không tính. */
  function dotted({ width: w, height: h, data: p }) {
    const N = 64, H = Float64Array.from({ length: N }, (_, i) => .5 - .5 * Math.cos(2 * Math.PI * (i + .5) / N)), hits = [], faint = []; let seen = 0
    const fft = (re, im, o, st) => {
      for (let i = 1, j = 0; i < N; i++) { let b = N >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { const a = o + i * st, c = o + j * st; [re[a], re[c]] = [re[c], re[a]]; [im[a], im[c]] = [im[c], im[a]] } }
      for (let L = 2; L <= N; L <<= 1) for (let k = 0; k < L / 2; k++) { const c = Math.cos(2 * Math.PI * k / L), s = -Math.sin(2 * Math.PI * k / L); for (let i = k; i < N; i += L) { const a = o + i * st, b = a + L / 2 * st, x = re[b] * c - im[b] * s, y = re[b] * s + im[b] * c; re[b] = re[a] - x; im[b] = im[a] - y; re[a] += x; im[a] += y } }
    }
    for (let by = 0; by + N <= h; by += N) for (let bx = 0; bx + N <= w; bx += N) {
      const re = new Float64Array(N * N), im = new Float64Array(N * N); let m = 0
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = 4 * ((by + y) * w + bx + x); m += re[y * N + x] = p[i + 3] < 128 ? 0 : (p[i] + p[i + 1] + p[i + 2]) / 3 }
      m /= N * N; for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) re[y * N + x] = (re[y * N + x] - m) * H[y] * H[x]
      for (let y = 0; y < N; y++) fft(re, im, y * N, 1); for (let x = 0; x < N; x++) fft(re, im, x, N)
      const E = (u, v) => { const k = (v & 63) * N + (u & 63); return re[k] * re[k] + im[k] * im[k] }, near = (u, v) => { let t = 0; for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) t += E(u + a, v + b); return t }
      let all = 0; const C = []; for (let v = -32; v < 32; v++) for (let u = 0; u <= 32; u++) { const r = Math.hypot(u, v); if (r < 8) continue; const e = E(u, v); all += e * (u && u < 32 ? 2 : 1); C.push([e, u, v]) }
      seen++; if (all < 2e7) continue // vùng gần như trơn
      const tall = []; for (const c of C) {
        const [e, u, v] = c; if (Math.hypot(u, v) < 14 || u % 8 === 0 && v === 0 || u === 0 && v % 8 === 0) continue // bội của 8 trên trục là viền ô JPG
        let t = 0; for (let b = -5; b <= 5; b++) for (let a = -5; a <= 5; a++) if (Math.abs(a) > 2 || Math.abs(b) > 2) t += E(u + a, v + b)
        if (e > t / 96 * 14) tall.push(c)
      }
      tall.sort((a, b) => b[0] - a[0]); pair: for (const a of tall.slice(0, 12)) for (const b of tall.slice(0, 12)) { const ra = Math.hypot(a[1], a[2]), rb = Math.hypot(b[1], b[2]); if (a !== b && Math.abs(ra - rb) < 1.6 && Math.abs(a[1] * b[1] + a[2] * b[2]) / ra / rb < .12) { faint.push([a, b]); break pair } }
      let A = C[0]; for (const c of C) if (c[0] > A[0]) A = c
      let B = null; for (const c of C) { const x = Math.abs(A[1] * c[2] - A[2] * c[1]) / Math.hypot(A[1], A[2]) / Math.hypot(c[1], c[2]); if (x > .5 && (!B || c[0] > B[0])) B = c }
      const a = near(A[1], A[2]), b = near(B[1], B[2]), nyq = A[1] > 28 && Math.abs(A[2]) > 28
      if ((nyq ? a : 2 * (a + b)) / all > .4 && (nyq || b > a * .2)) hits.push([A, B])
    }
    const same = (a, b) => Math.min(Math.hypot(a[1] - b[1], a[2] - b[2]), Math.hypot(a[1] + b[1], a[2] + b[2])) < 1.6
    const share = L => { let top = 0; for (const [f] of L) top = Math.max(top, L.filter(([a, b]) => same(a, f) || same(b, f)).length); return seen && top > L.length * .6 ? top / seen : 0 }
    return Math.max(share(hits), share(faint))
  }
  /* img: ảnh hoặc một mảng ở giữa ảnh, cắt ở tọa độ chia hết cho 8. Không đoán ảnh scan và ảnh chụp vì dễ nhầm */
  async function guess(file, img) {
    const b = new Uint8Array(await file.slice(0, 262144).arrayBuffer()), q = jpegQ(b), lossy = b[0] === 82 && b[8] === 87 && String.fromCharCode(...b.slice(12, 16)) === 'VP8 ', p = img.data
    let gray = 0, edge = 0, n = 0; for (let i = 0; i < p.length; i += 4 * 7) { if (p[i + 3] < 128) continue; const a = p[i], c = p[i + 1], d = p[i + 2]; n++; if (Math.max(a, c, d) - Math.min(a, c, d) <= 12) { gray++; if (c > 225 || c < 40) edge++ } }
    const k = q ? 0 : blocky(img), noise = q ? (q >= 95 ? 0 : q >= 78 ? 1 : q >= 45 ? 2 : 3) : k > 1.25 ? 3 : k > 1.12 ? 2 : lossy ? 1 : 0
    return { profile: n && gray / n > .97 && edge / n > .4 ? 'ink' : 'art', noise, q, dots: dotted(img) > .25, mono: n > 0 && gray / n > .97 }
  }

  function create(base) {
    base = new URL(base || './', document.baseURI).href
    let manifest = null, pool = null, job = null, idle = 0
    const getManifest = async () => manifest ??= await (await fetch(base + 'models.lock.json', { cache: 'no-cache' })).json()

    /* Tải tệp nặng, kiểm tra mã SHA-256 rồi cất vào bộ nhớ của trình duyệt cho lần sau */
    async function asset(file, sha, bytes, onLoad, signal) {
      const key = base + file + '?sha=' + sha.slice(0, 16); let store = null
      try { store = await caches.open(CACHE); const hit = await store.match(key); if (hit) { const b = await hit.arrayBuffer(); if (b.byteLength === bytes || !bytes) { onLoad?.(bytes || b.byteLength); return b } } } catch (e) { }
      // Thay AI thì tên tệp vẫn vậy, nên gắn mã vào đường dẫn để trình duyệt không đưa lại bản cũ còn hạn lưu
      const res = await fetch(base + file + '?v=' + sha.slice(0, 16), { signal }); if (!res.ok) throw Error('Không tải được AI (' + res.status + '). Kiểm tra mạng rồi thử lại.')
      const rd = res.body?.getReader?.(); let buf
      if (rd) { const parts = []; let n = 0; for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; onLoad?.(n) } buf = new Uint8Array(n); let o = 0; for (const x of parts) { buf.set(x, o); o += x.length } buf = buf.buffer }
      else buf = await res.arrayBuffer()
      if (hex(await crypto.subtle.digest('SHA-256', buf)) !== sha) throw Error('Sai mã kiểm tra model')
      try { for (const r of await store?.keys() || []) if (r.url !== key && r.url.startsWith(base + file + '?sha=')) await store.delete(r) } catch (e) { } // bỏ bản cũ của cùng tệp cho đỡ tốn chỗ
      try { await store?.put(key, new Response(buf.slice(0), { headers: { 'content-type': 'application/octet-stream' } })) } catch (e) { }
      return buf
    }

    const spawn = () => {
      const url = base + 'worker.js'; if (new URL(url).origin === location.origin) return new Worker(url)
      const b = URL.createObjectURL(new Blob([`importScripts(${JSON.stringify(url)})`], { type: 'text/javascript' })), w = new Worker(b); setTimeout(() => URL.revokeObjectURL(b), 10000); return w
    }
    const kill = () => { clearTimeout(idle); pool?.workers.forEach(w => w.terminate()); pool = null }
    async function getPool(m, gpu, count, onLoad, signal) {
      const key = [m.id, gpu, count].join(); clearTimeout(idle)
      if (pool?.key === key && pool.workers.length) return pool
      kill()
      const rt = (await getManifest()).runtime[gpu ? 'webgpu' : 'wasm'], total = m.bytes + rt.bytes, got = [0, 0], tick = i => n => { got[i] = n; onLoad?.(got[0] + got[1], total) }
      const both = new AbortController(), off = () => both.abort(); signal.addEventListener('abort', off, { once: true })
      let model, wasm; try { [model, wasm] = await Promise.all([asset(m.file, m.sha256, m.bytes, tick(0), both.signal), asset(rt.file, rt.sha256, rt.bytes, tick(1), both.signal)]) } catch (e) { off(); throw e } finally { signal.removeEventListener('abort', off) } // một tệp hỏng thì ngừng tải tệp kia
      if (signal.aborted) throw new Cancelled()
      const P = pool = { key, workers: [] }
      const start = () => new Promise((ok, no) => {
        const w = spawn(), t = setTimeout(() => { w.terminate(); no(Error('AI khởi động quá lâu')) }, 90000)
        w.onerror = e => { clearTimeout(t); w.terminate(); no(Error(e.message || 'Không khởi động được AI')) }
        w.onmessage = ({ data }) => { clearTimeout(t); if (data.error) { w.terminate(); no(Error(data.error)) } else ok(w) }
        w.postMessage({ type: 'init', base, gpu, model, wasm })
      })
      P.workers.push(await start()) // luồng đầu phải chạy được rồi mới mở thêm
      P.more = Array.from({ length: count - 1 }, () => start().then(w => { if (pool !== P) { w.terminate(); return } P.workers.push(w); P.onWorker?.(w) }, () => { }))
      return P
    }

    async function pick({ scale, quality, noise, profile, dots }) {
      const own = quality === 'gop' && (await getManifest()).models.find(m => m.style === 'gop' && m.scale === scale); if (own) return own
      // Nét còn lại sau khi xóa chấm hay bị răng cưa, model scan vuốt mượt hơn model tranh
      const swap = dots && quality !== 'lite' && (!profile || profile === 'art' || profile === 'jpeg')
      const style = swap ? 'scan' : profile === 'scan' || profile === 'photo' ? profile : 'art', want = Math.min(3, Math.max(swap ? 1 : 0, +noise || 0))
      const all = (await getManifest()).models.filter(m => m.status === 'test-approved' && m.scale === scale && (m.style || 'art') === style)
      // Bản dựng thiếu đúng mức khử nhiễu này thì lấy mức gần nhất
      const near = Math.min(...all.map(m => Math.abs(m.level - want))), L = all.filter(m => Math.abs(m.level - want) === near)
      const m = L.find(m => m.quality === quality) || L.find(m => m.quality === 'best') || L.find(m => m.quality === 'art') || L[0]; if (!m) throw Error('Chưa có model cho lựa chọn này'); return m
    }
    /* Ước tính trước khi chạy: số ô, kích thước ra, có vượt giới hạn máy không */
    async function plan(w, h, opt) {
      const m = await pick(opt), d = device(), dm = (opt.dots || m.style === 'gop') && (await getManifest()).models.find(m => m.style === 'dots')
      const size = m => { const T = m.tile[d.small ? 0 : 1], step = T - 2 * m.pad - OVER, c = n => Math.max(1, Math.ceil((n - OVER) / step)); return { model: m, tile: T, tiles: c(w) * c(h) } }
      return { ...size(m), dots: dm ? size(dm) : null, width: w * m.scale, height: h * m.scale, tooBig: w * h * m.scale * m.scale > d.maxOut, maxIn: Math.floor(d.maxOut / m.scale / m.scale), device: d }
    }

    async function attempt(img, m, T, gpu, count, J, opt) {
      const { width: w, height: h, data: src } = img, s = m.scale, keep = m.style === 'dots', raw = m.style === 'gop' ? opt.raw : null, edge = keep || raw ? mirror : bound, core = T - 2 * m.pad, step = core - OVER, side = core * s, feather = OVER * s
      const nx = Math.max(1, Math.ceil((w - OVER) / step)), ny = Math.max(1, Math.ceil((h - OVER) / step))
      opt.onStage?.('load', gpu)
      const P = await getPool(m, gpu, count, (a, b) => opt.onLoad?.(a, b), J.signal); if (J.signal.aborted) throw new Cancelled()
      let clear = false; for (let i = 3; i < src.length; i += 4) if (src[i] !== 255) { clear = true; break }
      const rgb = clear ? bleed(img) : src, low = raw && (clear ? bleed(raw) : raw.data), out = new ImageData(w * s, h * s), O = out.data, W = w * s
      const at = (tx, ty) => [tx * step - m.pad, ty * step - m.pad]
      // Ô trơn một màu thì tô luôn, không cần gọi AI
      const flat = (arr, tx, ty, chans) => { const [x0, y0] = at(tx, ty); let ref = -1; for (let j = 0; j < T; j++) { const r = edge(y0 + j, h) * w; for (let i = 0; i < T; i++) { const k = 4 * (r + edge(x0 + i, w)); let v = 0; for (const c of chans) v = v * 256 + arr[k + c]; if (ref < 0) ref = v; else if (v !== ref) return -1 } } return ref }
      const fill = (d, z, arr, tx, ty, gray) => { const [x0, y0] = at(tx, ty), A = T * T; for (let j = 0; j < T; j++) { const r = edge(y0 + j, h) * w; for (let i = 0; i < T; i++) { const k = 4 * (r + edge(x0 + i, w)), o = z + j * T + i; if (gray) d[o] = d[A + o] = d[2 * A + o] = arr[k + 3] / 255; else { d[o] = arr[k] / 255; d[A + o] = arr[k + 1] / 255; d[2 * A + o] = arr[k + 2] / 255 } } } }
      // AI Kenrori nhìn cả hai: ảnh đã xóa chấm rồi tới ảnh gốc, để lấy lại chi tiết thật mà bước xóa chấm lỡ vuốt mất
      const cut = (tx, ty, gray) => { const d = new Float32Array((low ? 6 : 3) * T * T); fill(d, 0, gray ? src : rgb, tx, ty, gray); if (low) fill(d, 3 * T * T, gray ? src : low, tx, ty, gray); return d }
      const paint = (tx, ty, R) => {
        const X = tx * step * s, Y = ty * step * s, ew = Math.min(side, W - X), eh = Math.min(side, h * s - Y)
        for (let j = 0; j < eh; j++) {
          const wy = ty && j < feather ? (j + .5) / feather : 1
          for (let i = 0; i < ew; i++) {
            const k = 4 * ((Y + j) * W + X + i), o = j * side + i, wt = wy * (tx && i < feather ? (i + .5) / feather : 1)
            for (let c = 0; c < 3; c++) { const v = R.px ? R.px[3 * o + c] : R.rgb[c]; O[k + c] = wt === 1 ? v : O[k + c] + (v - O[k + c]) * wt }
            let v = R.a ? R.a[o] : R.av; if (v < 3) v = 0; else if (v > 252) v = 255; O[k + 3] = wt === 1 ? v : O[k + 3] + (v - O[k + 3]) * wt
          }
        }
        opt.onTile?.(out, X, Y, ew, eh)
      }
      const N = nx * ny, res = new Array(N), Q = []; let next = 0, left = 0
      for (let i = 0; i < N; i++) {
        const tx = i % nx, ty = i / nx | 0, R = res[i] = { need: 0, av: 255 }
        if (clear) { const f = flat(src, tx, ty, [3]); if (f >= 0) R.av = f; else if (!keep) { Q.push({ i, tx, ty, gray: true }); R.need++ } }
        if (R.av === 0 && !R.need) { R.rgb = [0, 0, 0]; continue }
        const f = flat(rgb, tx, ty, [0, 1, 2]); if (f >= 0 && (!low || flat(low, tx, ty, [0, 1, 2]) >= 0)) R.rgb = [f >> 16, f >> 8 & 255, f & 255]; else { Q.push({ i, tx, ty, gray: false }); R.need++ }
      }
      const total = left = Q.length, t0 = performance.now(); let first = 0
      const flush = () => { while (next < N && !res[next].need) { paint(next % nx, next / nx | 0, res[next]); res[next] = null; next++ } }
      flush(); opt.onProgress?.(0, total, 0)
      if (total) await new Promise((ok, no) => {
        let live = 0, dog = 0
        const abort = () => no(new Cancelled()); J.signal.addEventListener('abort', abort, { once: true })
        const watch = () => { clearTimeout(dog); if (gpu) dog = setTimeout(() => no(Error('WebGPU quá thời gian')), opt.gpuWait || 60000) }
        const feed = w => {
          const t = Q.shift(); w.idle = !t; if (!t) return
          w.onerror = () => lost(w, t, 'Trình duyệt thiếu bộ nhớ'); w.onmessage = ({ data }) => {
            if (data.error) return lost(w, t, data.error)
            const R = res[t.i]; if (t.gray) R.a = data.px; else R.px = data.px; R.need--; left--; watch(); first ||= performance.now()
            flush(); const done = total - left, el = performance.now() - t0; opt.onProgress?.(done, total, done >= Math.min(total, P.workers.length) ? el / done * left : 0)
            if (!left) { clearTimeout(dog); J.signal.removeEventListener('abort', abort); ok() } else feed(w)
          }
          const d = cut(t.tx, t.ty, t.gray); w.postMessage({ type: 'tile', id: t.i, data: d, size: T, out: side, gray: t.gray }, [d.buffer])
        }
        // Một luồng hỏng (thường do thiếu RAM) thì các luồng còn lại làm tiếp phần của nó
        const lost = (w, t, why) => { w.terminate(); P.workers = P.workers.filter(x => x !== w); Q.unshift(t); live--; if (!live) { clearTimeout(dog); no(Error(why)) } else P.workers.filter(x => x.idle).forEach(feed) }
        const add = w => { live++; feed(w) }
        opt.onStage?.('run', gpu); watch(); P.onWorker = add; P.workers.slice().forEach(add)
      }).finally(() => { P.onWorker = null })
      if (keep) { for (let i = 3; i < O.length; i += 4) O[i] = src[i]; return out }
      if (!low && (opt.profile === 'ink' || opt.profile === 'jpeg')) {
        opt.onStage?.('filter', gpu); const f = spawn()
        try { return await new Promise((ok, no) => { J.signal.addEventListener('abort', () => no(new Cancelled()), { once: true }); f.onerror = () => no(Error('Không lọc được ảnh')); f.onmessage = ({ data }) => data.error ? no(Error(data.error)) : ok(data.out); f.postMessage({ type: 'filter', profile: opt.profile, scale: s, input: opt.profile === 'ink' ? img : null, out }, [out.data.buffer]) }) } finally { f.terminate() }
      }
      return out
    }

    /* Vẽ lại nét trên ảnh đã phóng, sửa thẳng vào out. Chia thành dải ngang cho nhiều luồng; dải nào cũng cắt từ ảnh chưa sửa nên không lộ chỗ nối */
    async function lines(out, s, level, count, J, opt) {
      const w = out.width, h = out.height, D = out.data, M = 9 * s, H = 64 * s, N = Math.ceil(h / H), hold = [], again = []; let next = 0, wrote = 0, crew = [], spare = true
      opt.onStage?.('lines'); if (J.signal.aborted) throw new Cancelled()
      try {
        await new Promise((ok, no) => {
          J.signal.addEventListener('abort', () => no(new Cancelled()), { once: true })
          const feed = k => {
            const i = again.length ? again.pop() : next < N ? next++ : -1; k.idle = i < 0; if (k.idle) return
            const a = Math.max(0, i * H - M), b = Math.min(h, (i + 1) * H + M), data = D.slice(4 * w * a, 4 * w * b)
            k.onerror = () => lost(k, i, 'Trình duyệt thiếu bộ nhớ'); k.onmessage = ({ data }) => { if (data.error) return lost(k, i, data.error); hold[i] = data.px; feed(k); flush() }
            k.postMessage({ type: 'lines', id: i, data, w, h: b - a, from: i * H - a, rows: Math.min(H, h - i * H), scale: s, level }, [data.buffer])
          }
          const flush = () => { while (hold[wrote] && (next > wrote + 1 || wrote === N - 1)) { D.set(hold[wrote], 4 * w * wrote * H); opt.onTile?.(out, 0, wrote * H, w, Math.min(H, h - wrote * H)); hold[wrote++] = null } if (wrote === N) ok() }
          const lost = (k, i, why) => { k.terminate(); crew = crew.filter(x => x !== k); again.push(i); const free = crew.find(x => x.idle); if (free) feed(free); else if (!crew.length) { if (!spare) return no(Error(why)); spare = false; crew = [spawn()]; feed(crew[0]) } }
          crew = Array.from({ length: Math.min(N, count) }, spawn); crew.slice().forEach(feed)
        })
      } finally { crew.forEach(k => k.terminate()) }
      return out
    }

    async function run(img, opt) {
      if (job) throw Error('Đang xử lý ảnh khác'); const c = new AbortController(), J = job = { signal: c.signal, abort: () => c.abort() }
      try {
        const p = await plan(img.width, img.height, opt), m = p.model, d = p.device
        if (p.tooBig) throw Error('Ảnh quá lớn cho máy này.')
        let gpu = false
        if (opt.backend !== 'cpu' && navigator.gpu) try { const a = await navigator.gpu.requestAdapter(); gpu = !!a && (opt.backend === 'gpu' || !(a.isFallbackAdapter ?? a.info?.isFallbackAdapter)) } catch (e) { }
        const pass = async (img, { model: m, tile }, opt) => {
          const small = m.tile[0], ways = [...(gpu ? [[true, tile, 1]] : []), [false, tile, d.workers], ...(tile !== small || d.workers > 1 ? [[false, small, 1]] : [])]
          for (const [i, [g, T, n]] of ways.entries()) try {
            const t = performance.now(), out = await attempt(img, m, T, g, opt.workers || n, J, opt)
            return { out, model: m, gpu: g, workers: pool?.workers.length || 1, tile: T, ms: performance.now() - t }
          } catch (e) {
            kill(); if (J.signal.aborted || e.name === 'Cancelled' || e.name === 'AbortError') throw new Cancelled()
            if (i === ways.length - 1 || /mã kiểm tra|Không tải được/.test(e.message)) throw e
            opt.onStage?.('retry', g, e.message)
          }
        }
        // Xóa chấm chạy trước ở cỡ gốc: để AI phóng thấy chấm thì nó sẽ vẽ chấm cho nét thêm
        let dots = null; const raw = img
        if (p.dots) { const r = await pass(img, p.dots, { ...opt, onTile: null, onStage: (s, ...a) => opt.onStage?.(s === 'run' ? 'dots' : s, ...a) }); img = r.out; dots = { model: r.model, ms: r.ms, tiles: p.dots.tiles } }
        const res = await pass(img, p, { ...opt, raw }); if (+opt.lines) res.out = await lines(res.out, m.scale, +opt.lines, opt.workers || d.workers, J, opt); idle = setTimeout(kill, 90000); return { ...res, dots }
      } finally { if (job === J) job = null }
    }
    /* Thử một vùng: chạy AI trên phần r = {x, y, w, h} kèm viền xung quanh, trả về đúng phần đó đã phóng */
    const rim = opt => opt.dots || opt.quality === 'gop' ? 40 : 16
    async function trySize(opt) { const m = await pick(opt), T = m.tile[device().small ? 0 : 1], c = T - 2 * m.pad; return 2 * c - OVER - 2 * rim(opt) }
    async function sample(img, r, opt) {
      const RIM = rim(opt), x0 = Math.max(0, r.x - RIM), y0 = Math.max(0, r.y - RIM), x1 = Math.min(img.width, r.x + r.w + RIM), y1 = Math.min(img.height, r.y + r.h + RIM), w = x1 - x0, c = new ImageData(w, y1 - y0)
      for (let y = y0; y < y1; y++) c.data.set(img.data.subarray(4 * (y * img.width + x0), 4 * (y * img.width + x1)), 4 * (y - y0) * w)
      const res = await run(c, { ...opt, onTile: null }), s = res.model.scale, o = new ImageData(r.w * s, r.h * s), sx = (r.x - x0) * s, sy = (r.y - y0) * s
      for (let y = 0; y < o.height; y++) o.data.set(res.out.data.subarray(4 * ((y + sy) * res.out.width + sx), 4 * ((y + sy) * res.out.width + sx + o.width)), 4 * y * o.width)
      return { ...res, out: o }
    }
    return {
      base, device, plan, run, sample, trySize, models: async () => (await getManifest()).models, busy: () => !!job,
      cancel() { job?.abort(); kill() }, dispose() { job?.abort(); kill() },
      async cached(opt) { try { const m = opt.sha256 ? opt : await pick(opt), c = await caches.open(CACHE); return !!(await c.match(base + m.file + '?sha=' + m.sha256.slice(0, 16))) } catch (e) { return false } },
      clearCache: () => caches.delete(CACHE)
    }
  }
  window.KUEngine = { create, device, guess, jpegQ, Cancelled }
})()
