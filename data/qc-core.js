// แกนกลางระบบ QC รูปหน้างาน ใช้ร่วมกันโดย capture.html และ qc.html
(function () {
  const plan = window.QC_PLAN, cfg = window.QC_CONFIG || {};
  const remote = !!cfg.apiUrl;
  const LS = 'procon.qc.v1';

  // ---------- รายการ ----------
  const index = {};
  plan.stages.forEach(st => {
    st.general.forEach(it => index[it.id] = { item: it, stage: st, member: null });
    st.members.forEach(m => m.items.forEach(it => index[it.id] = { item: it, stage: st, member: m }));
  });

  // ---------- สถานะ ----------
  const STATUS = {
    yellow: { label: 'มีข้อสงสัย ปรึกษาวิศวกร', color: '#f2b01e', ink: '#8a5a00', order: 0 },   // ปัญหามาก่อน
    red:    { label: 'ยังไม่มีรูป',            color: '#d64040', ink: '#a42323', order: 1 },
    wait:   { label: 'รอวิศวกรยืนยัน',          color: '#7cc47c', ink: '#2f7a2f', order: 2 },
    green:  { label: 'ผ่าน',                   color: '#16a34a', ink: '#006300', order: 3 },
    gray:   { label: 'ยังไม่ถึงขั้นตอน',          color: '#b4bac3', ink: '#5d6470', order: 4 }
  };
  const today = () => new Date().toISOString().slice(0, 10);
  const photosOf = (id, photos) => photos.filter(p => p.itemId === id).sort((a, b) => String(b.at).localeCompare(String(a.at)));

  function statusOf(itemId, photos) {
    const x = index[itemId]; if (!x) return 'gray';
    const ps = photosOf(itemId, photos);
    if (!ps.length) {
      // รูป "หลังเท/หลังถอดแบบ" ถึงกำหนดเมื่อรายการ "ก่อน" ผ่านแล้วเท่านั้น
      const pre = itemId.endsWith(':post') && itemId.replace(/:post$/, ':pre');
      if (pre && index[pre] && statusOf(pre, photos) !== 'green') return 'gray';
      return x.stage.due <= today() ? 'red' : 'gray';
    }
    const p = ps[0];
    if (p.review) return p.review.status === 'approved' ? 'green' : 'yellow';
    const v = p.ai && p.ai.verdict;
    if ((p.flags && p.flags.length) || ['issue', 'mismatch', 'unclear'].includes(v)) return 'yellow';
    if (v === 'pass' && !x.item.critical) return 'green';
    return 'wait';
  }
  const worst = keys => keys.reduce((w, k) => STATUS[k].order < STATUS[w].order ? k : w, 'gray') ;
  function memberStatus(m, photos) {
    // สีของตำแหน่ง = สถานะที่แย่ที่สุดของรายการที่ถึงกำหนดแล้ว
    const ks = m.items.map(it => statusOf(it.id, photos)).filter(k => k !== 'gray');
    return ks.length ? worst(ks) : 'gray';
  }
  function counts(stage, photos) {
    const c = { red: 0, yellow: 0, wait: 0, green: 0, gray: 0 };
    const ids = stage ? [...stage.general, ...stage.members.flatMap(m => m.items)].map(i => i.id) : Object.keys(index);
    ids.forEach(id => c[statusOf(id, photos)]++);
    c.total = ids.length; return c;
  }

  // ---------- ที่เก็บข้อมูล ----------
  const loadLocal = () => { try { return JSON.parse(localStorage.getItem(LS)) || []; } catch { return []; } };
  const saveLocal = a => localStorage.setItem(LS, JSON.stringify(a));
  const pinKey = role => LS + '.pin.' + role;
  async function call(body, role) {
    const send = async () => {
      const r = await fetch(cfg.apiUrl, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' },
        body: JSON.stringify({ ...body, pin: localStorage.getItem(pinKey(role)) || '' }) });
      return r.json();
    };
    let j = await send();
    if (j.error === 'unauthorized') {
      const p = prompt(role === 'engineer' ? 'ใส่ PIN วิศวกร / ที่ปรึกษา' : 'ใส่ PIN ทีมหน้างาน');
      if (!p) throw new Error('ยังไม่ได้ใส่ PIN');
      localStorage.setItem(pinKey(role), p); j = await send();
    }
    if (j.error) throw new Error(j.error === 'unauthorized' ? 'PIN ไม่ถูกต้อง' : j.error);
    return j;
  }
  async function load() {
    if (!remote) return [...(window.QC_SAMPLE || []), ...loadLocal()];
    const pin = localStorage.getItem(pinKey('view')) || '';
    let j = await (await fetch(cfg.apiUrl + '?pin=' + encodeURIComponent(pin) + '&t=' + Date.now())).json();
    if (j.error === 'unauthorized') {
      const p = prompt('ใส่ PIN สำหรับเปิดดู'); if (!p) throw new Error('ยังไม่ได้ใส่ PIN');
      localStorage.setItem(pinKey('view'), p);
      j = await (await fetch(cfg.apiUrl + '?pin=' + encodeURIComponent(p) + '&t=' + Date.now())).json();
    }
    if (j.error) throw new Error(j.error);
    return j.photos || [];
  }
  async function upload({ itemId, dataUrl, geo, clientTime, by }) {
    const x = index[itemId];
    if (!remote) {
      const flags = [];
      if (!geo) flags.push('ไม่มีพิกัด GPS');
      else if (cfg.site && cfg.site.lat != null) {
        const d = distM(cfg.site.lat, cfg.site.lng, geo.lat, geo.lng);
        if (d > (cfg.site.radiusM || 200)) flags.push('ถ่ายนอกไซต์งาน (ห่าง ' + Math.round(d) + ' ม.)');
      }
      const small = await shrink(dataUrl, 900);
      const p = { id: 'L' + Date.now(), itemId, url: small, at: new Date().toISOString(), clientTime, by,
        lat: geo && geo.lat, lng: geo && geo.lng, acc: geo && geo.acc, flags,
        ai: { verdict: 'demo', summary_th: 'โหมดทดลอง: ยังไม่ได้เชื่อม AI และระบบกลาง — รอวิศวกรตรวจ', observations: [], concerns: [] }, review: null };
      const a = loadLocal(); a.push(p);
      try { saveLocal(a); } catch { a.shift(); saveLocal(a); }
      return p;
    }
    const j = await call({ action: 'upload', itemId, itemLabel: label(itemId), aiHint: x.item.ai || '',
      image: dataUrl.split(',')[1], clientTime, by, lat: geo && geo.lat, lng: geo && geo.lng, acc: geo && geo.acc }, 'capture');
    return j.photo;
  }
  async function review(photo, status, note, by) {
    if (!remote) {
      const r = { status, by, at: new Date().toISOString(), note };
      const a = loadLocal(), i = a.findIndex(p => p.id === photo.id);
      if (i >= 0) { a[i].review = r; saveLocal(a); }
      else { const o = JSON.parse(localStorage.getItem(LS + '.rev') || '{}'); o[photo.id] = r; localStorage.setItem(LS + '.rev', JSON.stringify(o)); }
      photo.review = r; return;
    }
    await call({ action: 'review', photoId: photo.id, status, note, by }, 'engineer');
  }
  // คำตัดสินของวิศวกรบนข้อมูลตัวอย่าง (โหมดทดลอง)
  function applyLocalReviews(photos) {
    if (remote) return photos;
    const o = JSON.parse(localStorage.getItem(LS + '.rev') || '{}');
    photos.forEach(p => { if (o[p.id]) p.review = o[p.id]; });
    return photos;
  }

  // ---------- รูป / ตำแหน่ง ----------
  function readFile(file) { return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(file); }); }
  function shrink(dataUrl, max) {
    return new Promise((res, rej) => {
      const img = new Image();
      img.onload = () => {
        const s = Math.min(1, max / Math.max(img.width, img.height));
        const c = document.createElement('canvas'); c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        res(c.toDataURL('image/jpeg', 0.82));
      };
      img.onerror = rej; img.src = dataUrl;
    });
  }
  function geo() {
    return new Promise(res => {
      if (!navigator.geolocation) return res(null);
      navigator.geolocation.getCurrentPosition(p => res({ lat: p.coords.latitude, lng: p.coords.longitude, acc: Math.round(p.coords.accuracy) }),
        () => res(null), { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 });
    });
  }
  function distM(a, b, c, d) {
    const R = 6371000, t = x => x * Math.PI / 180;
    const h = Math.sin(t(c - a) / 2) ** 2 + Math.cos(t(a)) * Math.cos(t(c)) * Math.sin(t(d - b) / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  // ---------- key plan ----------
  function keyplan(stage, photos, selected) {
    const b = plan.bounds, S = 40, pad = 34;
    const W = (b.x1 - b.x0) * S + pad, H = (b.z1 - b.z0) * S + pad;
    const X = x => pad + (x - b.x0) * S, Z = z => pad + (z - b.z0) * S;
    let g = '';
    Object.entries(plan.grid.x).forEach(([n, x]) => {
      g += `<line x1="${X(x)}" y1="${pad - 6}" x2="${X(x)}" y2="${H - 4}" class="kp-grid"/><circle cx="${X(x)}" cy="14" r="11" class="kp-bub"/><text x="${X(x)}" y="18" class="kp-bt">${n}</text>`;
    });
    Object.entries(plan.grid.z).forEach(([n, z]) => {
      g += `<line x1="${pad - 6}" y1="${Z(z)}" x2="${W - 4}" y2="${Z(z)}" class="kp-grid"/><circle cx="14" cy="${Z(z)}" r="11" class="kp-bub"/><text x="14" y="${Z(z) + 4}" class="kp-bt">${n}</text>`;
    });
    const minS = stage.id === 'footing' ? 0.95 : 0.7;
    // พื้นวาดก่อน (อยู่ล่างสุด) แล้วคาน แล้วฐาน/เสา
    const rank = m => m.shape === 'area' ? 0 : m.shape === 'line' ? 1 : 2;
    [...stage.members].sort((a, b) => rank(a) - rank(b)).forEach(m => {
      const st = memberStatus(m, photos), col = STATUS[st].color, isSel = m.id === selected;
      const head = `<g class="kp-m${isSel ? ' kp-sel' : ''}" data-m="${m.id}" tabindex="0" role="button" aria-label="${esc(m.label)} ${STATUS[st].label}"><title>${esc(m.label)}</title>`;
      if (m.shape === 'line') {
        const w = Math.max(m.w || 0.2, 0.24) * S, a = [X(m.x1), Z(m.z1), X(m.x2), Z(m.z2)];
        g += head + (isSel ? `<line x1="${a[0]}" y1="${a[1]}" x2="${a[2]}" y2="${a[3]}" stroke="#0b0b0b" stroke-width="${w + 7}"/>` : '')
          + `<line x1="${a[0]}" y1="${a[1]}" x2="${a[2]}" y2="${a[3]}" class="kp-hit"/>`
          + `<line x1="${a[0]}" y1="${a[1]}" x2="${a[2]}" y2="${a[3]}" stroke="${col}" stroke-width="${w}" class="kp-v"/></g>`;
      } else if (m.shape === 'area') {
        const x = X(Math.min(m.x1, m.x2)), y = Z(Math.min(m.z1, m.z2)), w = Math.abs(m.x2 - m.x1) * S, h = Math.abs(m.z2 - m.z1) * S;
        g += head + `<rect x="${x + 2}" y="${y + 2}" width="${Math.max(w - 4, 4)}" height="${Math.max(h - 4, 4)}" rx="4" fill="${col}" fill-opacity=".78"/>`
          + (w > 50 && h > 26 ? `<text x="${x + w / 2}" y="${y + h / 2 + 4}" class="kp-mt kp-sm">${esc(m.id)}</text>` : '') + '</g>';
      } else {
        const w = Math.max(m.w, minS) * S, d = Math.max(m.d, minS) * S;
        g += head + `<rect x="${X(m.x) - w / 2}" y="${Z(m.z) - d / 2}" width="${w}" height="${d}" rx="5" fill="${col}"/>
          <text x="${X(m.x)}" y="${Z(m.z) + 4}" class="kp-mt">${esc(m.label.split(' ')[1])}</text></g>`;
      }
    });
    return `<svg viewBox="0 0 ${W} ${H}" class="kp" role="group" aria-label="ผังตำแหน่ง ${stage.name}">${g}</svg>`;
  }

  // ---------- อื่นๆ ----------
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = d => { const t = new Date(d); return isNaN(t) ? '' : t.toLocaleDateString('th-TH', { day: 'numeric', month: 'short', year: '2-digit' }) + ' ' + t.toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' }); };
  const label = id => { const x = index[id]; return x ? (x.member ? x.member.label + ' · ' : x.stage.name + ' · ') + x.item.label : id; };
  const AIV = { pass: 'AI: ไม่พบข้อสงสัย', issue: 'AI: พบข้อสงสัย', mismatch: 'AI: รูปไม่ตรงรายการ', unclear: 'AI: รูปไม่ชัด ประเมินไม่ได้', unchecked: 'ยังไม่ได้เปิดใช้ AI', error: 'AI วิเคราะห์ไม่สำเร็จ', demo: 'โหมดทดลอง' };

  window.QC = { plan, cfg, remote, index, STATUS, statusOf, memberStatus, counts, photosOf, load, upload, review, applyLocalReviews,
    readFile, shrink, geo, distM, keyplan, esc, fmt, label, AIV };
})();
