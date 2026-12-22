/* Kenrori Upscaler P3 - bộ máy phóng ảnh, dùng chung cho trang riêng và web Kenrori.
   KUEngine.create(base) -> { models(), plan(), run(), cancel(), dispose(), cached(), clearCache() }
   Ảnh chỉ nằm trong máy: mạng chỉ dùng để tải thư viện và model. */
(() => {
  const CACHE = 'kenrori-upscaler-v1', OVER = 8 // số điểm ảnh đầu vào hai ô liền nhau dùng chung
  const hex = b => Array.from(new Uint8Array(b), v => v.toString(16).padStart(2, '0')).join('')
  const bound = (x, n) => x < 0 ? 0 : x >= n ? n - 1 : x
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

  function create(base) {
    base = new URL(base || './', document.baseURI).href
    let manifest = null, pool = null, job = null, idle = 0
    const getManifest = async () => manifest ??= await (await fetch(base + 'models.lock.json', { cache: 'no-cache' })).json()

    /* Tải tệp nặng, kiểm tra mã SHA-256 rồi cất vào bộ nhớ của trình duyệt cho lần sau */
    async function asset(file, sha, bytes, onLoad, signal) {
      const key = base + file + '?sha=' + sha.slice(0, 16); let store = null
      try { store = await caches.open(CACHE); const hit = await store.match(key); if (hit) { const b = await hit.arrayBuffer(); if (b.byteLength === bytes || !bytes) { onLoad?.(bytes || b.byteLength); return b } } } catch (e) { }
      const res = await fetch(base + file, { signal }); if (!res.ok) throw Error('Không tải được AI (' + res.status + '). Kiểm tra mạng rồi thử lại.')
      const rd = res.body?.getReader?.(); let buf
      if (rd) { const parts = []; let n = 0; for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; onLoad?.(n) } buf = new Uint8Array(n); let o = 0; for (const x of parts) { buf.set(x, o); o += x.length } buf = buf.buffer }
      else buf = await res.arrayBuffer()
      if (hex(await crypto.subtle.digest('SHA-256', buf)) !== sha) throw Error('Sai mã kiểm tra model')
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

    async function pick({ scale, quality, noise }) {
      const L = (await getManifest()).models.filter(m => m.status === 'test-approved' && m.scale === scale && (m.noise === 'noise0') === !!noise)
      const m = L.find(m => m.quality === quality) || L.find(m => m.quality === 'best') || L[0]; if (!m) throw Error('Chưa có model cho lựa chọn này'); return m
    }
    /* Ước tính trước khi chạy: số ô, kích thước ra, có vượt giới hạn máy không */
    async function plan(w, h, opt) {
      const m = await pick(opt), d = device(), T = m.tile[d.small ? 0 : 1], step = T - 2 * m.pad - OVER, c = n => Math.max(1, Math.ceil((n - OVER) / step))
      return { model: m, tile: T, tiles: c(w) * c(h), width: w * m.scale, height: h * m.scale, tooBig: w * h * m.scale * m.scale > d.maxOut, maxIn: Math.floor(d.maxOut / m.scale / m.scale), device: d }
    }

    async function attempt(img, m, T, gpu, count, J, opt) {
      const { width: w, height: h, data: src } = img, s = m.scale, core = T - 2 * m.pad, step = core - OVER, side = core * s, feather = OVER * s
      const nx = Math.max(1, Math.ceil((w - OVER) / step)), ny = Math.max(1, Math.ceil((h - OVER) / step))
      opt.onStage?.('load', gpu)
      const P = await getPool(m, gpu, count, (a, b) => opt.onLoad?.(a, b), J.signal); if (J.signal.aborted) throw new Cancelled()
      let clear = false; for (let i = 3; i < src.length; i += 4) if (src[i] !== 255) { clear = true; break }
      const rgb = clear ? bleed(img) : src, out = new ImageData(w * s, h * s), O = out.data, W = w * s
      const at = (tx, ty) => [tx * step - m.pad, ty * step - m.pad]
      // Ô trơn một màu thì tô luôn, không cần gọi AI
      const flat = (arr, tx, ty, chans) => { const [x0, y0] = at(tx, ty); let ref = -1; for (let j = 0; j < T; j++) { const r = bound(y0 + j, h) * w; for (let i = 0; i < T; i++) { const k = 4 * (r + bound(x0 + i, w)); let v = 0; for (const c of chans) v = v * 256 + arr[k + c]; if (ref < 0) ref = v; else if (v !== ref) return -1 } } return ref }
      const cut = (arr, tx, ty, gray) => { const [x0, y0] = at(tx, ty), A = T * T, d = new Float32Array(3 * A); for (let j = 0; j < T; j++) { const r = bound(y0 + j, h) * w; for (let i = 0; i < T; i++) { const k = 4 * (r + bound(x0 + i, w)), o = j * T + i; if (gray) d[o] = d[A + o] = d[2 * A + o] = arr[k + 3] / 255; else { d[o] = arr[k] / 255; d[A + o] = arr[k + 1] / 255; d[2 * A + o] = arr[k + 2] / 255 } } } return d }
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
        if (clear) { const f = flat(src, tx, ty, [3]); if (f >= 0) R.av = f; else { Q.push({ i, tx, ty, gray: true }); R.need++ } }
        if (R.av === 0 && !R.need) { R.rgb = [0, 0, 0]; continue }
        const f = flat(rgb, tx, ty, [0, 1, 2]); if (f >= 0) R.rgb = [f >> 16, f >> 8 & 255, f & 255]; else { Q.push({ i, tx, ty, gray: false }); R.need++ }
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
          const d = cut(t.gray ? src : rgb, t.tx, t.ty, t.gray); w.postMessage({ type: 'tile', id: t.i, data: d, size: T, out: side, gray: t.gray }, [d.buffer])
        }
        // Một luồng hỏng (thường do thiếu RAM) thì các luồng còn lại làm tiếp phần của nó
        const lost = (w, t, why) => { w.terminate(); P.workers = P.workers.filter(x => x !== w); Q.unshift(t); live--; if (!live) { clearTimeout(dog); no(Error(why)) } else P.workers.filter(x => x.idle).forEach(feed) }
        const add = w => { live++; feed(w) }
        opt.onStage?.('run', gpu); watch(); P.onWorker = add; P.workers.slice().forEach(add)
      }).finally(() => { P.onWorker = null })
      if (opt.profile === 'ink' || opt.profile === 'jpeg') {
        opt.onStage?.('filter', gpu); const f = spawn()
        try { return await new Promise((ok, no) => { J.signal.addEventListener('abort', () => no(new Cancelled()), { once: true }); f.onerror = () => no(Error('Không lọc được ảnh')); f.onmessage = ({ data }) => data.error ? no(Error(data.error)) : ok(data.out); f.postMessage({ type: 'filter', profile: opt.profile, scale: s, input: opt.profile === 'ink' ? img : null, out }, [out.data.buffer]) }) } finally { f.terminate() }
      }
      return out
    }

    async function run(img, opt) {
      if (job) throw Error('Đang xử lý ảnh khác'); const c = new AbortController(), J = job = { signal: c.signal, abort: () => c.abort() }
      try {
        const p = await plan(img.width, img.height, opt), m = p.model, d = p.device
        if (p.tooBig) throw Error('Ảnh quá lớn cho máy này.')
        let gpu = false
        if (opt.backend !== 'cpu' && navigator.gpu) try { const a = await navigator.gpu.requestAdapter(); gpu = !!a && (opt.backend === 'gpu' || !(a.isFallbackAdapter ?? a.info?.isFallbackAdapter)) } catch (e) { }
        const small = m.tile[0], ways = [...(gpu ? [[true, p.tile, 1]] : []), [false, p.tile, d.workers], ...(p.tile !== small || d.workers > 1 ? [[false, small, 1]] : [])]
        for (const [i, [g, T, n]] of ways.entries()) try {
          const t = performance.now(), out = await attempt(img, m, T, g, opt.workers || n, J, opt)
          idle = setTimeout(kill, 90000); return { out, model: m, gpu: g, workers: pool?.workers.length || 1, tile: T, ms: performance.now() - t }
        } catch (e) {
          kill(); if (J.signal.aborted || e.name === 'Cancelled' || e.name === 'AbortError') throw new Cancelled()
          if (i === ways.length - 1 || /mã kiểm tra|Không tải được/.test(e.message)) throw e
          opt.onStage?.('retry', g, e.message)
        }
      } finally { if (job === J) job = null }
    }
    return {
      base, device, plan, run, models: async () => (await getManifest()).models, busy: () => !!job,
      cancel() { job?.abort(); kill() }, dispose() { job?.abort(); kill() },
      async cached(opt) { try { const m = await pick(opt), c = await caches.open(CACHE); return !!(await c.match(base + m.file + '?sha=' + m.sha256.slice(0, 16))) } catch (e) { return false } },
      clearCache: () => caches.delete(CACHE)
    }
  }
  window.KUEngine = { create, device, Cancelled }
})()
