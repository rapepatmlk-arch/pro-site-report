// ตั้งค่าระบบ QC รูปหน้างาน
// apiUrl: URL /exec ของ Google Apps Script (tools/qc-backend.gs) — ว่าง = โหมดทดลอง (เก็บในเครื่องนี้ + ข้อมูลตัวอย่าง)
window.QC_CONFIG = {
  apiUrl: "",
  // ตำแหน่งไซต์งาน ใช้เตือนเมื่อรูปถ่ายนอกไซต์ (โหมดทดลองเท่านั้น — ระบบจริงตั้งใน Apps Script)
  site: { lat: null, lng: null, radiusM: 200 }
};
