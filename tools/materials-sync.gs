/**
 * ระบบกลางเก็บสถานะ "วัสดุที่เจ้าของงานจัดซื้อ" ด้วย Google Sheet (ฟรี)
 *
 * วิธีติดตั้ง (ทำครั้งเดียว):
 * 1. สร้าง Google Sheet ใหม่ → เมนู ส่วนขยาย (Extensions) → Apps Script
 * 2. ลบโค้ดเดิม แล้ววางไฟล์นี้ทั้งไฟล์ → ตั้ง PIN ด้านล่าง (ว่าง = ไม่ต้องใช้ PIN)
 * 3. ทำให้ใช้งานได้ (Deploy) → การทำให้ใช้งานได้รายการใหม่ → ประเภท "เว็บแอป"
 *      เรียกใช้ในฐานะ: ฉัน · ผู้ที่มีสิทธิ์เข้าถึง: ทุกคน
 * 4. คัดลอก URL ที่ลงท้าย /exec ไปใส่ที่ syncUrl ใน data/materials-data.js
 *
 * ทุกครั้งที่กด จะเพิ่ม 1 แถวในชีต "log" (เก็บประวัติว่าใครกดอะไรเมื่อไร ย้อนดูได้)
 * สถานะปัจจุบัน = แถวล่าสุดของแต่ละ รายการ + สถานะ
 */
const PIN = '';          // เช่น '2580' — เจ้าของงาน/ตัวแทนต้องใส่ PIN นี้ครั้งแรกที่กดบันทึก
const SHEET = 'log';
const FIELDS = ['spec', 'paid', 'onsite'];

function sheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(SHEET);
  if (!sh) {
    sh = ss.insertSheet(SHEET);
    sh.appendRow(['บันทึกเมื่อ (เซิร์ฟเวอร์)', 'รหัสวัสดุ', 'สถานะ', 'ทำแล้ว', 'รายละเอียด', 'ผู้บันทึก', 'เวลาที่กด']);
    sh.setFrozenRows(1);
  }
  return sh;
}

function readAll_() {
  const rows = sheet_().getDataRange().getValues().slice(1);
  const status = {};
  rows.forEach(r => {
    const [, id, field, done, text, by, at] = r;
    if (!id || FIELDS.indexOf(field) < 0) return;
    (status[id] = status[id] || {})[field] = {
      done: done === 1 || done === true || done === '1',
      text: String(text || ''), by: String(by || ''),
      at: at instanceof Date ? at.toISOString() : String(at || '')
    };
  });
  return { status: status };
}

function json_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function doGet() {
  return json_(readAll_());
}

function doPost(e) {
  let b;
  try { b = JSON.parse(e.postData.contents); } catch (err) { return json_({ error: 'bad request' }); }
  if (PIN && String(b.key || '') !== PIN) return json_({ error: 'unauthorized' });
  if (!b.id || FIELDS.indexOf(b.field) < 0) return json_({ error: 'bad request' });
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    // กันข้อความที่ขึ้นต้นด้วย = + - @ ถูกตีความเป็นสูตรในชีต
    const safe = (v, n) => { const s = String(v || '').slice(0, n); return /^[=+\-@]/.test(s) ? "'" + s : s; };
    sheet_().appendRow([new Date(), safe(b.id, 20), b.field, b.done ? 1 : 0,
      safe(b.text, 300), safe(b.by, 60), safe(b.at, 40)]);
  } finally {
    lock.releaseLock();
  }
  return json_(readAll_());
}
