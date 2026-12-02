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

# ---------- เสา / คาน / พื้น รายชั้น ----------
def beam_label(m):
    if abs(m["z1"] - m["z2"]) < 0.05:
        return f"คาน แนว {gname(gz, m['z1'])} ({gname(gx, min(m['x1'], m['x2']))}–{gname(gx, max(m['x1'], m['x2']))})"
    if abs(m["x1"] - m["x2"]) < 0.05:
        return f"คาน แนว {gname(gx, m['x1'])} ({gname(gz, min(m['z1'], m['z2']))}–{gname(gz, max(m['z1'], m['z2']))})"
    return f"คาน {m['id']}"


def first_line(s):
    return (s or "").split("\n")[0]


COL_ITEMS = lambda sid, m: [
    {"id": f"{m['id']}@{sid}:pre", "label": "ก่อนเข้าแบบ (เหล็กยืน เหล็กปลอก ระยะ ความดิ่ง)", "critical": True,
     "ai": f"เหล็กเสาก่อนเข้าแบบ สเปก {first_line(m.get('spec'))} : จำนวนเหล็กยืนโดยประมาณ ระยะเหล็กปลอก ความดิ่ง ลูกปูนกันระยะหุ้ม"},
    {"id": f"{m['id']}@{sid}:post", "label": "หลังถอดแบบ", "critical": False,
     "ai": "เสาหลังถอดแบบ: โพรง (honeycomb) รอยร้าว เหล็กโผล่ เสาไม่ได้ดิ่งชัดเจน"},
]
BEAM_ITEMS = lambda sid, m: [
    {"id": f"{m['id']}@{sid}:pre", "label": "ก่อนเทคอนกรีต (เหล็กบน-ล่าง เหล็กปลอก แบบท้องคาน ค้ำยัน)", "critical": True,
     "ai": f"คานก่อนเท สเปก {m.get('spec','').replace(chr(10),' | ')} : จำนวนเหล็กบน/ล่างโดยประมาณ ระยะปลอกช่วงปลายคานถี่กว่ากลางคาน ลูกปูน แบบและค้ำยันมั่นคง"},
    {"id": f"{m['id']}@{sid}:post", "label": "หลังถอดแบบ", "critical": False,
     "ai": "คานหลังถอดแบบ: โพรง รอยร้าว ท้องคานแอ่น เหล็กโผล่"},
]
SLAB_ITEMS = lambda sid, m: [
    {"id": f"{m['id']}@{sid}:pre", "label": "ก่อนเทคอนกรีต (เหล็กตะแกรง ลูกปูน ท่อร้อยสายฝังพื้น)", "critical": True,
     "ai": f"พื้นก่อนเท สเปก {m.get('spec','').replace(chr(10),' | ')} : ระยะตะแกรงเหล็กสม่ำเสมอ มีลูกปูนรอง เหล็กไม่จมติดแบบ ท่อร้อยสายวางเรียบร้อย"},
    {"id": f"{m['id']}@{sid}:post", "label": "หลังเท / หลังถอดแบบ", "critical": False,
     "ai": "พื้นหลังเท: รอยร้าว ผิวไม่เรียบ น้ำขัง โพรงใต้ท้องพื้น"},
]
TICKET = lambda sid: {"id": f"{sid}:ticket", "label": "รูปใบส่งคอนกรีต (ทุกคันรถ)", "critical": False,
                      "ai": "อ่านใบส่งคอนกรีต: กำลังอัด ปริมาณ เวลาออกจากโรงงาน เทียบสเปก 240 ksc และเวลาเกิน 2 ชม. หรือไม่"}

cols = [m for m in d["members"] if m["kind"] == "column"]
beams = [m for m in d["members"] if m["kind"] == "beam"]
slabs = [m for m in d["members"] if m["kind"] == "slab"]


def col_member(sid, m, floor):
    return {"id": m["id"], "shape": "box", "label": f"เสา {label(m['x'], m['z'])}", "type": m["type"], "x": m["x"], "z": m["z"],
            "w": m["b"], "d": m["h"], "spec": first_line(m.get("spec")) + f" · ช่วง{floor}", "items": COL_ITEMS(sid, m)}


def beam_member(sid, m):
    return {"id": m["id"], "shape": "line", "label": beam_label(m), "type": m["type"], "x1": m["x1"], "z1": m["z1"], "x2": m["x2"], "z2": m["z2"],
            "x": (m["x1"] + m["x2"]) / 2, "z": (m["z1"] + m["z2"]) / 2, "w": m["w"], "spec": m.get("spec", "").replace("\n", " · "),
            "items": BEAM_ITEMS(sid, m)}


def slab_member(sid, m):
    return {"id": m["id"], "shape": "area", "label": f"พื้น {m['id']}", "type": m["type"], "x1": m["x1"], "z1": m["z1"], "x2": m["x2"], "z2": m["z2"],
            "x": (m["x1"] + m["x2"]) / 2, "z": (m["z1"] + m["z2"]) / 2, "spec": m.get("spec", "").replace("\n", " · "),
            "items": SLAB_ITEMS(sid, m)}


def add(sid, name, task, members):
    if not members:
        return
    members.sort(key=lambda m: (round(m["z"], 2), round(m["x"], 2)))
    seen = {}
    for m in members:
        seen[m["label"]] = seen.get(m["label"], 0) + 1
    for m in members:                       # ชื่อซ้ำ → เติมรหัสชิ้นส่วน
        if seen[m["label"]] > 1:
            m["label"] += f" · {m['id']}"
    stages.append({"id": sid, "name": name, "task": task, "due": tasks[task]["start"], "general": [TICKET(sid)], "members": members})


lvl = lambda v, t: abs(v - t) < 0.06
add("gbeam", "งานคานคอดิน", "lift:1", [beam_member("gbeam", m) for m in beams if lvl(m["y1"], 0.4)])
add("slab1", "งานพื้นชั้น 1", "lift:1", [slab_member("slab1", m) for m in slabs if m["y1"] < 1])
add("col1", "งานเสาชั้น 1", "lift:2", [col_member("col1", m, "ชั้น 1") for m in cols if m["y0"] < 3.0 and m["y1"] > 1.0])
add("beam2", "งานคานชั้น 2", "lift:3", [beam_member("beam2", m) for m in beams if lvl(m["y1"], 3.5) or lvl(m["y1"], 1.95)])
add("slab2", "งานพื้นชั้น 2", "lift:3", [slab_member("slab2", m) for m in slabs if m["y1"] > 3])
add("col2", "งานเสาชั้น 2", "lift:4", [col_member("col2", m, "ชั้น 2") for m in cols if m["y1"] > 4.0])
add("rbeam", "งานคานหลังคา", "lift:4", [beam_member("rbeam", m) for m in beams if lvl(m["y1"], 6.75)])

pts = [(m["x"], m["z"]) for s in stages for m in s["members"]] + \
      [(m[k1], m[k2]) for s in stages for m in s["members"] if m.get("shape") in ("line", "area") for k1, k2 in (("x1", "z1"), ("x2", "z2"))]
xs = [p[0] for p in pts]
zs = [p[1] for p in pts]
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
