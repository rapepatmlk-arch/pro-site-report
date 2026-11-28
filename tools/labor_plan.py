"""คำนวณ "จำนวนแรงงานที่แผนต้องการ" รายวัน จาก summary.json (skill phiso-house-3d / house-3d-boq)

หลักการ: ค่าแรงใน BOQ ของแต่ละงาน (lab_amt) ÷ ค่าแรงต่อคนต่อวัน = จำนวนแรง-วัน (man-day)
          แรง-วัน ÷ จำนวนวันทำงานของงานนั้นในแผน = คนต่อวัน แล้วรวมทุกงานที่ทำวันเดียวกัน
ใช้: python tools/labor_plan.py <summary.json> [ค่าแรงต่อแรง-วัน=500]
"""
import json, sys, datetime as dt
from collections import defaultdict

DAILY_RATE = 500        # บาท/แรง-วัน (ค่าแรงตาม BOQ รวมค่าดำเนินการของหัวหน้าชุด) — ปรับตามจริง
WORK_WEEKDAYS = {0, 1, 2, 3, 4, 5}   # จันทร์–เสาร์ (หยุดอาทิตย์)


def required_by_day(summary, rate=DAILY_RATE):
    # งานในแผนของชิ้นส่วนแต่ละชิ้น (เสาที่สูงหลายชั้นแบ่งตาม task_split)
    mtask = {}
    for m in summary["members"]:
        split = m.get("task_split")
        mtask[m["id"]] = [(c, f) for c, f in split] if split else [(m.get("task"), 1.0)]
    lab = defaultdict(float)
    for b in summary["boq"]:
        amt = float(b.get("lab_amt") or 0)
        if not amt:
            continue
        if b.get("task"):
            lab[b["task"]] += amt
            continue
        # รายการ BOQ ที่ผูกกับชิ้นส่วน → กระจายค่าแรงไปยังงานของชิ้นส่วนเหล่านั้น
        parts = [tf for mid in b.get("members") or [] for tf in mtask.get(mid, [])]
        w = sum(f for _, f in parts)
        if not w:
            lab["_unmapped"] += amt
            continue
        for c, f in parts:
            lab[c] += amt * f / w
    out = defaultdict(float)
    for t in summary["schedule"]["tasks"]:
        s, e = dt.date.fromisoformat(t["start"]), dt.date.fromisoformat(t["end"])
        days = [s + dt.timedelta(i) for i in range((e - s).days + 1)]
        days = [d for d in days if d.weekday() in WORK_WEEKDAYS]
        if not days or not lab[t["code"]]:
            continue
        per_day = lab[t["code"]] / rate / len(days)
        for d in days:
            out[d.isoformat()] += per_day
    return {k: round(v, 1) for k, v in sorted(out.items())}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    s = json.load(open(sys.argv[1], encoding="utf-8"))
    r = required_by_day(s, float(sys.argv[2]) if len(sys.argv) > 2 else DAILY_RATE)
    total = sum(r.values())
    print(f"แรง-วันรวม {total:.0f} · {len(r)} วันทำงาน · เฉลี่ย {total / len(r):.1f} คน/วัน · สูงสุด {max(r.values())} คน")
    for d in list(r)[30:50]:
        print(d, r[d])
