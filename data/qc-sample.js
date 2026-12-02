// ข้อมูลตัวอย่างสำหรับโหมดทดลอง (ยังไม่เชื่อมระบบกลาง) — ไม่มีไฟล์รูปจริง แสดงเป็นกรอบ "ภาพตัวอย่าง"
(function () {
  const ok = (who, at) => ({ status: 'approved', by: who || 'วิศวกรที่ปรึกษา', at, note: '' });
  const ai = (verdict, summary, concerns) => ({ verdict, summary_th: summary, observations: [], concerns: concerns || [] });
  const pass = ai('pass', 'ไม่พบข้อสงสัยจากรูป');
  const P = [];
  let n = 0;
  const add = (itemId, at, a, review, flags) => P.push({ id: 'S' + (++n), itemId, url: '', sample: true, at, by: 'โฟร์แมน (ตัวอย่าง)',
    lat: 13.7, lng: 100.5, acc: 8, flags: flags || [], ai: a, review: review || null });

  // งานฐานราก — รายการรวม
  add('footing:rebar', '2026-10-23T09:10:00+07:00', ai('pass', 'เหล็ก DB16 และ DB12 มีป้ายระบุขนาด สภาพดี ไม่เป็นสนิมขุม'), ok(null, '2026-10-23T15:00:00+07:00'));
  add('footing:ticket', '2026-10-30T10:40:00+07:00', ai('pass', 'ใบส่งคอนกรีต 240 ksc (cylinder) 5 คิว ออกจากโรงงาน 09:55 เทภายใน 1 ชม.'), ok(null, '2026-10-30T16:00:00+07:00'));

  const foot = ['FB-1.1A', 'FC-3A', 'FC-5A', 'FA-6A', 'FC-1.1B', 'FD-4B', 'FB-6B', 'FE-1C', 'FB-2C', 'FB-5C', 'FA-6C', 'FA-2D', 'FA-5D', 'FA-6D', 'FA-1E', 'FA-2E'];
  foot.forEach((id, i) => {
    const d = `2026-10-${String(27 + (i % 4)).padStart(2, '0')}`;
    if (id === 'FA-2E') return;                                   // ยังไม่ส่งรูป → แดง
    if (id === 'FC-5A') {                                         // AI พบข้อสงสัย → เหลือง
      add(id + ':pre', d + 'T08:20:00+07:00', ai('issue', 'เหล็กตะแกรงวางติดดิน ไม่เห็นลูกปูนรองด้านทิศใต้', ['ไม่เห็นลูกปูนรองเหล็กบางจุด', 'มีน้ำขังก้นหลุมเล็กน้อย']));
      return;
    }
    if (id === 'FB-5C') {                                         // AI ผ่าน รอวิศวกรยืนยัน
      add(id + ':pre', d + 'T08:40:00+07:00', pass);
      return;
    }
    if (id === 'FA-1E') {                                         // ถ่ายนอกไซต์ → เหลือง
      add(id + ':pre', d + 'T09:00:00+07:00', pass, null, ['ถ่ายนอกไซต์งาน (ห่าง 2,340 ม.)']);
      return;
    }
    add(id + ':pre', d + 'T08:30:00+07:00', pass, ok(null, d + 'T11:00:00+07:00'));
    add(id + ':post', d + 'T16:10:00+07:00', ai('pass', 'ผิวคอนกรีตเรียบ ไม่พบโพรง'));
  });

  // งานตอม่อ — ทำไปบางส่วน
  add('stub:ticket', '2026-11-06T10:15:00+07:00', ai('pass', 'ใบส่งคอนกรีต 240 ksc 2 คิว เวลาถึงหน้างานปกติ'), ok(null, '2026-11-06T15:30:00+07:00'));
  ['C5-1.1A', 'C4-3A-sub', 'C4-5A-sub', 'C5-6A', 'C3-1.1B-low', 'C4-4B-sub'].forEach((id, i) => {
    add(id + ':pre', `2026-11-0${5 + (i % 2)}T09:00:00+07:00`, pass, i < 4 ? ok(null, '2026-11-06T11:00:00+07:00') : null);
  });
  add('C5-6B:pre', '2026-11-07T09:30:00+07:00', ai('mismatch', 'รูปเป็นกองแบบหล่อ ไม่เห็นเหล็กตอม่อ'));

  window.QC_SAMPLE = P;
})();
