/* Kenrori Upscaler P3 - giao diện, gắn được vào trang bất kỳ.
   KUpscaler.mount(el, { base, onSend(blob, tên), sendLabel }) -> { open(file), dispose() } */
(() => {
  const P = {
    img: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m3 17 6-6 5 5 3-3 4 4M16 8.5h.01"/>', plus: '<path d="M5 12h14M12 5v14"/>', minus: '<path d="M5 12h14"/>', fit: '<path d="M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5"/>',
    split: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4"/>', swap: '<path d="M4 8h13l-3-3M20 16H7l3 3"/>', save: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>', bolt: '<path d="M13 2 5 14h6l-1 8 8-12h-6z"/>'
  }, ic = k => `<svg viewBox="0 0 24 24" aria-hidden="true">${P[k]}</svg>`
  const N = n => Math.round(n).toLocaleString('vi-VN'), MB = b => (b / 1e6).toFixed(b < 1e7 ? 1 : 0).replace('.', ',') + ' MB'
  const time = s => s < 60 ? `${Math.max(1, Math.round(s))} giây` : s < 3600 ? `${Math.floor(s / 60)} phút${Math.round(s % 60) && s < 600 ? ` ${Math.round(s % 60)} giây` : ''}` : `${(s / 3600).toFixed(1).replace('.', ',')} giờ`
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  const ls = { get(k) { try { return JSON.parse(localStorage.getItem('ku:' + k)) } catch (e) { return null } }, set(k, v) { try { localStorage.setItem('ku:' + k, JSON.stringify(v)) } catch (e) { } } }
  const seg = (name, label, opts) => `<fieldset class="ku-f"><legend>${label}</legend><div class="ku-seg" role="radiogroup" aria-label="${label}" data-seg="${name}">${opts.map(([v, l]) => `<button type="button" role="radio" data-v="${v}">${l}</button>`).join('')}</div></fieldset>`

  function mount(el, opt = {}) {
    const E = KUEngine.create(opt.base), dev = E.device(), send = opt.onSend
    el.innerHTML = `<div class="ku"><div class="ku-drop">${ic('img')}<b>Chọn ảnh cần phóng to</b><p>Bấm nút bên dưới, thả ảnh vào đây hoặc dán bằng Ctrl+V. Nhận PNG, JPG, WebP.</p><div class="ku-row"><button type="button" class="ku-btn pri" data-a="pick">${ic('plus')}Chọn ảnh</button><button type="button" class="ku-btn" data-a="sample">Thử với ảnh mẫu</button></div><p>Ảnh được xử lý ngay trên máy bạn, không gửi đi đâu.</p><p class="ku-msg bad" data-r="err" role="alert"></p></div>
<div class="ku-view" hidden><div class="ku-bar"><div class="ku-name"><b data-r="name"></b><small data-r="dim"></small></div><button type="button" class="ku-ico" data-a="out" aria-label="Thu nhỏ khung xem">${ic('minus')}</button><span class="ku-z" data-r="z">100%</span><button type="button" class="ku-ico" data-a="in" aria-label="Phóng to khung xem">${ic('plus')}</button><button type="button" class="ku-ico" data-a="fit" aria-label="Vừa khung">${ic('fit')}</button><button type="button" class="ku-ico" data-a="pick" aria-label="Đổi ảnh khác" title="Đổi ảnh khác">${ic('swap')}</button></div>
<div class="ku-stage" data-r="stage"><div class="ku-r"><canvas data-r="after"></canvas></div><div class="ku-l"><canvas data-r="before"></canvas><canvas data-r="prev" hidden></canvas></div><span class="ku-tag l" data-r="tl">Ảnh gốc</span><span class="ku-tag r" data-r="tr">Chưa xử lý</span><div class="ku-div" data-r="div" role="slider" tabindex="0" aria-label="Kéo để so sánh trước và sau" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50"><i>${ic('split')}</i></div></div>
<p class="ku-hint" data-r="hint">Kéo vạch trắng để so sánh. Bấm đúp vào ảnh để soi gần, rồi kéo để di chuyển.</p></div>
<div class="ku-set" hidden>${seg('scale', 'Phóng to', [['2', '2 lần'], ['4', '4 lần']])}${seg('profile', 'Loại ảnh', [['art', 'Tranh, anime'], ['ink', 'Manga, chữ'], ['jpeg', 'JPG bị vỡ']])}${seg('noise', 'Khử nhiễu', [['0', 'Giữ nét gốc'], ['1', 'Khử nhẹ']])}${seg('quality', 'Ưu tiên', [['best', 'Đẹp nhất'], ['lite', 'Nhẹ máy']])}
<details><summary>Tùy chọn thêm</summary><div class="ku-f"><label>Chạy bằng<select data-r="backend"><option value="auto">Tự động (thử card đồ họa trước)</option><option value="cpu">Chỉ dùng CPU</option></select></label></div><div class="ku-f" data-r="v3w"><label>AI cho mức Đẹp nhất<select data-r="best"><option value="best">Swin UNet V3, mới hơn</option><option value="art">Swin UNet Art, bản ổn định</option></select></label></div><button type="button" class="ku-lnk" data-a="clear">Xóa AI đã tải khỏi máy</button></details>
<p class="ku-est" data-r="est"></p><button type="button" class="ku-btn pri ku-go" data-a="run">${ic('bolt')}<span>Phóng ảnh</span></button>
<div class="ku-pr" data-r="pr" hidden><progress max="1" value="0"></progress></div><div class="ku-msg" data-r="msg" role="status" aria-live="polite"></div>
<div class="ku-done" data-r="done" hidden><button type="button" class="ku-btn" data-a="png">${ic('save')}Tải PNG</button><button type="button" class="ku-btn" data-a="webp">${ic('save')}Tải WebP</button>${send ? `<button type="button" class="ku-btn w" data-a="send">${esc(opt.sendLabel || 'Gửi sang công cụ khác')}</button>` : ''}<label class="ku-row w" data-r="cmpw" hidden><input type="checkbox" data-r="cmp"> So với lần chạy trước</label></div></div>
<input type="file" accept="image/png,image/jpeg,image/webp,image/avif,image/gif" hidden data-r="file"></div>`
    const root = el.firstElementChild, $ = r => root.querySelector(`[data-r="${r}"]`), A = a => root.querySelector(`[data-a="${a}"]`)
    const before = $('before'), after = $('after'), prev = $('prev'), stage = $('stage'), msg = $('msg'), pr = $('pr'), bar = pr.firstElementChild
    const S = { scale: 2, profile: 'art', noise: 0, quality: dev.small ? 'lite' : 'best', ...(ls.get('set') || {}) }
    let name = '', token = 0, busy = false, hasOut = false, z = 1, tx = 0, ty = 0, dead = false, v3 = true
    E.models().then(L => { v3 = L.some(m => m.file.startsWith('v3-')); $('v3w').hidden = !v3; sync() }, () => { })
    const cfg = () => ({ scale: S.scale, profile: S.profile, noise: S.noise, quality: S.scale === 4 ? 'best' : S.quality === 'best' ? $('best').value : 'lite', backend: $('backend').value })
    const say = (t, bad) => { msg.textContent = t || ''; msg.classList.toggle('bad', !!bad) }

    /* ---- khung xem: kéo vạch, phóng to, kéo ảnh ---- */
    const view = () => { const w = stage.clientWidth, h = stage.clientHeight; tx = Math.min(0, Math.max(tx, w - w * z)); ty = Math.min(0, Math.max(ty, h - h * z)); stage.style.setProperty('--z', z); stage.style.setProperty('--tx0', tx + 'px'); stage.style.setProperty('--ty0', ty + 'px'); stage.classList.toggle('zoomed', z > 1); $('z').textContent = Math.round(z * 100) + '%' }
    const zoom = (nz, px = stage.clientWidth / 2, py = stage.clientHeight / 2) => { nz = Math.min(12, Math.max(1, nz)); tx = px - (px - tx) * nz / z; ty = py - (py - ty) * nz / z; z = nz; view() }
    const split = v => { v = Math.min(100, Math.max(0, v)); stage.style.setProperty('--x', v + '%'); $('div').setAttribute('aria-valuenow', Math.round(v)) }
    const pts = new Map(); let mode = '', dist = 0
    stage.addEventListener('pointerdown', e => { if (e.button > 0) return; pts.set(e.pointerId, [e.clientX, e.clientY]); if (pts.size === 2) { const [a, b] = [...pts.values()]; dist = Math.hypot(a[0] - b[0], a[1] - b[1]); mode = 'pinch' } else { mode = e.target.closest('.ku-div') || z === 1 ? 'split' : 'pan'; if (mode === 'split' && (e.pointerType === 'mouse' || e.target.closest('.ku-div'))) split((e.clientX - stage.getBoundingClientRect().left) / stage.clientWidth * 100) } try { stage.setPointerCapture(e.pointerId) } catch (x) { } })
    stage.addEventListener('pointermove', e => { const o = pts.get(e.pointerId); if (!o) return; pts.set(e.pointerId, [e.clientX, e.clientY]); const r = stage.getBoundingClientRect(); if (mode === 'split') split((e.clientX - r.left) / r.width * 100); else if (mode === 'pan') { tx += e.clientX - o[0]; ty += e.clientY - o[1]; view() } else if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (dist) zoom(z * d / dist, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top); dist = d } })
    const up = e => { pts.delete(e.pointerId); if (!pts.size) mode = '' }; stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up)
    stage.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey && z === 1) return; e.preventDefault(); const r = stage.getBoundingClientRect(); zoom(z * Math.exp(-e.deltaY * .002), e.clientX - r.left, e.clientY - r.top) }, { passive: false })
    stage.addEventListener('dblclick', e => { if (e.target.closest('.ku-div')) return; const r = stage.getBoundingClientRect(); z > 1 ? zoom(1) : zoom(4, e.clientX - r.left, e.clientY - r.top) })
    $('div').addEventListener('keydown', e => { const d = { ArrowLeft: -2, ArrowRight: 2, PageDown: -10, PageUp: 10 }[e.key], v = +$('div').getAttribute('aria-valuenow'); if (d) split(v + d); else if (e.key === 'Home') split(0); else if (e.key === 'End') split(100); else return; e.preventDefault() })
    const ro = new ResizeObserver(view); ro.observe(stage)

    /* ---- thiết lập và ước tính ---- */
    const speed = () => ls.get('speed') || {}
    async function sync() {
      if (dead) return
      root.querySelectorAll('[data-seg]').forEach(g => g.querySelectorAll('button').forEach(b => { const on = String(S[g.dataset.seg]) === b.dataset.v; b.setAttribute('aria-checked', on); b.disabled = busy || (g.dataset.seg === 'quality' && S.scale === 4) }))
      $('backend').disabled = $('best').disabled = busy; A('run').classList.toggle('pri', !busy); A('run').querySelector('span').textContent = busy ? 'Dừng lại' : `Phóng ảnh ${S.scale} lần`
      if (!before.width || !name) return
      const w = before.width, h = before.height, est = $('est')
      try {
        const c = cfg(), p = await E.plan(w, h, c), have = await E.cached(c); if (dead) return
        $('dim').textContent = `${N(w)} × ${N(h)} → ${N(p.width)} × ${N(p.height)}`
        A('run').disabled = !busy && p.tooBig; est.classList.toggle('bad', p.tooBig)
        if (p.tooBig) { est.textContent = `Ảnh quá lớn để phóng ${S.scale} lần trên máy này. Tối đa khoảng ${(p.maxIn / 1e6).toFixed(1).replace('.', ',')} triệu điểm ảnh${S.scale === 4 ? ', hoặc chọn 2 lần' : ''}.`; return }
        const sp = speed()[p.model.id.replace('-n0', '')], t = sp ? sp * p.tiles : 0
        est.innerHTML = `${t ? `Khoảng <b>${time(t)}</b> trên máy này.` : `Chia thành <b>${N(p.tiles)}</b> ô.`} ${have ? 'AI đã có sẵn trên máy.' : `Lần đầu cần tải AI <b>${MB(p.model.bytes + 11.2e6)}</b>, sau đó dùng lại được.`}`
      } catch (e) { est.textContent = 'Không đọc được danh sách AI. Kiểm tra mạng rồi tải lại trang.'; est.classList.add('bad'); A('run').disabled = true }
    }
    function clearOut() { hasOut = false; $('done').hidden = true; $('tr').textContent = 'Chưa xử lý'; prev.hidden = true; before.hidden = false; $('cmp').checked = false; $('tl').textContent = 'Ảnh gốc'; after.width = before.width; after.height = before.height; after.getContext('2d').drawImage(before, 0, 0) }

    async function open(file, title) {
      const my = ++token; $('err').textContent = ''; const fail = t => { if (my !== token) return; $('err').textContent = t; say(t, true) }
      if (busy) stop()
      if (!/^image\/(png|jpe?g|webp|avif|gif|bmp)$/.test(file.type || 'image/png')) return fail('Tệp này không phải ảnh PNG, JPG hoặc WebP.')
      if (file.size > 60e6) return fail('Tệp ảnh quá nặng, tối đa 60 MB.')
      let bm; try { bm = await createImageBitmap(file) } catch (e) { return fail('Không mở được ảnh. Hãy thử lưu lại thành PNG hoặc JPG.') }
      if (my !== token || dead) return bm.close()
      const lim = dev.maxOut / 4; if (bm.width * bm.height > lim) { const t = `Ảnh ${N(bm.width)} × ${N(bm.height)} đã lớn hơn mức máy này phóng được (${(lim / 1e6).toFixed(1).replace('.', ',')} triệu điểm ảnh).`; bm.close(); return fail(t) }
      before.width = bm.width; before.height = bm.height; before.getContext('2d').drawImage(bm, 0, 0); bm.close()
      name = title || file.name || 'Ảnh dán'; $('name').textContent = name; prev.width = prev.height = 1; $('cmpw').hidden = true
      root.querySelector('.ku-drop').hidden = true; root.querySelector('.ku-view').hidden = root.querySelector('.ku-set').hidden = false
      const r = before.width / before.height; stage.style.aspectRatio = before.width + '/' + before.height; stage.style.maxWidth = `min(100%, ${Math.round(Math.max(1, innerHeight * .72 * r))}px)`; stage.style.marginInline = 'auto'
      z = 1; tx = ty = 0; clearOut(); split(50); view(); say(''); sync()
    }
    const stop = () => { E.cancel() }
    async function run() {
      if (busy) return stop()
      if (!isSecureContext) return say('Cần mở qua HTTPS.', true)
      if (hasOut && after.width * after.height <= 17e6) { prev.width = after.width; prev.height = after.height; prev.getContext('2d').drawImage(after, 0, 0); prev.dataset.ok = '1' } else delete prev.dataset.ok
      clearOut(); busy = true; const my = token, c = cfg(), img = before.getContext('2d').getImageData(0, 0, before.width, before.height); let ctx = null, lock = null, t0 = 0, live = true
      pr.hidden = false; bar.removeAttribute('value'); say('Đang chuẩn bị AI…'); sync(); try { lock = await navigator.wakeLock?.request('screen') } catch (e) { }
      try {
        const res = await E.run(img, {
          ...c,
          onLoad: (a, b) => { if (!live) return; if (a < b) { bar.max = b; bar.value = a; say(`Đang tải AI, ${MB(a)} / ${MB(b)}`) } else { bar.removeAttribute('value'); say('Đang khởi động AI…') } },
          onStage: (s, gpu) => { if (!live) return; if (s === 'run') t0 = performance.now(); if (s === 'filter') { bar.removeAttribute('value'); say('Đang chỉnh nét lần cuối…') } if (s === 'retry') { say(gpu ? 'Card đồ họa không chạy được, chuyển sang CPU…' : 'Máy thiếu bộ nhớ, thử lại với ô nhỏ hơn…'); ctx = null } },
          onTile: (out, x, y, w, h) => { if (!live || my !== token) return; if (!ctx) { after.width = out.width; after.height = out.height; ctx = after.getContext('2d'); ctx.drawImage(before, 0, 0, out.width, out.height); $('tr').textContent = 'Đang xử lý' } ctx.putImageData(out, 0, 0, x, y, w, h) },
          onProgress: (d, t, left) => { if (!live) return; bar.max = Math.max(1, t); bar.value = d; say(d ? `Xong ${N(d)} / ${N(t)} ô${left ? `, còn khoảng ${time(left / 1000)}` : ''}` : 'Đang chạy AI…') }
        })
        live = false; if (my !== token || dead) return
        after.width = res.out.width; after.height = res.out.height; after.getContext('2d').putImageData(res.out, 0, 0); hasOut = true
        const n = (await E.plan(img.width, img.height, c)).tiles, sp = speed(); sp[res.model.id.replace('-n0', '')] = (performance.now() - t0) / 1000 / n; ls.set('speed', sp)
        $('tr').textContent = `Sau ${c.scale} lần`; $('done').hidden = false; $('cmpw').hidden = !(prev.dataset.ok && prev.width === after.width && prev.height === after.height); say(`Xong sau ${time(res.ms / 1000)}, ${res.gpu ? 'dùng card đồ họa' : `dùng ${res.workers} nhân CPU`}.`)
      } catch (e) { live = false; if (my === token && !dead) { clearOut(); if (e.name === 'Cancelled') say('Đã dừng.'); else say(e.message || 'Không xử lý được ảnh.', true) } }
      finally { try { lock?.release() } catch (e) { } busy = false; if (!dead) { pr.hidden = true; sync() } }
    }
    const blobOf = (type, q) => new Promise((ok, no) => after.toBlob(b => b && b.type === type ? ok(b) : no(Error('Trình duyệt không xuất được ảnh này. Hãy thử PNG hoặc phóng 2 lần.')), type, q))
    const outName = ext => name.replace(/\.[a-z0-9]{2,5}$/i, '') + `-${Math.round(after.width / before.width)}x.` + ext
    async function save(type, ext, q) { try { say('Đang xuất ảnh…'); const b = await blobOf(type, q), a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = outName(ext); document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); say(`Đã lưu ${outName(ext)}, ${MB(b.size)}.`) } catch (e) { say(e.message, true) } }

    root.addEventListener('click', async e => {
      const s = e.target.closest('[data-seg] button'); if (s) { const k = s.parentElement.dataset.seg, v = s.dataset.v; S[k] = k === 'scale' || k === 'noise' ? +v : v; if (k === 'profile' && v === 'jpeg') S.noise = 1; ls.set('set', S); return sync() }
      const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return
      if (a === 'pick') $('file').click(); else if (a === 'in') zoom(z * 1.5); else if (a === 'out') zoom(z / 1.5); else if (a === 'fit') zoom(1); else if (a === 'run') run()
      else if (a === 'png') save('image/png', 'png'); else if (a === 'webp') save('image/webp', 'webp', .92)
      else if (a === 'send') { try { const b = await blobOf('image/png'); send(b, outName('png')) } catch (x) { say(x.message, true) } }
      else if (a === 'clear') { await E.clearCache(); say('Đã xóa AI khỏi máy. Lần sau sẽ tải lại.'); sync() }
      else if (a === 'sample') { try { const r = await fetch(E.base + 'sample.webp'); if (!r.ok) throw 0; open(await r.blob(), 'Ảnh mẫu.webp') } catch (x) { $('err').textContent = 'Không tải được ảnh mẫu.' } }
    })
    root.querySelectorAll('[data-seg]').forEach(g => g.addEventListener('keydown', e => { const L = [...g.querySelectorAll('button:not(:disabled)')], i = L.indexOf(document.activeElement), d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d || i < 0) return; e.preventDefault(); const b = L[(i + d + L.length) % L.length]; b.focus(); b.click() }))
    $('file').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) open(f) }
    $('backend').onchange = $('best').onchange = sync
    $('cmp').onchange = e => { prev.hidden = !e.target.checked; before.hidden = e.target.checked; $('tl').textContent = e.target.checked ? 'Lần trước' : 'Ảnh gốc' }
    const over = e => { if ([...(e.dataTransfer?.types || [])].includes('Files')) { e.preventDefault(); root.classList.add('over') } }, leave = e => { if (!e.relatedTarget) root.classList.remove('over') }
    const drop = e => { root.classList.remove('over'); const f = e.dataTransfer?.files?.[0]; if (f) { e.preventDefault(); open(f) } }, paste = e => { if (/^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName)) return; const f = [...(e.clipboardData?.files || [])].find(f => /^image\//.test(f.type)); if (f) { e.preventDefault(); open(f, 'Ảnh dán.png') } }
    addEventListener('dragover', over); addEventListener('dragleave', leave); addEventListener('drop', drop); addEventListener('paste', paste)
    sync()
    return { open, busy: () => busy, dispose() { dead = true; token++; E.dispose(); ro.disconnect(); removeEventListener('dragover', over); removeEventListener('dragleave', leave); removeEventListener('drop', drop); removeEventListener('paste', paste); el.replaceChildren() } }
  }
  window.KUpscaler = { mount, version: 'P3' }
})()
