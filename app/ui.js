/* Kenrori Upscaler P5 - giao diện, gắn được vào trang bất kỳ.
   KUpscaler.mount(el, { base, onSend(blob, tên), sendLabel, onSendAll([{ blob, name }]) }) -> { open(file), openAll(files), busy(), dispose() } */
(() => {
  const P = {
    img: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m3 17 6-6 5 5 3-3 4 4M16 8.5h.01"/>', plus: '<path d="M5 12h14M12 5v14"/>', minus: '<path d="M5 12h14"/>', full: '<path d="M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5"/>', small: '<path d="M8 4v5H3M21 9h-5V4M16 20v-5h5M3 15h5v5"/>', x: '<path d="m7 7 10 10M17 7 7 17"/>',
    split: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4"/>', save: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>', bolt: '<path d="M13 2 5 14h6l-1 8 8-12h-6z"/>', stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>', ok: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    look: '<path d="M4 9V6a2 2 0 0 1 2-2h3M15 4h3a2 2 0 0 1 2 2v3M20 15v3a2 2 0 0 1-2 2h-3M9 20H6a2 2 0 0 1-2-2v-3"/><circle cx="12" cy="12" r="3"/>',
    auto: '<path d="M12 4l1.8 4.7L18.5 10.5l-4.7 1.8L12 17l-1.8-4.7L5.5 10.5l4.7-1.8z"/><path d="M18.5 16v4M16.5 18h4"/>', art: '<path d="M19.5 4.5c-5 2-9 6-10.5 9.3l1.7 1.7c3.4-1.5 7.4-5.5 8.8-11zM8.4 14.5c-2 0-3 1.3-3.2 3.2-.1 1-.6 1.6-1.6 2 3 .8 6.4.2 6.4-3.2"/>',
    ink: '<path d="M4 5h16v11h-8l-4.5 4v-4H4z"/><path d="M8 9h8M8 12h5"/>', scan: '<path d="M12 6.5C10 5 7 4.5 4 5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5V5c-3-.5-6 0-8 1.5zM12 6.5v13"/>', photo: '<path d="M4 8h3.5L9 5.5h6L16.5 8H20v11H4z"/><circle cx="12" cy="13" r="3.3"/>'
  }, ic = k => `<svg viewBox="0 0 24 24" aria-hidden="true">${P[k]}</svg>`
  const N = n => Math.round(n).toLocaleString('vi-VN'), MB = b => (b / 1e6).toFixed(b < 1e7 ? 1 : 0).replace('.', ',') + ' MB'
  const time = s => s < 60 ? `${Math.max(1, Math.round(s))} giây` : s < 3600 ? `${Math.floor(s / 60)} phút${Math.round(s % 60) && s < 600 ? ` ${Math.round(s % 60)} giây` : ''}` : `${(s / 3600).toFixed(1).replace('.', ',')} giờ`
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  const ls = { get(k) { try { return JSON.parse(localStorage.getItem('ku:' + k)) } catch (e) { return null } }, set(k, v) { try { localStorage.setItem('ku:' + k, JSON.stringify(v)) } catch (e) { } } }
  const KIND = { auto: 'Tự chọn', art: 'Tranh, anime', ink: 'Manga, chữ', scan: 'Ảnh scan', photo: 'Ảnh chụp' }, LV = ['không khử nhiễu', 'khử nhiễu nhẹ', 'khử nhiễu vừa', 'khử nhiễu mạnh']
  const seg = (name, label, opts, cls = '') => `<fieldset class="ku-f"><legend>${label}</legend><div class="ku-seg ${cls}" role="radiogroup" aria-label="${label}" data-seg="${name}">${opts.map(([v, l, i]) => `<button type="button" role="radio" data-v="${v}">${i ? ic(i) : ''}<span>${l}</span></button>`).join('')}</div></fieldset>`

  /* ---- ZIP không nén (ảnh vốn đã nén), viết thẳng trong trình duyệt ---- */
  let T32 = null
  const crc = b => { T32 ||= Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 3988292384 ^ n >>> 1 : n >>> 1; return n }); let c = ~0; for (let i = 0; i < b.length; i++) c = T32[(c ^ b[i]) & 255] ^ c >>> 8; return ~c >>> 0 }
  async function zip(files) {
    const parts = [], dir = []; let at = 0; const d = new Date(), tm = d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1, dt = d.getFullYear() - 1980 << 9 | d.getMonth() + 1 << 5 | d.getDate()
    for (const f of files) {
      const n = new TextEncoder().encode(f.name), c = crc(new Uint8Array(await f.blob.arrayBuffer())), z = f.blob.size
      const h = new DataView(new ArrayBuffer(30)), e = new DataView(new ArrayBuffer(46)), put = (v, L) => L.forEach(([o, x, w]) => w === 4 ? v.setUint32(o, x, true) : v.setUint16(o, x, true))
      put(h, [[0, 0x04034b50, 4], [4, 20], [6, 2048], [10, tm], [12, dt], [14, c, 4], [18, z, 4], [22, z, 4], [26, n.length]])
      put(e, [[0, 0x02014b50, 4], [4, 20], [6, 20], [8, 2048], [12, tm], [14, dt], [16, c, 4], [20, z, 4], [24, z, 4], [28, n.length], [42, at, 4]])
      parts.push(h.buffer, n, f.blob); dir.push(e.buffer, n); at += 30 + n.length + z; if (at > 4e9) throw Error('Tổng dung lượng quá lớn cho một tệp ZIP. Hãy tải từng ảnh.')
    }
    const end = new DataView(new ArrayBuffer(22)), len = dir.reduce((a, x) => a + x.byteLength, 0); end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true); end.setUint32(12, len, true); end.setUint32(16, at, true)
    return new Blob([...parts, ...dir, end.buffer], { type: 'application/zip' })
  }
  const toBlob = (cv, type, q) => new Promise((ok, no) => cv.toBlob(b => b && b.type === type ? ok(b) : no(Error('Trình duyệt không xuất được ảnh này. Hãy thử định dạng khác hoặc phóng 2 lần.')), type, q))
  const down = (b, n) => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = n; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000) }

  function mount(el, opt = {}) {
    const E = KUEngine.create(opt.base), dev = E.device(), send = opt.onSend, MAX = dev.mobile ? 20 : 60
    el.innerHTML = `<div class="ku"><div class="ku-drop">${ic('img')}<b>Chọn ảnh cần phóng to</b><p>Chọn một hoặc nhiều ảnh, thả vào đây hoặc dán bằng Ctrl+V. Nhận PNG, JPG, WebP.</p><div class="ku-row"><button type="button" class="ku-btn pri" data-a="pick">${ic('plus')}Chọn ảnh</button><button type="button" class="ku-btn" data-a="sample">Thử với ảnh mẫu</button></div><p>Ảnh được xử lý ngay trên máy bạn, không gửi đi đâu.</p><p class="ku-msg bad" data-r="err" role="alert"></p></div>
<div class="ku-view" hidden><div class="ku-bar"><div class="ku-name"><b data-r="name"></b><small data-r="dim"></small></div><button type="button" class="ku-ico" data-a="out" aria-label="Thu nhỏ khung xem">${ic('minus')}</button><button type="button" class="ku-z" data-r="z" data-a="fit" aria-label="Về vừa khung" title="Về vừa khung">100%</button><button type="button" class="ku-ico" data-a="in" aria-label="Phóng to khung xem">${ic('plus')}</button><button type="button" class="ku-ico" data-a="full" aria-label="Xem toàn màn hình" title="Xem toàn màn hình">${ic('full')}</button></div>
<div class="ku-stage" data-r="stage"><div class="ku-r"><canvas data-r="after"></canvas><div class="ku-t" data-r="tnew" hidden></div></div><div class="ku-l"><canvas data-r="before"></canvas><canvas data-r="prev" hidden></canvas><div class="ku-t" data-r="told" hidden></div></div><div class="ku-t line" data-r="tbox" hidden><i></i></div><span class="ku-tag l" data-r="tl">Ảnh gốc</span><span class="ku-tag r" data-r="tr">Chưa xử lý</span><div class="ku-div" data-r="div" role="slider" tabindex="0" aria-label="Kéo để so sánh trước và sau" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50"><i>${ic('split')}</i></div></div>
<ul class="ku-list" data-r="list" aria-label="Danh sách ảnh"></ul>
<label class="ku-row ku-cmp" data-r="cmpw" hidden><input type="checkbox" data-r="cmp"> <span></span></label>
<p class="ku-hint" data-r="hint"></p></div>
<div class="ku-set" hidden>${seg('scale', 'Phóng to', [['2', '2 lần'], ['4', '4 lần']])}${seg('profile', 'Loại ảnh', Object.entries(KIND).map(([k, l]) => [k, l, k]), 'kind')}${seg('noise', 'Khử nhiễu', [['auto', 'Tự chọn'], ['0', 'Không'], ['1', 'Nhẹ'], ['2', 'Vừa'], ['3', 'Mạnh']], 'lv')}${seg('dots', 'Lưới chấm', [['auto', 'Tự chọn'], ['0', 'Giữ lại'], ['1', 'Xóa chấm']])}${seg('lines', 'Vẽ lại nét', [['auto', 'Tự chọn'], ['0', 'Không'], ['1', 'Vừa'], ['2', 'Mạnh']])}${seg('quality', 'Ưu tiên', [['best', 'Đẹp nhất'], ['gop', 'Nét gọn'], ['lite', 'Nhẹ máy']])}
<details><summary>Tùy chọn thêm</summary><div class="ku-f"><label>Chạy bằng<select data-r="backend"><option value="auto">Tự động (thử card đồ họa trước)</option><option value="cpu">Chỉ dùng CPU</option></select></label></div><div class="ku-f" data-r="v3w"><label>AI vẽ tranh ở mức Đẹp nhất<select data-r="best"><option value="best">Swin UNet V3, mới hơn</option><option value="art">Swin UNet Art, bản ổn định</option></select></label></div><button type="button" class="ku-lnk" data-a="clear">Xóa AI đã tải khỏi máy</button></details>
<p class="ku-est" data-r="est"></p><div class="ku-acts"><button type="button" class="ku-btn" data-a="try">${ic('look')}<span>Thử một vùng</span></button><button type="button" class="ku-btn pri ku-go" data-a="run">${ic('bolt')}<span>Phóng ảnh</span></button></div>
<div class="ku-pr" data-r="pr" hidden><progress max="1" value="0"></progress></div><div class="ku-msg" data-r="msg" role="status" aria-live="polite"></div>
<div class="ku-done" data-r="done" hidden><label class="ku-fm"><span>Lưu thành</span><select data-r="fmt"><option value="png">PNG, nét nhất</option><option value="webp">WebP, nhẹ hơn</option><option value="jpg">JPG, mở được ở mọi nơi</option></select></label><button type="button" class="ku-btn" data-a="save">${ic('save')}<span>Tải ảnh này</span></button><button type="button" class="ku-btn" data-a="zip" hidden>${ic('save')}<span></span></button>${send ? `<button type="button" class="ku-btn" data-a="send">${esc(opt.sendLabel || 'Gửi sang công cụ khác')}</button>` : ''}</div></div>
<input type="file" accept="image/png,image/jpeg,image/webp,image/avif,image/gif" multiple hidden data-r="file"></div>`
    const root = el.firstElementChild, $ = r => root.querySelector(`[data-r="${r}"]`), A = a => root.querySelector(`[data-a="${a}"]`)
    const before = $('before'), after = $('after'), prev = $('prev'), stage = $('stage'), msg = $('msg'), pr = $('pr'), bar = pr.firstElementChild
    const S = { scale: 2, profile: 'auto', noise: 'auto', dots: 'auto', lines: 'auto', quality: dev.small ? 'lite' : 'best', fmt: 'png', ...(ls.get('set4') || {}) }
    let items = [], cur = null, nid = 0, seq = 0, busy = '', halt = false, live = null, held = null, shown = null, z = 1, tx = 0, ty = 0, dead = false, tried = null
    $('fmt').value = S.fmt
    E.models().then(L => { $('v3w').hidden = !L.some(m => m.file.startsWith('v3-')); sync() }, () => { })
    const say = (t, bad) => { msg.textContent = t || ''; msg.classList.toggle('bad', !!bad) }
    const can = q => q === 'gop' ? S.scale === 4 && S.profile !== 'ink' && S.profile !== 'photo' && S.dots !== '0' : q !== 'lite' || S.scale === 2 && S.profile !== 'scan' && S.profile !== 'photo'
    // Thiết lập thật của một ảnh: "Tự chọn" thì lấy theo ảnh đó
    const cfg = it => {
      const g = it?.auto || { profile: 'art', noise: 0 }, profile = S.profile === 'auto' ? g.profile : S.profile, noise = S.noise === 'auto' ? (profile === 'scan' ? Math.max(2, g.noise) : g.noise) : +S.noise, lite = S.quality === 'lite' && S.scale === 2 && profile !== 'scan' && profile !== 'photo'
      // Chấm trong ảnh đen trắng thường là nét vẽ của tác giả, chỉ xóa khi người dùng chọn
      const dots = S.dots === 'auto' ? !!g.dots && !g.mono && profile !== 'ink' : S.dots === '1'
      // Ảnh vừa xóa chấm, nén nát hay scan thì phóng xong nét còn mềm. Ảnh sạch vốn đã nét, sửa thêm chỉ làm sai tranh
      const lines = S.lines === 'auto' ? +((dots || noise > 1) && profile !== 'ink' && profile !== 'photo') : +S.lines
      // AI Kenrori luôn xóa chấm và tự khử nhiễu, nên trang đen trắng còn chấm của tác giả thì vẫn dùng AI cũ
      if (S.quality === 'gop' && can('gop') && profile !== 'ink' && profile !== 'photo' && (!g.mono || S.dots === '1')) return { scale: S.scale, ...(S.lines === 'auto' || S.lines === '0' ? {} : { lines: +S.lines }), profile, noise: 0, quality: 'gop', backend: $('backend').value }
      return { scale: S.scale, ...(dots ? { dots } : {}), ...(lines ? { lines } : {}), profile: profile === 'art' && noise > 1 && g.q ? 'jpeg' : profile, noise, quality: lite ? 'lite' : $('best').value, backend: $('backend').value }
    }
    const keyOf = it => { const { backend, ...c } = cfg(it); return JSON.stringify(c) }, tag = c => `${KIND[c.profile === 'jpeg' ? 'art' : c.profile]}, ${c.quality === 'gop' ? 'nét gọn, tự khử nhiễu và xóa chấm' : LV[c.noise]}${c.dots ? ', xóa lưới chấm' : ''}${c.lines ? ', vẽ lại nét' + (c.lines > 1 ? ' mạnh' : '') : ''}`, cost = p => speed(p.model) * p.tiles + (p.dots ? speed(p.dots.model) * p.dots.tiles : 0)
    const speed = m => (ls.get('speed') || {})[m.id.replace(/-n\d$/, '')] || 0, learn = (m, s) => { const o = ls.get('speed') || {}; o[m.id.replace(/-n\d$/, '')] = s; ls.set('speed', o) }

    /* ---- khung xem: kéo vạch, phóng to, kéo ảnh ---- */
    const V = root.querySelector('.ku-view'); let fs = '', bw = 1, bh = 1, mid = [.5, .5], backY = 0, rootOv = ''
    // Ảnh ở mức 100% rộng bw, cao bh. Bình thường khung ôm sát ảnh, toàn màn hình thì khung là cả màn hình nên ảnh có thể nhỏ hơn khung và được canh giữa.
    const view = () => {
      const w = stage.clientWidth, h = stage.clientHeight, a = cur && fs ? cur.w / cur.h : 0; bw = a ? Math.min(w, h * a) : w; bh = a ? bw / a : h
      const fit = (t, size, box) => size <= box ? (box - size) / 2 : Math.min(0, Math.max(t, box - size)); tx = fit(tx, bw * z, w); ty = fit(ty, bh * z, h); if (w && h) mid = [(w / 2 - tx) / z / bw, (h / 2 - ty) / z / bh]
      for (const [k, v] of [['--z', z], ['--tx0', tx + 'px'], ['--ty0', ty + 'px'], ['--bw', bw + 'px'], ['--bh', bh + 'px']]) stage.style.setProperty(k, v); stage.classList.toggle('zoomed', z > 1); $('z').textContent = Math.round(z * 100) + '%'; $('z').disabled = z === 1
    }
    const look = (u, v) => { view(); tx = stage.clientWidth / 2 - u * bw * z; ty = stage.clientHeight / 2 - v * bh * z; view() } // đưa điểm (u, v) của ảnh, tính từ 0 đến 1, vào giữa khung
    const zoom = (nz, px = stage.clientWidth / 2, py = stage.clientHeight / 2) => { nz = Math.min(24, Math.max(1, nz)); tx = px - (px - tx) * nz / z; ty = py - (py - ty) * nz / z; z = nz; view() }
    const split = v => { v = Math.min(100, Math.max(0, v)); stage.style.setProperty('--x', v + '%'); $('div').setAttribute('aria-valuenow', Math.round(v)) }
    const pts = new Map(); let mode = '', dist = 0
    stage.addEventListener('pointerdown', e => { if (e.button > 0) return; pts.set(e.pointerId, [e.clientX, e.clientY]); if (pts.size === 2) { const [a, b] = [...pts.values()]; dist = Math.hypot(a[0] - b[0], a[1] - b[1]); mode = 'pinch' } else { mode = e.target.closest('.ku-div') || z === 1 ? 'split' : 'pan'; if (mode === 'split' && (e.pointerType === 'mouse' || e.target.closest('.ku-div'))) split((e.clientX - stage.getBoundingClientRect().left) / stage.clientWidth * 100) } try { stage.setPointerCapture(e.pointerId) } catch (x) { } })
    stage.addEventListener('pointermove', e => { const o = pts.get(e.pointerId); if (!o) return; pts.set(e.pointerId, [e.clientX, e.clientY]); const r = stage.getBoundingClientRect(); if (mode === 'split') split((e.clientX - r.left) / r.width * 100); else if (mode === 'pan') { tx += e.clientX - o[0]; ty += e.clientY - o[1]; view() } else if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (dist) zoom(z * d / dist, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top); dist = d } })
    const up = e => { pts.delete(e.pointerId); if (!pts.size) mode = '' }; stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up)
    stage.addEventListener('wheel', e => { if (!fs && !e.ctrlKey && !e.metaKey && z === 1) return; e.preventDefault(); const r = stage.getBoundingClientRect(); zoom(z * Math.exp(-e.deltaY * .002), e.clientX - r.left, e.clientY - r.top) }, { passive: false })
    stage.addEventListener('dblclick', e => { if (e.target.closest('.ku-div')) return; const r = stage.getBoundingClientRect(); z > 1 ? zoom(1) : zoom(4, e.clientX - r.left, e.clientY - r.top) })
    $('div').addEventListener('keydown', e => { const d = { ArrowLeft: -2, ArrowRight: 2, PageDown: -10, PageUp: 10 }[e.key], v = +$('div').getAttribute('aria-valuenow'); if (d) split(v + d); else if (e.key === 'Home') split(0); else if (e.key === 'End') split(100); else return; e.preventDefault() })
    const ro = new ResizeObserver(() => { const [u, v] = mid; look(u, v) }); ro.observe(stage)

    /* ---- toàn màn hình: dùng chế độ của trình duyệt, máy không có (iPhone) thì phủ kín trang ---- */
    function fsDone(kind) {
      if (kind === fs) return; const old = fs; fs = kind; V.classList.toggle('full', !!fs); const b = A('full'); b.innerHTML = ic(fs ? 'small' : 'full'); b.title = fs ? 'Thoát toàn màn hình' : 'Xem toàn màn hình'; b.setAttribute('aria-label', b.title)
      const H = document.documentElement; if (fs === 'css') { rootOv = H.style.overflow; H.style.overflow = 'hidden'; if (V.showPopover) { V.popover = 'manual'; V.showPopover() } } else if (old === 'css') { H.style.overflow = rootOv; V.removeAttribute('popover') }
      if (!fs && !dead) scrollTo({ top: backY, behavior: 'instant' }); const [u, v] = mid; look(u, v)
    }
    async function full() {
      if (fs === 'css') return fsDone(''); if (fs) return document.exitFullscreen().catch(() => { }); backY = scrollY
      try { if (!V.requestFullscreen) throw 0; await V.requestFullscreen({ navigationUI: 'hide' }); if (dead) document.exitFullscreen().catch(() => { }); else if (document.fullscreenElement === V) fsDone('api') } catch (e) { if (!dead && !V.hidden) fsDone('css') }
    }
    const fsChange = () => { if (fs === 'api' && document.fullscreenElement !== V) fsDone('') }, fsKey = e => { if (fs === 'css' && e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); fsDone('') } }
    document.addEventListener('fullscreenchange', fsChange); addEventListener('keydown', fsKey, true)

    /* ---- danh sách ảnh ---- */
    const ST = { wait: 'Đang chờ', run: 'Đang chạy', done: 'Đã xong', err: 'Có lỗi' }
    function list() {
      const L = $('list'); L.hidden = !items.length; L.classList.toggle('solo', items.length < 2); L.replaceChildren(Object.assign(document.createElement('li'), { className: 'add', innerHTML: `<button type="button" class="ku-th" data-a="pick" aria-label="Thêm ảnh" title="Thêm ảnh"${busy ? ' disabled' : ''}>${ic('plus')}</button>` }), ...items.map(it => {
        const li = document.createElement('li'), st = it.st === 'done' && it.key !== keyOf(it) && !busy ? 'old' : it.st; li.className = st + (it === cur ? ' on' : '')
        li.innerHTML = `<button type="button" class="ku-th" data-i="${it.id}" aria-current="${it === cur}" title="${esc(it.name)}${it.err ? ': ' + esc(it.err) : ''}" aria-label="${esc(it.name)}, ${st === 'old' ? 'đã xong với thiết lập cũ' : ST[it.st].toLowerCase()}"><img src="${it.thumb}" alt="">${st === 'done' || st === 'old' ? `<i>${ic('ok')}</i>` : st === 'err' ? '<i>!</i>' : ''}${st === 'run' ? '<b><s></s></b>' : ''}</button><button type="button" class="ku-rm" data-x="${it.id}" aria-label="Bỏ ${esc(it.name)}"${busy ? ' hidden' : ''}>${ic('x')}</button>`; return li
      }))
      const on = L.querySelector('.on'); if (on && (on.offsetLeft < L.scrollLeft + 78 || on.offsetLeft + on.offsetWidth > L.scrollLeft + L.clientWidth - 8)) L.scrollLeft = on.offsetLeft - (L.clientWidth - on.offsetWidth) / 2
    }
    const bit = p => { const s = $('list').querySelector('.run s'); if (s) s.style.width = p * 100 + '%' }

    /* ---- thiết lập và ước tính ---- */
    let syn = 0
    async function sync() {
      if (dead) return; const my = ++syn
      root.querySelectorAll('[data-seg]').forEach(g => g.querySelectorAll('button').forEach(b => { const q = g.dataset.seg === 'quality', v = b.dataset.v, on = (q && !can(S.quality) ? 'best' : String(S[g.dataset.seg])) === v; b.setAttribute('aria-checked', on); b.disabled = !!busy || q && !can(v); if (v === 'gop') b.title = can(v) ? 'AI của Kenrori: nét liền và gọn hơn, chạy lâu hơn' : 'Chỉ có khi phóng 4 lần, không dùng cho manga, ảnh chụp hay khi giữ lại lưới chấm' }))
      $('backend').disabled = $('best').disabled = !!busy; list()
      const go = A('run'), tr = A('try'), done = items.filter(i => i.blob || i === held), W = items.filter(i => i.key !== keyOf(i) || i.st !== 'done'), lab = go.querySelector('span')
      const fin = !busy && items.length && !W.length; go.classList.toggle('pri', !busy && !fin); A('zip').classList.toggle('pri', !!fin); A('save').classList.toggle('pri', !!fin && items.length === 1); $('est').hidden = !!busy || !!fin; go.querySelector('svg').outerHTML = ic(busy ? 'stop' : 'bolt'); tr.hidden = !!busy
      lab.textContent = busy ? 'Dừng lại' : !W.length && items.length ? 'Phóng lại' : items.length > 1 ? `Phóng ${N(W.length)} ảnh${W.length < items.length ? ' còn lại' : ''}` : 'Phóng ảnh'
      const out = !busy && done.length; $('done').hidden = !out; A('save').hidden = !cur || !(cur.blob || cur === held); A('zip').hidden = done.length < 2; A('zip').querySelector('span').textContent = `Tải ${N(done.length)} ảnh (ZIP)`; if (send) A('send').hidden = A('save').hidden && !(opt.onSendAll && done.length)
      if (!cur) return
      const est = $('est'), G = W.length ? W : items
      try {
        const L = []; for (const it of G) L.push([it, await E.plan(it.w, it.h, cfg(it))])
        const me = await E.plan(cur.w, cur.h, cfg(cur)), side = await E.trySize(cfg(cur)); if (dead || my !== syn) return
        const good = L.filter(([, p]) => !p.tooBig), big = L.length - good.length, ms = [...new Map(good.flatMap(([, p]) => [p.model, ...(p.dots ? [p.dots.model] : [])]).map(m => [m.id, m])).values()], need = []
        for (const m of ms) if (!await E.cached(m)) need.push(m)
        if (dead || my !== syn) return
        $('dim').textContent = `${N(cur.w)} × ${N(cur.h)} → ${N(me.width)} × ${N(me.height)}`; tr.disabled = cur.w <= side && cur.h <= side
        go.disabled = !busy && !good.length; est.classList.toggle('bad', !good.length)
        if (!good.length) { est.textContent = `${items.length > 1 ? 'Các ảnh này' : 'Ảnh này'} quá lớn để phóng ${S.scale} lần trên máy này. Tối đa khoảng ${(me.maxIn / 1e6).toFixed(1).replace('.', ',')} triệu điểm ảnh${S.scale === 4 ? ', hoặc chọn 2 lần' : ''}.`; return }
        if (fin) return
        const many = items.length > 1, secs = good.every(([, p]) => speed(p.model)) ? good.reduce((a, [, p]) => a + cost(p), 0) : 0, c = cfg(cur), pickd = S.profile === 'auto' || S.noise === 'auto' || S.dots === 'auto' && c.dots || S.lines === 'auto' && c.lines
        est.innerHTML = [pickd ? `${many ? 'Ảnh này' : 'Tự chọn'}: <b>${tag(c)}</b>${S.noise === 'auto' && cur.auto.q ? `, vì là JPG chất lượng ${cur.auto.q}` : ''}.${S.profile === 'auto' && c.profile !== 'ink' ? ' Ảnh chụp và ảnh scan thì bạn chọn tay.' : ''}<br>` : '', secs ? `${many ? `${N(good.length)} ảnh mất khoảng` : 'Khoảng'} <b>${time(secs)}</b> trên máy này.` : `${many ? `${N(good.length)} ảnh, chia` : 'Chia'} thành <b>${N(good.reduce((a, [, p]) => a + p.tiles, 0))}</b> ô.`, need.length ? `Cần tải AI <b>${MB(need.reduce((a, m) => a + m.bytes, 11.2e6))}</b> trong lần đầu.` : 'AI đã có sẵn trên máy.', !secs && good.some(([, p]) => p.model.style === 'gop') ? 'Nét gọn chạy lâu hơn nhiều nếu máy không dùng được card đồ họa, nên bấm Thử một vùng trước.' : '', big ? `<b>${N(big)}</b> ảnh quá lớn, sẽ bỏ qua.` : ''].filter(Boolean).join(' ')
      } catch (e) { est.textContent = 'Không đọc được danh sách AI. Kiểm tra mạng rồi tải lại trang.'; est.classList.add('bad'); go.disabled = true }
    }

    /* ---- mở ảnh ---- */
    const decode = async f => { try { return await createImageBitmap(f) } catch (e) { throw Error('Không mở được ảnh. Hãy thử lưu lại thành PNG hoặc JPG.') } }
    const draw = (cv, src, w = src.width, h = src.height) => { cv.width = w; cv.height = h; cv.getContext('2d').drawImage(src, 0, 0, w, h) }
    async function read(file, title) {
      if (!/^image\/(png|jpe?g|webp|avif|gif|bmp)$/.test(file.type || 'image/png')) throw Error('Tệp này không phải ảnh PNG, JPG hoặc WebP.')
      if (file.size > 60e6) throw Error('Tệp ảnh quá nặng, tối đa 60 MB.')
      const bm = await decode(file), w = bm.width, h = bm.height, lim = dev.maxOut / 4
      if (w * h > lim) { bm.close(); throw Error(`Ảnh ${N(w)} × ${N(h)} đã lớn hơn mức máy này phóng được (${(lim / 1e6).toFixed(1).replace('.', ',')} triệu điểm ảnh).`) }
      const k = Math.min(1, 132 / Math.min(w, h)), c = document.createElement('canvas'); draw(c, bm, Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k)))
      const s = document.createElement('canvas'), sw = Math.min(w, 512), sh = Math.min(h, 512); s.width = sw; s.height = sh; const g = s.getContext('2d', { willReadFrequently: true }); g.drawImage(bm, -((w - sw) >> 4 << 3), -((h - sh) >> 4 << 3)); bm.close()
      const auto = await KUEngine.guess(file, g.getImageData(0, 0, sw, sh)), th = await toBlob(c, 'image/png')
      return { id: ++nid, file, name: title || file.name || 'Ảnh dán', w, h, auto, thumb: URL.createObjectURL(th), st: 'wait', key: '', blob: null, old: null, err: '' }
    }
    async function openAll(files, title) {
      const my = ++seq, F = [...files], room = MAX - items.length, bad = []; $('err').textContent = ''; if (!F.length) return
      if (busy) return say('Đang chạy. Bấm Dừng lại rồi thêm ảnh.', true)
      let first = null
      for (const f of F.slice(0, room)) { try { const it = await read(f, title); if (dead || my !== seq) return URL.revokeObjectURL(it.thumb); items.push(it); first ||= it; if (F.length > 3) { root.querySelector('.ku-drop').hidden = true; root.querySelector('.ku-view').hidden = root.querySelector('.ku-set').hidden = false; if (!cur) await select(it); else list(); say(`Đang mở ảnh, ${N(items.length)} / ${N(Math.min(F.length, room))}`) } } catch (e) { bad.push(F.length > 1 ? `${f.name}: ${e.message}` : e.message) } }
      if (F.length > room) bad.push(`Mỗi lần làm được tối đa ${MAX} ảnh, đã bỏ qua ${N(F.length - Math.max(0, room))} ảnh.`)
      if (first) { root.querySelector('.ku-drop').hidden = true; root.querySelector('.ku-view').hidden = root.querySelector('.ku-set').hidden = false; await select(first) }
      const t = bad.slice(0, 3).join(' ') + (bad.length > 3 ? ` Và ${bad.length - 3} ảnh khác.` : ''); $('err').textContent = items.length ? '' : t; say(t, !!t)
    }
    /* Ảnh đang xem giữ kết quả ở khung vẽ, rời đi mới cất thành tệp để đỡ tốn thời gian và bộ nhớ */
    async function keep() { const it = held; if (!it) return; it.blob = await toBlob(after, 'image/png'); if (held === it) held = null }
    const wipe = () => { tried = null; for (const k of ['tnew', 'told', 'tbox']) { $(k).hidden = true; if (k !== 'tbox') $(k).replaceChildren() } }
    const tags = () => { const c = $('cmp').checked; $('cmpw').querySelector('span').textContent = `So với lần ${tried ? 'thử' : 'chạy'} trước`; $('tl').textContent = tried ? (c ? tried.was : 'Ảnh gốc') : c ? 'Lần trước' : 'Ảnh gốc'; $('tr').textContent = tried ? tried.now : live?.it === cur ? 'Đang xử lý' : cur && (cur.blob || cur === held) ? `Sau ${Math.round(after.width / before.width)} lần` : 'Chưa xử lý'
      $('hint').textContent = tried ? 'Chỉ phần trong khung được phóng thử. Kéo ảnh sang chỗ khác rồi thử lại, hoặc đổi thiết lập để so hai lần thử.' : 'Kéo vạch trắng để so sánh. Bấm đúp vào ảnh để soi gần, rồi kéo để di chuyển.' }
    async function select(it) {
      if (it === cur) return sync(); try { await keep() } catch (e) { if (held) { held.st = 'wait'; held.key = '' } held = null; say(e.message, true) }
      cur = it; wipe(); prev.width = prev.height = 1; prev.hidden = true; before.hidden = false; $('cmp').checked = false; $('cmpw').hidden = true; if (!it) return
      const bm = await decode(it.file).catch(() => null); if (dead || cur !== it || !bm) return bm?.close(); draw(before, bm); shown = it; bm.close(); $('name').textContent = it.name
      const r = it.w / it.h; stage.style.setProperty('--ar', it.w + ' / ' + it.h); stage.style.setProperty('--mw', Math.round(Math.max(1, innerHeight * .68 * r)) + 'px'); z = 1; tx = ty = 0; split(50); view()
      if (live?.it === it && live.out) { after.width = live.out.width; after.height = live.out.height; after.getContext('2d').drawImage(before, 0, 0, after.width, after.height); after.getContext('2d').putImageData(live.out, 0, 0); live.ctx = after.getContext('2d') }
      else if (held === it) { /* vừa chạy xong trong lúc mở ảnh: khung vẽ đã có kết quả */ }
      else if (it.blob) { const o = await decode(it.blob); if (cur !== it) return o.close(); if (held !== it) draw(after, o); o.close() } else draw(after, before)
      if (it.err) say(`${it.name}: ${it.err}`, true); tags(); await old(it); sync()
    }
    async function old(it) { if (!it.old || busy) return; const o = await decode(it.old).catch(() => null); if (!o || cur !== it) return o?.close(); if (o.width === after.width && o.height === after.height) { draw(prev, o); $('cmpw').hidden = false } o.close() }
    async function drop1(id) {
      const i = items.findIndex(x => x.id === id); if (i < 0 || busy) return; const it = items[i]; items.splice(i, 1); URL.revokeObjectURL(it.thumb); if (held === it) held = null; seq++
      if (!items.length) { cur = null; root.classList.remove('ran'); wipe(); $('list').replaceChildren(); say(''); root.querySelector('.ku-drop').hidden = false; root.querySelector('.ku-view').hidden = root.querySelector('.ku-set').hidden = true; return }
      if (cur === it) { cur = null; await select(items[Math.min(i, items.length - 1)]) } else sync()
    }

    /* ---- chạy ---- */
    const pixels = async it => { if (it === shown) return before.getContext('2d').getImageData(0, 0, it.w, it.h); const bm = await decode(it.file), c = document.createElement('canvas'); draw(c, bm); bm.close(); return c.getContext('2d').getImageData(0, 0, it.w, it.h) }
    const GLOBAL = /Không tải được|mã kiểm tra|khởi động|Failed to fetch|NetworkError|Load failed/i
    async function begin(kind) { busy = kind; halt = false; root.classList.add('busy', 'ran'); if (innerWidth <= 900 && stage.getBoundingClientRect().top < 0) root.querySelector('.ku-view').scrollIntoView({ block: 'start' }); pr.hidden = false; bar.removeAttribute('value'); say('Đang chuẩn bị AI…'); sync(); try { return await navigator.wakeLock?.request('screen') } catch (e) { } }
    const loads = { onLoad: (a, b) => { if (a < b) { bar.max = b; bar.value = a; say(`Đang tải AI, ${MB(a)} / ${MB(b)}`) } else { bar.removeAttribute('value'); say('Đang khởi động AI…') } } }
    const retry = gpu => say(gpu ? 'Card đồ họa không chạy được, chuyển sang CPU…' : 'Máy thiếu bộ nhớ, thử lại với ô nhỏ hơn…')
    async function run() {
      if (busy) { halt = true; return E.cancel() }
      if (!isSecureContext) return say('Cần mở qua HTTPS.', true)
      let Q = items.filter(i => i.key !== keyOf(i) || i.st !== 'done'); if (!Q.length) Q = items.slice()
      const lock = await begin('run'); wipe(); let ok = 0, bad = 0, t00 = performance.now(), last = null, fatal = ''
      try { await keep() } catch (e) { held = null }
      // Ảnh dùng chung một AI thì làm liền nhau, khỏi nạp lại nhiều lần
      const J = []; for (const it of Q) { const c = cfg(it), p = await E.plan(it.w, it.h, c); if (p.tooBig) { it.st = 'err'; it.err = `quá lớn để phóng ${c.scale} lần`; bad++ } else J.push({ it, c, p, k: keyOf(it) }) }
      const order = [...new Set(J.map(j => j.p.model.id))]; J.sort((a, b) => order.indexOf(a.p.model.id) - order.indexOf(b.p.model.id))
      let follow = true; const total = J.reduce((a, j) => a + j.p.tiles, 0); let past = 0
      for (const [n, { it, c, p, k }] of J.entries()) {
        if (halt || dead) break
        const was = it.st, L = live = { it, out: null, ctx: null }; it.st = 'run'; it.err = ''; if (it.blob) it.old = it.blob
        if (follow && cur !== it) await select(it); else if (shown === it) { draw(after, before); $('cmp').checked = false; prev.hidden = true; before.hidden = false; $('cmpw').hidden = true }
        tags(); list(); const seen = cur; let t0 = 0, dots = false; const head = J.length > 1 ? `Ảnh ${N(n + 1)} / ${N(J.length)}. ` : ''
        try {
          const res = await E.run(await pixels(it), {
            ...c, ...loads,
            onStage: (s, gpu) => { dots = s === 'dots' || dots && s !== 'run'; if (s === 'run') t0 = performance.now(); if (s === 'filter') { bar.removeAttribute('value'); say(head + 'Đang chỉnh nét lần cuối…') } if (s === 'lines') { bar.removeAttribute('value'); say(head + 'Đang vẽ lại nét…') } if (s === 'retry') { retry(gpu); L.out = L.ctx = null } },
            onTile: (out, x, y, w, h) => { L.out = out; if (cur !== it || dead) { L.ctx = null; return } if (!L.ctx) { after.width = out.width; after.height = out.height; L.ctx = after.getContext('2d'); L.ctx.drawImage(before, 0, 0, out.width, out.height); L.ctx.putImageData(out, 0, 0, 0, 0, w + x, h + y) } L.ctx.putImageData(out, 0, 0, x, y, w, h) },
            onProgress: (d, t, ms) => { if (dots) { bar.max = Math.max(1, t); bar.value = d; return say(head + `${c.quality === 'gop' ? 'Đang làm sạch ảnh' : 'Đang xóa lưới chấm'}, ${N(d)} / ${N(t)} ô`) } const rest = J.slice(n + 1).reduce((a, j) => a + (speed(j.p.model) || (d ? (performance.now() - t0) / 1000 / d : 0)) * j.p.tiles, 0), f = t ? d / t : 1; bar.max = Math.max(1, total); bar.value = past + f * p.tiles; bit(f); say(head + (d ? `Xong ${N(d)} / ${N(t)} ô${ms ? `, còn khoảng ${time(ms / 1000 + rest)}` : ''}` : 'Đang chạy AI…')) }
          })
          if (dead) return; past += p.tiles; learn(res.model, (performance.now() - t0) / 1000 / p.tiles); last = res; live = null; if (res.dots) learn(res.dots.model, res.dots.ms / 1000 / res.dots.tiles)
          if (cur === it) { after.width = res.out.width; after.height = res.out.height; after.getContext('2d').putImageData(res.out, 0, 0); held = it; it.blob = null }
          else { const o = document.createElement('canvas'); o.width = res.out.width; o.height = res.out.height; o.getContext('2d').putImageData(res.out, 0, 0); it.blob = await toBlob(o, 'image/png') }
          it.st = 'done'; it.key = k; ok++; if (J.length > 1 && held) await keep()
        } catch (e) {
          live = null; if (dead) return; if (cur === it) { it.old ? await decode(it.old).then(o => { draw(after, o); o.close() }, () => draw(after, before)) : draw(after, before) }
          if (e.name === 'Cancelled') { it.st = it.blob ? 'done' : 'wait'; halt = true; break }
          it.st = it.blob ? was : 'err'; it.err = e.message || 'không xử lý được'; bad++; if (GLOBAL.test(it.err)) { fatal = it.err; it.err = ''; if (it.st === 'err') it.st = 'wait'; break }
        }
        if (cur !== seen && cur !== it) follow = false // người dùng tự mở ảnh khác thì không kéo họ đi theo nữa
        tags()
      }
      try { lock?.release() } catch (e) { } busy = ''; root.classList.remove('busy'); live = null; if (dead) return; pr.hidden = true
      const by = last ? (last.gpu ? 'dùng card đồ họa' : `dùng ${last.workers} nhân CPU`) : '', el = time((performance.now() - t00) / 1000)
      if (fatal) say(fatal, true); else if (halt) say(items.length > 1 && ok ? `Đã dừng. Xong ${N(ok)} ảnh, bấm Phóng để làm nốt.` : 'Đã dừng.')
      else if (items.length === 1 && bad) say(`${items[0].err[0].toUpperCase()}${items[0].err.slice(1)}`, true)
      else say(J.length > 1 || bad ? `Xong ${N(ok)} ảnh sau ${el}${by ? ', ' + by : ''}.${bad ? ` ${N(bad)} ảnh không làm được, bấm vào ảnh có dấu ! để xem lý do.` : ''}` : `Xong sau ${el}, ${by}.`, bad > 0)
      tags(); if (cur) await old(cur); sync()
    }

    /* ---- thử một vùng ---- */
    function hot(side) { // chỗ nhiều nét nhất, thường là mặt hoặc chữ
      const w = cur.w, h = cur.h, k = Math.min(1, 256 / Math.max(w, h)), c = document.createElement('canvas'); draw(c, before, Math.max(2, Math.round(w * k)), Math.max(2, Math.round(h * k)))
      const W = c.width, H = c.height, d = c.getContext('2d').getImageData(0, 0, W, H).data, I = new Float64Array((W + 1) * (H + 1)), L = (x, y) => d[4 * (Math.min(y, H - 1) * W + Math.min(x, W - 1)) + 1]
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) I[(y + 1) * (W + 1) + x + 1] = Math.abs(L(x, y) - L(x + 1, y)) + Math.abs(L(x, y) - L(x, y + 1)) + I[y * (W + 1) + x + 1] + I[(y + 1) * (W + 1) + x] - I[y * (W + 1) + x]
      const s = Math.max(1, Math.round(side * k)), sw = Math.min(s, W), sh = Math.min(s, H); let best = -1, at = [w / 2, h / 2]
      for (let y = 0; y + sh <= H; y += 2) for (let x = 0; x + sw <= W; x += 2) { const m = Math.hypot((x + sw / 2) / W - .5, (y + sh / 2) / H - .42), v = (I[(y + sh) * (W + 1) + x + sw] - I[y * (W + 1) + x + sw] - I[(y + sh) * (W + 1) + x] + I[y * (W + 1) + x]) * (1 - m * .8); if (v > best) { best = v; at = [(x + sw / 2) / k, (y + sh / 2) / k] } }
      return at
    }
    async function sample() {
      if (busy || !cur) return; const it = cur, c = cfg(it), side = await E.trySize(c), w = Math.min(side, it.w), h = Math.min(side, it.h), old = tried
      const at = [mid[0] * it.w, mid[1] * it.h]
      let r; if (old && old.r.w === w && Math.abs(at[0] - old.r.x - w / 2) < w / 3 && Math.abs(at[1] - old.r.y - h / 2) < h / 3) r = old.r
      else { const [x, y] = z > 1.05 ? at : hot(side); r = { x: Math.round(Math.min(it.w - w, Math.max(0, x - w / 2))), y: Math.round(Math.min(it.h - h, Math.max(0, y - h / 2))), w, h } }
      const lock = await begin('try'), box = e => { e.style.cssText = `--l:${r.x / it.w * 100}%;--t:${r.y / it.h * 100}%;--w:${r.w / it.w * 100}%;--h:${r.h / it.h * 100}%`; e.hidden = false }
      box($('tbox')); if (z <= 1.05 || r !== old?.r) { z = Math.max(1, Math.min(24, .86 / Math.max(w / it.w, h / it.h))); look((r.x + w / 2) / it.w, (r.y + h / 2) / it.h); split(50) }
      try {
        const t = performance.now(), res = await E.sample(before.getContext('2d').getImageData(0, 0, it.w, it.h), r, { ...c, ...loads, onStage: (s, g) => { if (s === 'dots') say(c.quality === 'gop' ? 'Đang làm sạch ảnh…' : 'Đang xóa lưới chấm…'); if (s === 'run') say('Đang thử…'); if (s === 'lines') say('Đang vẽ lại nét…'); if (s === 'retry') retry(g) }, onProgress: (d, n) => { bar.max = Math.max(1, n); bar.value = d } })
        if (dead || cur !== it) return; const cv = document.createElement('canvas'); cv.width = res.out.width; cv.height = res.out.height; cv.getContext('2d').putImageData(res.out, 0, 0)
        const now = `Thử: ${tag(c)}${c.quality === 'lite' ? ', nhẹ máy' : ''}`, same = old && old.r === r && old.now !== now
        if (same) { $('told').replaceChildren(old.cv); box($('told')) } else { $('told').replaceChildren(); $('told').hidden = true }
        tried = { r, cv, now, was: same ? old.now.replace('Thử:', 'Trước:') : '' }; $('tnew').replaceChildren(cv); box($('tnew')); $('cmpw').hidden = !same; $('cmp').checked = false; $('told').hidden = true
        const n = (await E.plan(it.w, it.h, c)).tiles, sec = (res.ms / 1000) / Math.max(1, (await E.plan(r.w + 32, r.h + 32, c)).tiles); if (!speed(res.model)) learn(res.model, sec)
        say(`Thử xong sau ${time((performance.now() - t) / 1000)}. Cả ảnh mất khoảng ${time((speed(res.model) || sec) * n)}.`)
      } catch (e) { if (!old) wipe(); if (!dead) e.name === 'Cancelled' ? say('Đã dừng.') : say(e.message || 'Không thử được vùng này.', true) }
      finally { try { lock?.release() } catch (e) { } busy = ''; root.classList.remove('busy'); if (!dead) { pr.hidden = true; tags(); sync() } }
    }

    /* ---- lưu ---- */
    const FM = { png: ['image/png'], webp: ['image/webp', .92], jpg: ['image/jpeg', .93] }
    async function out(it, fmt) {
      if (fmt === 'png' && it.blob) return it.blob; let cv = it === held || (it === cur && !tried) ? after : null
      if (!cv || fmt === 'jpg') { const s = cv || await decode(it.blob), c = document.createElement('canvas'); c.width = s.width; c.height = s.height; const g = c.getContext('2d'); if (fmt === 'jpg') { g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height) } g.drawImage(s, 0, 0); s.close?.(); cv = c }
      return toBlob(cv, ...FM[fmt])
    }
    const nameOf = (it, ext) => it.name.replace(/\.[a-z0-9]{2,5}$/i, '').replace(/[\\/:*?"<>|]/g, '_') + `-${JSON.parse(it.key).scale}x.` + ext
    const finished = () => items.filter(i => i.blob || i === held)
    async function all(fmt) { const R = [], used = new Set(), D = finished(); for (const [i, it] of D.entries()) { say(`Đang gom ảnh ${N(i + 1)} / ${N(D.length)}…`); const b = await out(it, fmt), n = nameOf(it, fmt); let m = n, k = 2; while (used.has(m.toLowerCase())) m = n.replace(/(\.\w+)$/, ` (${k++})$1`); used.add(m.toLowerCase()); R.push({ blob: b, name: m }) } return R }

    root.addEventListener('click', async e => {
      const s = e.target.closest('[data-seg] button'); if (s) { const k = s.parentElement.dataset.seg, v = s.dataset.v; S[k] = k === 'scale' || (k === 'noise' && v !== 'auto') ? +v : v; ls.set('set4', S); return sync() }
      const i = e.target.closest('[data-i]'); if (i) { const it = items.find(x => x.id === +i.dataset.i); if (it && it !== cur) await select(it); return }
      const x = e.target.closest('[data-x]'); if (x) return drop1(+x.dataset.x)
      const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return
      if (a === 'pick') $('file').click(); else if (a === 'in') zoom(z * 1.5); else if (a === 'out') zoom(z / 1.5); else if (a === 'fit') zoom(1); else if (a === 'full') full(); else if (a === 'run') run(); else if (a === 'try') sample()
      else if (a === 'clear') { await E.clearCache(); say('Đã xóa AI khỏi máy. Lần sau sẽ tải lại.'); sync() }
      else if (a === 'sample') { try { const r = await fetch(E.base + 'sample.webp'); if (!r.ok) throw 0; openAll([await r.blob()], 'Ảnh mẫu.webp') } catch (x) { $('err').textContent = 'Không tải được ảnh mẫu.' } }
      else if (a === 'save' || a === 'zip' || a === 'send') {
        const b = e.target.closest('button'), f = S.fmt; b.disabled = true
        try {
          if (a === 'save') { say('Đang xuất ảnh…'); const o = await out(cur, f), n = nameOf(cur, f); down(o, n); say(`Đã lưu ${n}, ${MB(o.size)}.`) }
          else if (a === 'zip') { const L = await all(f), o = await zip(L), n = `Kenrori ${L.length} ảnh ${S.scale}x.zip`; down(o, n); say(`Đã lưu ${n}, ${MB(o.size)}.`) }
          else if (opt.onSendAll && finished().length > 1) opt.onSendAll(await all('png')); else send(await out(cur, 'png'), nameOf(cur, 'png'))
        } catch (x) { say(x.message, true) } finally { b.disabled = false }
      }
    })
    root.querySelectorAll('[data-seg]').forEach(g => g.addEventListener('keydown', e => { const L = [...g.querySelectorAll('button:not(:disabled)')], i = L.indexOf(document.activeElement), d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d || i < 0) return; e.preventDefault(); const b = L[(i + d + L.length) % L.length]; b.focus(); b.click() }))
    $('file').onchange = e => { const F = [...e.target.files]; e.target.value = ''; openAll(F) }
    $('backend').onchange = $('best').onchange = sync; $('fmt').onchange = e => { S.fmt = e.target.value; ls.set('set4', S) }
    $('cmp').onchange = e => { const on = e.target.checked; if (tried) $('told').hidden = !on; else { prev.hidden = !on; before.hidden = on } tags() }
    const over = e => { if ([...(e.dataTransfer?.types || [])].includes('Files')) { e.preventDefault(); root.classList.add('over') } }, leave = e => { if (!e.relatedTarget) root.classList.remove('over') }
    const drop = e => { root.classList.remove('over'); const F = e.dataTransfer?.files; if (F?.length) { e.preventDefault(); openAll(F) } }, paste = e => { if (/^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName)) return; const F = [...(e.clipboardData?.files || [])].filter(f => /^image\//.test(f.type)); if (F.length) { e.preventDefault(); openAll(F, F.length === 1 ? 'Ảnh dán.png' : '') } }
    addEventListener('dragover', over); addEventListener('dragleave', leave); addEventListener('drop', drop); addEventListener('paste', paste)
    sync()
    return { open: (f, title) => openAll([f], title), openAll: F => openAll(F), busy: () => !!busy, dispose() { dead = true; if (fs === 'api') document.exitFullscreen().catch(() => { }); fsDone(''); document.removeEventListener('fullscreenchange', fsChange); removeEventListener('keydown', fsKey, true); seq++; halt = true; E.dispose(); ro.disconnect(); items.forEach(i => URL.revokeObjectURL(i.thumb)); removeEventListener('dragover', over); removeEventListener('dragleave', leave); removeEventListener('drop', drop); removeEventListener('paste', paste); el.replaceChildren() } }
  }
  window.KUpscaler = { mount, zip, version: 'P4' }
})()
