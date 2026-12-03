"""Draw the two Gantt charts (figures 1.1 and 1.2) as SVG from the data in 1-5-gantt.md."""
import re
import sys
from datetime import date
from pathlib import Path

root = Path(sys.argv[1])
src = (root / "docs/report/progress-draft/1-5-gantt.md").read_text(encoding="utf-8")
FIG = root / "docs/report/figures"
FONT = "Sarabun, 'TH Sarabun New', Tahoma, sans-serif"
OWNER = {"ทุกคน": "ทุกคน", "Junior": "มนสิชา", "May": "จันทรัศม์", "Jam": "เวสสภู", "Jam, Junior, May": "ทุกคน"}


def table_after(heading):
    part = src.split(heading, 1)[1]
    rows = []
    for line in part.splitlines():
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif rows:
            break
    return [r for r in rows[2:]]  # drop header and separator


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="{FONT}" font-size="12">\n'
            f'  <rect width="{width}" height="{height}" fill="#fff"/>\n' + "\n".join(body) + "\n</svg>\n")


# colours: categorical slots of the dataviz reference palette (blue, orange) + a neutral for "plan only"
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#6b6b6b"
VIOLET = "#6a4ce2"
GROUP = {"6": ("#ebe7fc", VIOLET), "7": ("#dcebfb", BLUE), "8": ("#fde6d9", ORANGE), "9": ("#ececec", GREY)}  # figure 5.1: (fill, stroke)


def bar(x, y, w, h, kind, group=None):
    if kind == "▒" and group:  # figure 1.2: plan, coloured by work group
        fill, stroke = GROUP[group]
        return f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1.2" stroke-dasharray="4 2"/>'
    if kind == "▒":  # plan only
        return f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="#fff" stroke="{GREY}" stroke-width="1" stroke-dasharray="3 2"/>'
    if kind == "█":  # plan and done
        return f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{BLUE}"/>'
    if kind == "▓":  # done outside plan
        return f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{ORANGE}"/>'
    return ""


# ---------------- figure 1.1: semester 1, weekly ----------------
rows = table_after("## ข้อมูลสำหรับวาดรูปที่ 1.1")
weeks = ["5–11 ต.ค.", "12–18 ต.ค.", "19–25 ต.ค.", "26 ต.ค.–1 พ.ย.", "2–8 พ.ย.", "9–15 พ.ย.", "16–22 พ.ย.", "23–29 พ.ย.", "30 พ.ย.–6 ธ.ค."]
sprints = [("S1", 0, 2), ("S2", 2, 4), ("S3", 4, 6), ("S4", 6, 8), ("S5", 8, 9)]
X0, CW, RH, Y0 = 330, 62, 19, 64
W = X0 + CW * len(weeks) + 10
body = []
for name, a, b in sprints:
    body.append(f'  <rect x="{X0 + a * CW}" y="8" width="{(b - a) * CW}" height="20" fill="#eee" stroke="#999" stroke-width="0.8"/>')
    body.append(f'  <text x="{X0 + (a + b) / 2 * CW}" y="22" text-anchor="middle" font-weight="bold">{name}</text>')
for i, wk in enumerate(weeks):
    cx = X0 + (i + 0.5) * CW
    body.append(f'  <text x="{cx}" y="42" text-anchor="middle" font-weight="bold">W{i + 1}</text>')
    body.append(f'  <text x="{cx}" y="56" text-anchor="middle" font-size="10" fill="#444">{wk}</text>')
body.append(f'  <text x="10" y="56" font-weight="bold">รหัส</text><text x="44" y="56" font-weight="bold">งาน</text><text x="262" y="56" font-weight="bold">ผู้รับผิดชอบ</text>')
prev_group = None
for r_i, r in enumerate(rows):
    code, task, owner, cells = r[0], r[1], r[2], r[3:]
    y = Y0 + r_i * RH
    group = code.split(".")[0]
    if group != prev_group:
        body.append(f'  <line x1="6" y1="{y}" x2="{W - 6}" y2="{y}" stroke="#bbb" stroke-width="0.8"/>')
        prev_group = group
    body.append(f'  <text x="10" y="{y + 14}">{esc(code)}</text><text x="44" y="{y + 14}">{esc(task)}</text><text x="262" y="{y + 14}" fill="#444">{esc(OWNER.get(owner, owner))}</text>')
    for c_i, c in enumerate(cells[:len(weeks)]):
        if c:
            body.append(bar(X0 + c_i * CW + 3, y + 4, CW - 6, RH - 8, c))
y_end = Y0 + len(rows) * RH
for i in range(len(weeks) + 1):
    body.append(f'  <line x1="{X0 + i * CW}" y1="30" x2="{X0 + i * CW}" y2="{y_end}" stroke="#ddd" stroke-width="0.8"/>')
# milestones
start = date(2026, 10, 5)
miles = [(date(2026, 10, 16), "สาธิต S1"), (date(2026, 10, 30), "สาธิต S2"), (date(2026, 11, 9), "สาธิตห้องติว"),
         (date(2026, 11, 23), "วิดีโอสาธิต"), (date(2026, 12, 4), "ส่งรายงาน")]
for k, (d, label) in enumerate(miles):
    x = X0 + (d - start).days / 7 * CW
    body.append(f'  <line x1="{x:.0f}" y1="{Y0 - 4}" x2="{x:.0f}" y2="{y_end + 4}" stroke="#333" stroke-width="1" stroke-dasharray="2 3"/>')
    body.append(f'  <path d="M{x - 5:.0f},{y_end + 12} L{x + 5:.0f},{y_end + 12} L{x:.0f},{y_end + 4} z" fill="#333"/>')
    ly = y_end + 26 + (k % 2) * 13
    anchor = "end" if k == len(miles) - 1 else "middle"
    body.append(f'  <text x="{x + (8 if anchor == "end" else 0):.0f}" y="{ly}" text-anchor="{anchor}" font-size="11">{d.day} {"ต.ค." if d.month == 10 else "พ.ย." if d.month == 11 else "ธ.ค."} {label}</text>')
ly = y_end + 62
body.append(bar(40, ly - 10, 30, 11, "▒") + f'\n  <text x="76" y="{ly}">แผน</text>')
body.append(bar(160, ly - 10, 30, 11, "█") + f'\n  <text x="196" y="{ly}">แผนและทำจริง</text>')
body.append(bar(320, ly - 10, 30, 11, "▓") + f'\n  <text x="356" y="{ly}">ทำจริงนอกแผน (นับจากวันเปิดถึงวัน merge pull request)</text>')
(FIG / "fig-1-1-gantt-sem1.svg").write_text(svg(W, ly + 10, ["  <!-- รูปที่ 1.1 แผนภูมิแกนต์ภาคการศึกษาที่ 1 · ร่าง 1 (Claude, 1 ธ.ค. 2569) จากตารางใน 1-5-gantt.md · Junior ปรับต่อ -->"] + body), encoding="utf-8")

# ---------------- figure 1.2: remaining plan, monthly ----------------
rows = table_after("## ข้อมูลสำหรับวาดรูปที่ 1.2")
months = ["ธ.ค. 2569", "ม.ค. 2570", "ก.พ. 2570", "มี.ค. 2570", "เม.ย. 2570"]
SHORT = {
    "6.1": "โจทย์ดัดแปลงจากข้อสอบเก่า",
    "6.2": "สนทนาหลายรอบกับ LLM จริงและ AI Buddy",
    "6.3": "ความพร้อมสอบจากประวัติผู้เรียนจำลอง",
    "6.4": "วิชาเขียนโปรแกรมและวิชาชีววิทยา",
    "6.5": "AI จริงบนคลาวด์ หลายผู้ใช้ แยกสิทธิ์",
    "6.6": "ความทนทานของงานนำเข้า เสียง AI สำรอง",
    "6.7": "SRS SDS STS และ traceability matrix",
    "7.1": "จัดการบทสนทนาและขั้นการสอนในห้องติว",
    "7.2": "โจทย์ดัดแปลงและ AI Buddy ในห้องติว",
    "7.3": "ความพร้อมแบบระดับ ทบทวน แก้ขอบเขต",
    "7.4": "ตรวจคำตอบแบบโค้ดและข้อความ",
    "7.5": "บัญชี บุคลิก หน้าแรก หน้าจอฉบับสมบูรณ์",
    "7.6": "ตรวจสิทธิ์ งานนำเข้าแยก AI สำรอง เสียง",
    "8.1": "แบบทดสอบและแบบสอบถามร่วมกับอาจารย์",
    "8.2": "ทดสอบระยะ Alpha",
    "8.3": "ทดสอบระยะ Beta",
    "8.4": "ทดสอบนำร่อง (Pilot)",
    "8.5": "ปรับปรุงระบบตามผลทดสอบ",
}
X0, CW, RH, Y0 = 400, 96, 19, 44
W = X0 + CW * len(months) + 10
body = []
for i, m in enumerate(months):
    body.append(f'  <text x="{X0 + (i + 0.5) * CW}" y="30" text-anchor="middle" font-weight="bold">{m}</text>')
body.append(f'  <text x="10" y="30" font-weight="bold">รหัส</text><text x="44" y="30" font-weight="bold">งาน</text><text x="326" y="30" font-weight="bold">ผู้รับผิดชอบ</text>')
for r_i, r in enumerate(rows):
    code = r[0].strip("*"); task = r[1].strip("*"); owner = r[2]; cells = r[3:]
    y = Y0 + r_i * RH
    is_group = "." not in code
    if is_group:
        body.append(f'  <rect x="6" y="{y}" width="{W - 12}" height="{RH}" fill="#f2f2f2"/>')
    label = task if is_group else SHORT.get(code, task)
    weight = ' font-weight="bold"' if is_group else ""
    body.append(f'  <text x="10" y="{y + 14}"{weight}>{esc(code)}</text><text x="44" y="{y + 14}"{weight}>{esc(label)}</text><text x="326" y="{y + 14}" fill="#444">{esc(OWNER.get(owner, owner))}</text>')
    for c_i, c in enumerate(cells[:len(months)]):
        if c:
            body.append(bar(X0 + c_i * CW + 4, y + 4, CW - 8, RH - 8, c, code.split(".")[0]))
y_end = Y0 + len(rows) * RH
for i in range(len(months) + 1):
    body.append(f'  <line x1="{X0 + i * CW}" y1="16" x2="{X0 + i * CW}" y2="{y_end}" stroke="#ddd" stroke-width="0.8"/>')
x = X0 + (14 - 1) / 31 * CW
body.append(f'  <line x1="{x:.0f}" y1="{Y0 - 4}" x2="{x:.0f}" y2="{y_end + 4}" stroke="#333" stroke-width="1" stroke-dasharray="2 3"/>')
body.append(f'  <path d="M{x - 5:.0f},{y_end + 12} L{x + 5:.0f},{y_end + 12} L{x:.0f},{y_end + 4} z" fill="#333"/>')
body.append(f'  <text x="{x:.0f}" y="{y_end + 26}" text-anchor="middle" font-size="11">14 ธ.ค. นำเสนอความก้าวหน้า</text>')
for x, label, anchor, dy in [(X0 + 2 * CW, "ปลาย ม.ค. PoC เสร็จ", "middle", 14), (X0 + 3 * CW, "ปลาย ก.พ. พัฒนาเสร็จ", "middle", 0), (X0 + 5 * CW, "ปลาย เม.ย. ทุกงานเสร็จ", "end", 0)]:
    body.append(f'  <line x1="{x:.0f}" y1="{Y0 - 4}" x2="{x:.0f}" y2="{y_end + 4}" stroke="#333" stroke-width="1" stroke-dasharray="2 3"/>')
    body.append(f'  <path d="M{x - 5:.0f},{y_end + 12} L{x + 5:.0f},{y_end + 12} L{x:.0f},{y_end + 4} z" fill="#333"/>')
    body.append(f'  <text x="{x - (4 if anchor == "end" else 0):.0f}" y="{y_end + 26 + dy}" text-anchor="{anchor}" font-size="11">{label}</text>')
ly = y_end + 58
for lx, g, label in [(20, "6", "PoC และเอกสารข้อกำหนด"), (210, "7", "พัฒนาและเชื่อมระบบ"), (370, "8", "ทดสอบกับผู้ใช้"), (500, "9", "รายงานและการนำเสนอ")]:
    body.append(bar(lx, ly - 10, 30, 11, "▒", g) + f'\n  <text x="{lx + 36}" y="{ly}">{label}</text>')
(FIG / "fig-1-2-gantt-sem2.svg").write_text(svg(W, ly + 10, ["  <!-- รูปที่ 5.1 แผนภูมิแกนต์ภาคการศึกษาที่ 2 · ร่าง 2 (Claude, 3 ธ.ค. 2569) จากตารางใน 1-5-gantt.md · Junior ปรับต่อ -->"] + body), encoding="utf-8")
print("ok")
