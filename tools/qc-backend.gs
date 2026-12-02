/**
 * ระบบกลาง QC รูปหน้างาน — Google Sheet + Google Drive + Claude (วิเคราะห์รูปเบื้องต้น)
 * ใช้ร่วมกันโดย 2 แอป:  capture.html (บันทึกรูปหน้างาน)  และ  qc.html (เจ้าของงาน / ที่ปรึกษา)
 *
 * วิธีติดตั้ง (ทำครั้งเดียว):
 * 1. สร้าง Google Sheet ใหม่ → ส่วนขยาย (Extensions) → Apps Script → วางไฟล์นี้ทั้งไฟล์
 * 2. ตั้งค่าโปรเจกต์ (Project Settings) → Script properties เพิ่ม:
 *      CAPTURE_PIN        PIN ของทีมหน้างาน (ใช้ถ่าย/ส่งรูป)
 *      ENGINEER_PIN       PIN ของวิศวกร/ที่ปรึกษา (ใช้ยืนยันผ่าน / แจ้งปัญหา)
 *      VIEW_PIN           (ไม่บังคับ) PIN สำหรับเปิดดู ถ้าว่าง = ใครมีลิงก์ก็ดูได้
 *      ANTHROPIC_API_KEY  คีย์ Claude API (ไม่ใส่ = ไม่มี AI วิเคราะห์ วิศวกรตรวจเองทั้งหมด)
 *      SITE_LAT, SITE_LNG พิกัดไซต์งาน  ·  SITE_RADIUS_M  รัศมีที่ยอมรับ (ค่าเริ่มต้น 200)
 * 3. Deploy → New deployment → Web app · Execute as: Me · Who has access: Anyone
 * 4. คัดลอก URL /exec ไปใส่ apiUrl ใน data/qc-config.js
 *
 * รูปถูกเก็บในโฟลเดอร์ Drive "PRO-CON QC Photos" และแชร์แบบ "ทุกคนที่มีลิงก์ดูได้" เพื่อให้หน้าเว็บแสดงได้
 * ทุกการส่งรูปและการตรวจของวิศวกรเป็นแถวในชีต (ย้อนดูได้ ไม่ลบทับ)
 */
const P = PropertiesService.getScriptProperties();
const MODEL = 'claude-opus-5-5';
const COLS = ['photoId', 'itemId', 'fileId', 'url', 'serverTime', 'clientTime', 'lat', 'lng', 'acc', 'by',
  'hash', 'flags', 'aiVerdict', 'aiJson', 'reviewStatus', 'reviewBy', 'reviewAt', 'reviewNote'];

function sheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName('photos');
  if (!sh) { sh = ss.insertSheet('photos'); sh.appendRow(COLS); sh.setFrozenRows(1); }
  return sh;
}
function folder_() {
  const id = P.getProperty('DRIVE_FOLDER_ID');
  if (id) return DriveApp.getFolderById(id);
  const f = DriveApp.createFolder('PRO-CON QC Photos');
  P.setProperty('DRIVE_FOLDER_ID', f.getId());
  return f;
}
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function safe_(v, n) { const s = String(v == null ? '' : v).slice(0, n || 200); return /^[=+\-@]/.test(s) ? "'" + s : s; }
function pinOk_(name, given) { const p = P.getProperty(name); return !p || String(given || '') === p; }

function rows_() {
  const v = sheet_().getDataRange().getValues();
  return v.slice(1).map((r, i) => { const o = { _row: i + 2 }; COLS.forEach((c, j) => o[c] = r[j]); return o; });
}
function publicPhoto_(r) {
  const parse = s => { try { return s ? JSON.parse(s) : null; } catch (e) { return null; } };
  return {
    id: r.photoId, itemId: r.itemId, url: r.url,
    at: r.serverTime instanceof Date ? r.serverTime.toISOString() : String(r.serverTime),
    clientTime: String(r.clientTime || ''), lat: r.lat === '' ? null : Number(r.lat), lng: r.lng === '' ? null : Number(r.lng),
    acc: r.acc === '' ? null : Number(r.acc), by: String(r.by || ''),
    flags: parse(r.flags) || [], ai: parse(r.aiJson),
    review: r.reviewStatus ? { status: r.reviewStatus, by: String(r.reviewBy || ''), at: String(r.reviewAt || ''), note: String(r.reviewNote || '') } : null
  };
}

function doGet(e) {
  if (!pinOk_('VIEW_PIN', e && e.parameter && e.parameter.pin)) return json_({ error: 'unauthorized' });
  return json_({ photos: rows_().map(publicPhoto_) });
}

function doPost(e) {
  let b;
  try { b = JSON.parse(e.postData.contents); } catch (err) { return json_({ error: 'bad request' }); }
  if (b.action === 'upload') return upload_(b);
  if (b.action === 'review') return review_(b);
  return json_({ error: 'bad request' });
}

// ---------- ส่งรูปจากหน้างาน ----------
function upload_(b) {
  if (!pinOk_('CAPTURE_PIN', b.pin)) return json_({ error: 'unauthorized' });
  if (!b.itemId || !b.image) return json_({ error: 'bad request' });
  const bytes = Utilities.base64Decode(b.image);
  if (bytes.length > 6 * 1024 * 1024) return json_({ error: 'image too large' });
  const hash = Utilities.base64Encode(Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, bytes));
  const now = new Date();
  const flags = [];

  // รูปซ้ำ
  const existing = rows_();
  if (existing.some(r => r.hash === hash)) flags.push('รูปนี้เคยถูกส่งมาแล้ว');
  // เวลาในเครื่องต่างจากเวลาระบบมาก
  const ct = Date.parse(b.clientTime || '');
  if (!isNaN(ct) && Math.abs(ct - now.getTime()) > 15 * 60 * 1000) flags.push('เวลาในมือถือไม่ตรงกับเวลาระบบ');
  // ตำแหน่ง
  const sLat = parseFloat(P.getProperty('SITE_LAT')), sLng = parseFloat(P.getProperty('SITE_LNG'));
  const rad = parseFloat(P.getProperty('SITE_RADIUS_M') || '200');
  if (b.lat == null || b.lng == null) flags.push('ไม่มีพิกัด GPS');
  else if (!isNaN(sLat) && !isNaN(sLng)) {
    const d = distM_(sLat, sLng, Number(b.lat), Number(b.lng));
    if (d > rad) flags.push('ถ่ายนอกไซต์งาน (ห่าง ' + Math.round(d) + ' ม.)');
  }

  const file = folder_().createFile(Utilities.newBlob(bytes, 'image/jpeg', safe_(b.itemId, 60) + '_' + now.getTime() + '.jpg'));
  file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  const url = 'https://drive.google.com/thumbnail?id=' + file.getId() + '&sz=w1600';

  const ai = aiCheck_(b.image, String(b.itemLabel || ''), String(b.aiHint || ''));
  const photoId = 'P' + now.getTime();
  const lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    sheet_().appendRow([photoId, safe_(b.itemId, 80), file.getId(), url, now, safe_(b.clientTime, 40),
      b.lat == null ? '' : Number(b.lat), b.lng == null ? '' : Number(b.lng), b.acc == null ? '' : Number(b.acc),
      safe_(b.by, 60), hash, JSON.stringify(flags), ai.verdict, JSON.stringify(ai), '', '', '', '']);
  } finally { lock.releaseLock(); }
  return json_({ ok: true, photo: publicPhoto_({ photoId, itemId: b.itemId, url, serverTime: now, clientTime: b.clientTime,
    lat: b.lat == null ? '' : b.lat, lng: b.lng == null ? '' : b.lng, acc: b.acc == null ? '' : b.acc, by: b.by,
    flags: JSON.stringify(flags), aiJson: JSON.stringify(ai) }) });
}

// ---------- วิศวกรยืนยัน / แจ้งปัญหา ----------
function review_(b) {
  if (!pinOk_('ENGINEER_PIN', b.pin)) return json_({ error: 'unauthorized' });
  if (['approved', 'issue'].indexOf(b.status) < 0) return json_({ error: 'bad request' });
  const lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    const r = rows_().find(x => x.photoId === b.photoId);
    if (!r) return json_({ error: 'not found' });
    const c = COLS.indexOf('reviewStatus') + 1;
    sheet_().getRange(r._row, c, 1, 4).setValues([[b.status, safe_(b.by, 60), new Date().toISOString(), safe_(b.note, 300)]]);
  } finally { lock.releaseLock(); }
  return json_({ ok: true });
}

function distM_(a, b, c, d) {
  const R = 6371000, t = x => x * Math.PI / 180;
  const h = Math.sin(t(c - a) / 2) ** 2 + Math.cos(t(a)) * Math.cos(t(c)) * Math.sin(t(d - b) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

// ---------- Claude วิเคราะห์รูปเบื้องต้น (ไม่ใช่การรับรอง — วิศวกรเป็นผู้ตัดสิน) ----------
const AI_SYSTEM =
  'คุณเป็นผู้ช่วยคัดกรองรูปถ่ายงานก่อสร้างบ้านในประเทศไทย ให้ความเห็นเบื้องต้นเท่านั้น วิศวกรเป็นผู้ตัดสินขั้นสุดท้าย\n' +
  'ดูรูปเทียบกับรายการที่ต้องการ แล้วตอบตามโครงสร้างที่กำหนด:\n' +
  '- verdict "mismatch" ถ้ารูปไม่ใช่สิ่งที่รายการขอ\n' +
  '- verdict "unclear" ถ้ามืด เบลอ หรือมุมไม่พอจะประเมิน\n' +
  '- verdict "issue" ถ้าเห็นสิ่งที่ควรให้วิศวกรดู เช่น จำนวนเหล็กต่างจากสเปกชัดเจน ไม่มีลูกปูน น้ำขัง โพรงคอนกรีต รอยร้าว ใบส่งคอนกรีตไม่ตรงสเปก\n' +
  '- verdict "pass" ถ้าไม่เห็นข้อสงสัยจากสิ่งที่มองเห็นได้\n' +
  'อย่าอ้างค่าที่วัดจากรูปไม่ได้ (ขนาดเหล็กจริง ระยะเป็นซม. กำลังคอนกรีตจริง) ถ้าไม่แน่ใจให้เลือก issue หรือ unclear แทน pass\n' +
  'เขียน observations, concerns และ summary_th เป็นภาษาไทยสั้นๆ';

function aiCheck_(b64, itemLabel, hint) {
  const key = P.getProperty('ANTHROPIC_API_KEY');
  if (!key) return { verdict: 'unchecked', summary_th: 'ยังไม่ได้เปิดใช้ AI — รอวิศวกรตรวจ', observations: [], concerns: [] };
  const schema = {
    type: 'object', additionalProperties: false,
    required: ['verdict', 'matches_item', 'observations', 'concerns', 'summary_th'],
    properties: {
      verdict: { type: 'string', enum: ['pass', 'issue', 'mismatch', 'unclear'] },
      matches_item: { type: 'boolean' },
      observations: { type: 'array', items: { type: 'string' } },
      concerns: { type: 'array', items: { type: 'string' } },
      summary_th: { type: 'string' }
    }
  };
  const body = {
    model: MODEL,
    max_tokens: 4000,
    output_config: { effort: 'low', format: { type: 'json_schema', schema: schema } },
    fallbacks: 'default',
    system: AI_SYSTEM,
    messages: [{ role: 'user', content: [
      { type: 'image', source: { type: 'base64', media_type: 'image/jpeg', data: b64 } },
      { type: 'text', text: 'รายการ QC: ' + itemLabel + '\nสิ่งที่ควรตรวจ: ' + hint }
    ] }]
  };
  try {
    const res = UrlFetchApp.fetch('https://api.anthropic.com/v1/messages', {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      headers: { 'x-api-key': key, 'anthropic-version': '2026-10-21', 'anthropic-beta': 'server-side-fallback-2026-07-01' },
      payload: JSON.stringify(body)
    });
    const code = res.getResponseCode();
    const j = JSON.parse(res.getContentText());
    if (code !== 200) return { verdict: 'error', summary_th: 'AI วิเคราะห์ไม่สำเร็จ (' + code + ') — รอวิศวกรตรวจ', observations: [], concerns: [] };
    if (j.stop_reason === 'refusal') return { verdict: 'unclear', summary_th: 'AI ไม่สามารถประเมินรูปนี้ได้ — รอวิศวกรตรวจ', observations: [], concerns: [] };
    const t = (j.content || []).filter(c => c.type === 'text').map(c => c.text).join('');
    const out = JSON.parse(t);
    out.model = j.model;
    return out;
  } catch (err) {
    return { verdict: 'error', summary_th: 'AI วิเคราะห์ไม่สำเร็จ — รอวิศวกรตรวจ', observations: [], concerns: [] };
  }
}
