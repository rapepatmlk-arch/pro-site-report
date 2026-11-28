# หน้ารายงานสำหรับ Owner (มือถือ / iPad / แท็บเล็ต)

หน้าเว็บไฟล์เดียว ไม่ต้องติดตั้งอะไร เปิดผ่าน HTTP ได้ทันที

## โครงสร้างไฟล์
```
owner-report/
├─ index.html              หน้ารายงาน (ไม่ต้องแก้)
├─ data/report-data.js     ข้อมูลรายงาน — ระบบหลังบ้านเขียนไฟล์นี้ใหม่ทุกครั้งที่อัปเดต
├─ data/model3d.js         โมเดล 3D แบบย่อ แปลงจาก summary.json ของ skill phiso-house-3d (ทำครั้งเดียวต่อแบบบ้าน)
├─ snapshots/cam1.jpg ...  ภาพล่าสุดจากกล้อง (ชื่อไฟล์ตาม cameras[].image)
├─ drone/*.jpg             ภาพโดรน (ตาม drone.images[].image)
├─ house-3d.html           โมเดล 3D (จาก skill phiso-house-3d)
└─ house-boq.xlsx          BOQ
```

## ทดลองเปิดในเครื่อง
```
python -m http.server 8765 --directory owner-report
```
แล้วเปิด http://localhost:8765 (มือถือในวง WiFi เดียวกันใช้ http://<IP เครื่อง>:8765)

## ข้อมูลใน report-data.js
| ส่วน | ความหมาย |
|---|---|
| `project` | ชื่อโครงการ เจ้าของ วันเริ่ม/สิ้นสุด มูลค่าสัญญา |
| `report` | วันที่รายงาน สัปดาห์ปัจจุบัน / ทั้งหมด |
| `progress` | % ตามแผน และ % ทำได้จริง ณ วันนี้ |
| `scurve[]` | ค่าสะสมรายสัปดาห์ (`actual` = null สำหรับสัปดาห์ที่ยังไม่ถึง) |
| `categories[]` | % ตามแผน / จริง รายหมวดงาน |
| `cameras[]` | ภาพกล้อง + คำอธิบายจาก AI |
| `analysis` | สรุป, ประเด็น (`level`: good / warning / serious / critical), งานที่เสร็จ, แผนสัปดาห์หน้า |
| `installments[]` | งวดงาน: `percent` = สัดส่วนเงินงวดจากมูลค่าสัญญา, `workPercent` = งานในงวดเสร็จแล้วกี่ % (แสดงที่หน้าแรก ใช้พิจารณาจ่ายเงิน), `status`: paid / inspect / inprogress / upcoming |
| `model3d.taskProgress` | % ความคืบหน้าของแต่ละงานในโมเดล 3D เช่น `"lift:3": 80` (ใช้ `code` จาก data/model3d.js, ไม่ระบุ = 0) — ชิ้นส่วนที่เสร็จแสดงสีเข้มทึบ ที่เหลือเป็นเส้นโปร่งแสง ไล่จากล่างขึ้นบน |
| `drone` | วันเวลาบิน + ภาพ |
| `links` | ลิงก์โมเดล 3D และ BOQ |

## สร้างโมเดล 3D จากแบบบ้าน
```
python tools/export_model.py "<โฟลเดอร์บ้าน>/summary.json" data/model3d.js
```
