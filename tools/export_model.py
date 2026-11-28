"""แปลง summary.json (จาก skill phiso-house-3d / house-3d-boq) เป็น data/model3d.js สำหรับหน้า Owner
รูปแบบ: window.MODEL3D = {tasks:[{code,name}], items:[[taskIdx, kind, ...nums]]}
  kind 0 = กล่องตรงแกน   [x0,y0,z0,x1,y1,z1]
  kind 1 = แท่งตามแนวเส้น [ax,ay,az,bx,by,bz,w,h]
  kind 2 = แผ่นหลายเหลี่ยม [n, x,y,z, ...]
"""
import json, sys, ast

src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src, encoding="utf-8"))
tasks = [{"code": t["code"], "name": t["name"]} for t in d["schedule"]["tasks"]]
tidx = {t["code"]: i for i, t in enumerate(tasks)}
items = []
cat = []          # ประเภทชิ้นส่วนของแต่ละ item (ใช้ลงสีในหน้า Owner)
CATS = ["footing", "column", "beam", "slab", "stair", "wall", "steel", "roof", "ceiling", "finish", "pipe", "elec", "fixture"]
KIND_CAT = {"footing": "footing", "column": "column", "beam": "beam", "slab": "slab", "landing": "stair", "flight": "stair",
            "wall": "wall", "steel": "steel", "roof": "roof", "ceiling": "ceiling", "finish": "finish", "pipe": "pipe",
            "conduit": "elec", "elec_point": "elec", "elec_panel": "elec", "fixture": "fixture", "equipment": "fixture"}
cur = ["slab"]
r = lambda v: round(float(v), 3)


def L(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def box(t, x0, y0, z0, x1, y1, z1):
    cat.append(CATS.index(cur[0]))
    items.append([tidx[t], 0] + [r(min(x0, x1)), r(min(y0, y1)), r(min(z0, z1)),
                                  r(max(x0, x1)), r(max(y0, y1)), r(max(z0, z1))])


def bar(t, a, b, w, h):
    if a == b:
        return
    cat.append(CATS.index("steel" if t == "roof_frame" and cur[0] == "roof" else cur[0]))
    items.append([tidx[t], 1] + [r(v) for v in a] + [r(v) for v in b] + [r(w), r(h)])


def poly(t, pts):
    cat.append(CATS.index(cur[0]))
    items.append([tidx[t], 2, len(pts)] + [r(v) for p in pts for v in p])


for m in d["members"]:
    k, t = m["kind"], m.get("task")
    cur[0] = KIND_CAT.get(k, "slab")
    if k == "footing":
        box(t, m["x"] - m["w"] / 2, m["y0"], m["z"] - m["d"] / 2, m["x"] + m["w"] / 2, m["y1"], m["z"] + m["d"] / 2)
    elif k == "column":
        split = L(m.get("task_split")) or [[t, 1.0]]
        y, H = m["y0"], m["y1"] - m["y0"]
        for code, frac in split:
            y2 = y + H * frac
            box(code, m["x"] - m["b"] / 2, y, m["z"] - m["h"] / 2, m["x"] + m["b"] / 2, y2, m["z"] + m["h"] / 2)
            y = y2
    elif k in ("beam", "wall"):
        w = m["w"] if k == "beam" else m["t"]
        ym = (m["y0"] + m["y1"]) / 2
        bar(t, (m["x1"], ym, m["z1"]), (m["x2"], ym, m["z2"]), w, m["y1"] - m["y0"])
    elif k in ("slab", "landing", "ceiling"):
        box(t, m["x1"], m["y0"], m["z1"], m["x2"], m["y1"], m["z2"])
    elif k == "finish":
        for x1, z1, x2, z2 in L(m["boxes"]):
            box(t, x1, m["y0"], z1, x2, m["y1"], z2)
    elif k == "flight":
        sgn = -1 if m["dir"].startswith("-") else 1
        ax = m["dir"][-1]
        n, g, rs, hw = m["risers"], m["going"], m["riser"], m["width"] / 2
        for i in range(n):
            a, b = sgn * i * g, sgn * (i + 1) * g
            ylo, yhi = m["y0"] + i * rs - 0.15, m["y0"] + (i + 1) * rs
            if ax == "z":
                box(t, m["x"] - hw, ylo, m["z"] + a, m["x"] + hw, yhi, m["z"] + b)
            else:
                box(t, m["x"] + a, ylo, m["z"] - hw, m["x"] + b, yhi, m["z"] + hw)
    elif k == "steel":
        bar(t, m["p1"], m["p2"], m["size"][0], m["size"][1])
    elif k == "roof":
        frame = m.get("task_frame", "roof_frame")
        for p in L(m.get("rafters") or []):
            bar(frame, p[0], p[1], 0.1, 0.05)
        for p in L(m.get("purlins") or []):
            bar(frame, p[0], p[1], 0.05, 0.03)
        for pl in L(m["planes"]):
            poly(t, pl)
    elif k in ("pipe",):
        pts = L(m["pts"])
        for a, b in zip(pts, pts[1:]):
            bar(t, a, b, 0.05, 0.05)
    elif k == "conduit":
        for a, b in L(m["segs"]):
            bar(t, a, b, 0.03, 0.03)
    elif k in ("elec_point", "elec_panel", "fixture", "equipment"):
        x, _, z = m["pos"]
        s = {"elec_point": 0.12, "elec_panel": 0.4, "fixture": 0.5}.get(k, m.get("d", 0.6))
        box(t, x - s / 2, m["y0"], z - s / 2, x + s / 2, m["y1"], z + s / 2)

with open(out, "w", encoding="utf-8") as f:
    f.write("// โมเดล 3D แบบย่อ แปลงจาก summary.json ของ skill phiso-house-3d — ห้ามแก้ด้วยมือ\n")
    f.write("window.MODEL3D = ")
    json.dump({"name": d["project"]["name"], "tasks": tasks, "cats": CATS, "items": items, "cat": cat}, f, ensure_ascii=False, separators=(",", ":"))
    f.write(";\n")
print(len(items), "items")
