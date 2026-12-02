"""สร้างรายการ QC + key plan จาก summary.json (skill phiso-house-3d / house-3d-boq)
ใช้: python tools/qc_plan.py "<โฟลเดอร์บ้าน>/summary.json" data/qc-plan.js

ผลลัพธ์ window.QC_PLAN = {
  grid: {x:{ชื่อ:พิกัด}, z:{ชื่อ:พิกัด}},  bounds,
  stages: [{id, name, task, due, general:[รายการรวมของหมวด], members:[{id, label, x, z, w, d, spec, items:[...]}]}]
}
item = {id, label, critical(ต้องให้วิศวกรยืนยัน), ai(สิ่งที่ให้ AI ดู)}
"""
import json, sys

src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src, encoding="utf-8"))
gx, gz = d["grid"]["x"], d["grid"]["z"]
tasks = {t["code"]: t for t in d["schedule"]["tasks"]}


def gname(axis, v):
    for k, c in axis.items():
        if abs(c - v) < 0.06:
            return k
    return f"{v:.1f}"


def label(x, z):
    return f"{gname(gz, z)}-{gname(gx, x)}"


stages = []

# ---------- งานฐานราก ----------
foot = [m for m in d["members"] if m["kind"] == "footing"]
foot.sort(key=lambda m: (m["z"], m["x"]))
stages.append({
    "id": "footing", "name": "งานฐานราก", "task": "footing", "due": tasks["footing"]["start"],
    "general": [
        {"id": "footing:rebar", "label": "รูปเหล็กเส้นที่ส่งเข้าหน้างาน (เห็นป้าย/ขนาดเหล็ก)", "critical": False,
         "ai": "เป็นรูปกองเหล็กเส้นก่อสร้างหรือไม่ เห็นขนาดหรือป้ายเหล็กไหม สภาพเป็นสนิมขุมหรือไม่"},
        {"id": "footing:ticket", "label": "รูปใบส่งคอนกรีต (ทุกคันรถ)", "critical": False,
         "ai": "อ่านใบส่งคอนกรีต: กำลังอัด (ksc) ชนิด/สูตร ปริมาณ เวลาออกจากโรงงาน เทียบสเปก 240 ksc (cylinder) และเวลาเกิน 2 ชม. หรือไม่"},
    ],
    "members": [{
        "id": m["id"], "label": f"ฐาน {label(m['x'], m['z'])}", "type": m["type"],
        "x": m["x"], "z": m["z"], "w": m["w"], "d": m["d"], "spec": m.get("spec", ""),
        "items": [
            {"id": f"{m['id']}:pre", "label": "ก่อนเทคอนกรีต (เหล็กเสริม ลูกปูน แบบหล่อ)", "critical": True,
             "ai": f"ฐานรากก่อนเท สเปก {m.get('spec','')} : ดูจำนวนเหล็กโดยประมาณเทียบสเปก มีลูกปูนรองเหล็กไหม มีน้ำขัง/ดินโคลนในหลุมไหม แบบหล่อมั่นคงไหม"},
            {"id": f"{m['id']}:post", "label": "หลังเทคอนกรีต", "critical": False,
             "ai": "ฐานรากหลังเท: ผิวคอนกรีตมีโพรง (honeycomb) รอยร้าว หรือเหล็กโผล่ไม่ได้ตำแหน่งหรือไม่"},
        ],
    } for m in foot],
})

# ---------- งานตอม่อ (เสาช่วงใต้ดินถึงคานคอดิน) ----------
def stub_of(m):
    sp = m.get("task_split")
    if isinstance(sp, str):
        import ast
        sp = ast.literal_eval(sp)
    return m["kind"] == "column" and (m.get("task") == "lift:0" or any(c == "lift:0" for c, _ in (sp or [])))

stubs = [m for m in d["members"] if stub_of(m)]
stubs.sort(key=lambda m: (m["z"], m["x"]))
stages.append({
    "id": "stub", "name": "งานตอม่อ", "task": "lift:0", "due": tasks["lift:0"]["start"],
    "general": [
        {"id": "stub:ticket", "label": "รูปใบส่งคอนกรีต (ทุกคันรถ)", "critical": False,
         "ai": "อ่านใบส่งคอนกรีต: กำลังอัด ปริมาณ เวลาออกจากโรงงาน เทียบสเปก 240 ksc และเวลาเกิน 2 ชม. หรือไม่"},
    ],
    "members": [{
        "id": m["id"], "label": f"ตอม่อ {label(m['x'], m['z'])}", "type": m["type"],
        "x": m["x"], "z": m["z"], "w": m["b"], "d": m["h"], "spec": (m.get("spec", "").split("\n")[0]),
        "items": [
            {"id": f"{m['id']}:pre", "label": "ก่อนเข้าแบบ (เหล็กยืน เหล็กปลอก ระยะ)", "critical": True,
             "ai": f"เหล็กตอม่อก่อนเข้าแบบ สเปก {m.get('spec','').split(chr(10))[0]} : จำนวนเหล็กยืนโดยประมาณ ระยะเหล็กปลอกสม่ำเสมอไหม เหล็กตั้งดิ่งไหม"},
            {"id": f"{m['id']}:post", "label": "หลังถอดแบบ", "critical": False,
             "ai": "ตอม่อหลังถอดแบบ: มีโพรง รอยร้าว เหล็กโผล่ หรือเสาไม่ได้ดิ่งชัดเจนหรือไม่"},
        ],
    } for m in stubs],
})

xs = [m["x"] for s in stages for m in s["members"]]
zs = [m["z"] for s in stages for m in s["members"]]
plan = {
    "project": d["project"]["name"],
    "grid": {"x": gx, "z": gz},
    "bounds": {"x0": min(min(gx.values()), min(xs)) - 1, "x1": max(max(gx.values()), max(xs)) + 1,
               "z0": min(min(gz.values()), min(zs)) - 1, "z1": max(max(gz.values()), max(zs)) + 1},
    "stages": stages,
}
with open(out, "w", encoding="utf-8") as f:
    f.write("// รายการ QC + key plan สร้างจาก summary.json ด้วย tools/qc_plan.py — ห้ามแก้ด้วยมือ\n")
    f.write("window.QC_PLAN = ")
    json.dump(plan, f, ensure_ascii=False, indent=1)
    f.write(";\n")
n = sum(len(s["general"]) + sum(len(m["items"]) for m in s["members"]) for s in stages)
print({s["name"]: len(s["members"]) for s in stages}, "items:", n)
