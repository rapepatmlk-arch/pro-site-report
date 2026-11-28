import json, math, sys, datetime

out = sys.argv[1]
start = datetime.date(2026, 9, 7)
weeks = 26
cur_week = 12

def logistic(w):
    x = (w / weeks) * 12 - 6
    v = 1 / (1 + math.exp(-x))
    lo = 1 / (1 + math.exp(6)); hi = 1 / (1 + math.exp(-6))
    return (v - lo) / (hi - lo) * 100

scurve = []
for w in range(0, weeks + 1):
    p = round(logistic(w), 1)
    a = None
    if w <= cur_week:
        lag = 0 if w < 4 else min(3.2, (w - 3) * 0.45)
        a = round(max(0, p - lag), 1)
    scurve.append({"week": w, "date": (start + datetime.timedelta(weeks=w)).isoformat(), "planned": p, "actual": a})

planned_now = scurve[cur_week]["planned"]
actual_now = scurve[cur_week]["actual"]

# ---------- แรงงานรายวัน (ตัวอย่าง) ----------
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(out)), "..", "tools"))
import labor_plan
SUMMARY = r"C:\Users\ACER\Desktop\บ้าน\summary.json"
need = labor_plan.required_by_day(json.load(open(SUMMARY, encoding="utf-8")))
report_day = start + datetime.timedelta(weeks=cur_week)
# (วันที่, เห็นจากกล้อง, ผู้รับเหมารายงาน, เริ่ม, เลิก, ฝน)
sample = {
    0: (8, 9, "07:35", "17:10", False), 1: (9, 9, "07:30", "17:20", False), 2: (8, 9, "07:40", "17:05", False),
    3: (7, 8, "07:45", "17:00", False), 4: (8, 8, "07:30", "16:55", False), 5: (6, 7, "07:50", "16:30", False),
    7: (6, 8, "07:45", "16:40", False), 8: (4, 7, "08:30", "15:10", True), 9: (3, 7, "09:10", "14:40", True),
    10: (5, 7, "08:15", "16:20", True), 11: (6, 7, "07:40", "16:50", False), 12: (6, 8, "07:35", "16:45", False),
    14: (5, 7, "07:50", "16:30", False),
}
first = report_day - datetime.timedelta(days=14)
labor_days = []
for i in range(15):
    d = first + datetime.timedelta(days=i)
    req = need.get(d.isoformat())
    if d.weekday() == 6 or req is None:
        labor_days.append({"date": d.isoformat(), "off": True})
        continue
    seen, rep, st, en, rain = sample.get(i, (0, 0, None, None, False))
    labor_days.append({"date": d.isoformat(), "seen": seen, "reported": rep, "required": req,
                       "start": st, "end": en, "rain": rain})

data = {
    "project": {
        "name": "บ้านพักอาศัย 2 ชั้น (โครงการตัวอย่าง)",
        "owner": "เจ้าของบ้าน (ตัวอย่าง)",
        "location": "จ.ตัวอย่าง",
        "contractor": "PRO-CON",
        "start": start.isoformat(),
        "end": (start + datetime.timedelta(weeks=weeks)).isoformat(),
        "contractValue": 3250000
    },
    "report": {
        "date": (start + datetime.timedelta(weeks=cur_week)).isoformat(),
        "updatedAt": (start + datetime.timedelta(weeks=cur_week)).isoformat() + "T17:30:00+07:00",
        "week": cur_week,
        "totalWeeks": weeks
    },
    "progress": {"planned": planned_now, "actual": actual_now},
    "scurve": scurve,
    "categories": [
        {"name": "งานเตรียมการ", "planned": 100, "actual": 100},
        {"name": "งานฐานราก", "planned": 100, "actual": 100},
        {"name": "งานโครงสร้าง ค.ส.ล.", "planned": 85, "actual": 78},
        {"name": "งานหลังคา", "planned": 30, "actual": 18},
        {"name": "งานผนังก่ออิฐ", "planned": 20, "actual": 15},
        {"name": "งานระบบไฟฟ้า/ประปา", "planned": 10, "actual": 8},
        {"name": "งานสถาปัตย์/ตกแต่ง", "planned": 0, "actual": 0}
    ],
    "cameras": [
        {"id": "cam1", "name": "กล้อง 1 · มุมหน้าบ้าน", "image": "snapshots/cam1.jpg",
         "takenAt": (start + datetime.timedelta(weeks=cur_week)).isoformat() + "T16:00:00+07:00",
         "caption": "เทพื้นชั้น 2 ครบแล้ว กำลังตั้งนั่งร้านสำหรับเสาชั้น 2 พบคนงาน 6 คน"},
        {"id": "cam2", "name": "กล้อง 2 · มุมหลังบ้าน", "image": "snapshots/cam2.jpg",
         "takenAt": (start + datetime.timedelta(weeks=cur_week)).isoformat() + "T16:00:00+07:00",
         "caption": "กองเหล็กเสริมพร้อมใช้งาน ยังไม่เริ่มก่ออิฐด้านหลัง"}
    ],
    "analysis": {
        "summary": "ภาพรวมช้ากว่าแผนเล็กน้อย สาเหตุหลักจากแรงงานน้อยกว่าแผนต่อเนื่อง ประกอบกับฝนตก 3 วันในสัปดาห์นี้ คาดว่าตามทันได้ภายใน 2 สัปดาห์ถ้าผู้รับเหมาเพิ่มคนงานโครงสร้างอีก 3–4 คน",
        "done": [
            "เทคอนกรีตพื้นชั้น 2 ครบทั้งหมด",
            "ถอดแบบหล่อคานชั้น 1 แล้ว",
            "วางท่อร้อยสายไฟในพื้นชั้น 2"
        ],
        "issues": [
            {"level": "warning", "text": "งานหลังคาช้ากว่าแผน 12% เนื่องจากโครงเหล็กหลังคายังไม่ส่งถึงหน้างาน"},
            {"level": "serious", "text": "พบน้ำขังบริเวณฐานรากด้านหลัง ควรตรวจแนวระบายน้ำ"},
            {"level": "good", "text": "คุณภาพผิวคอนกรีตพื้นชั้น 2 เรียบร้อย ไม่พบโพรง"}
        ],
        "next": [
            "หล่อเสาชั้น 2",
            "รับโครงเหล็กหลังคา",
            "เริ่มก่ออิฐผนังชั้น 1"
        ]
    },
    "installments": [
        # percent = สัดส่วนเงินงวดจากมูลค่าสัญญา, workPercent = งานในงวดนั้นทำได้แล้วกี่ %
        {"no": 1, "name": "เตรียมพื้นที่ / ลงเสาเข็ม", "percent": 10, "workPercent": 100, "status": "inspect"},
        {"no": 2, "name": "ฐานราก / คานคอดิน", "percent": 15, "workPercent": 35.5, "status": "inprogress"},
        {"no": 3, "name": "โครงสร้างชั้น 1 / พื้นชั้น 2", "percent": 15, "workPercent": 10.3, "status": "inprogress"},
        {"no": 4, "name": "โครงสร้างชั้น 2 / หลังคา", "percent": 15, "workPercent": 0, "status": "upcoming"},
        {"no": 5, "name": "ก่ออิฐ / ฉาบปูน", "percent": 15, "workPercent": 0, "status": "upcoming"},
        {"no": 6, "name": "ระบบไฟฟ้า / ประปา", "percent": 10, "workPercent": 0, "status": "upcoming"},
        {"no": 7, "name": "งานตกแต่ง / สุขภัณฑ์", "percent": 15, "workPercent": 0, "status": "upcoming"},
        {"no": 8, "name": "ส่งมอบงาน", "percent": 5, "workPercent": 0, "status": "upcoming"}
    ],
    "drone": {
        "flightAt": (start + datetime.timedelta(weeks=cur_week, days=-2)).isoformat() + "T09:15:00+07:00",
        "images": [
            {"image": "drone/top.jpg", "caption": "มุมบน · ภาพรวมทั้งแปลง"},
            {"image": "drone/roof.jpg", "caption": "มุมเฉียง · พื้นชั้น 2 และแนวคาน"}
        ]
    },
    # แรงงาน: seen = จำนวนคนสูงสุดที่กล้องเห็นพร้อมกันในวันนั้น, reported = ผู้รับเหมากรอกใน Daily Report,
    # required = แผนต้องการ (ค่าแรง BOQ ÷ ค่าแรงต่อแรง-วัน ÷ วันทำงาน, tools/labor_plan.py)
    "labor": {
        "days": labor_days,
        "shortThreshold": 0.8,
        # แจ้งเตือนพบบุคคลที่อาจเป็นเด็ก: pending = รอผู้ควบคุมงานตรวจภาพ, confirmed = ยืนยันว่าเป็นเด็ก, dismissed = ไม่ใช่
        "childAlerts": [
            {"at": (report_day - datetime.timedelta(days=2)).isoformat() + "T15:20:00+07:00", "camera": "กล้อง 2 · มุมหลังบ้าน",
             "where": "บริเวณกองวัสดุหลังบ้าน", "status": "pending"},
            {"at": (report_day - datetime.timedelta(days=9)).isoformat() + "T12:05:00+07:00", "camera": "กล้อง 1 · มุมหน้าบ้าน",
             "where": "หน้าบ้าน", "status": "dismissed", "note": "ตรวจภาพแล้วเป็นผู้ใหญ่ตัวเล็ก"}
        ]
    },
    # ความคืบหน้ารายงานในโมเดล 3D: code ของงานใน data/model3d.js → % ที่เสร็จ (ไม่ระบุ = 0)
    "model3d": {"taskProgress": {
        "prep": 100, "footing": 100, "lift:0": 100, "lift:1": 100, "lift:2": 100,
        "lift:3": 80, "mep_rough": 10
    }},
    "links": {"model3d": "house-3d.html", "boq": "house-boq.xlsx"}
}

with open(out, "w", encoding="utf-8") as f:
    f.write("// ข้อมูลรายงาน — ระบบหลังบ้านจะเขียนไฟล์นี้ใหม่ทุกครั้งที่อัปเดตรายงาน\n")
    f.write("window.REPORT = ")
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write(";\n")
print(planned_now, actual_now)
