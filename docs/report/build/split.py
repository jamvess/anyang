import pymupdf, sys, re
d = pymupdf.open(sys.argv[1])
keys = ["บทคัดย่อ", "Abstract", "สารบัญ", "สารบัญตาราง", "สารบัญรูป", "คำอธิบายคำย่อ", "สรุปการปรับปรุงจากข้อเสนอโครงงาน",
        "บทที่ 1 บทนำ", "บทที่ 2 ทฤษฎีและงานที่เกี่ยวข้อง", "บทที่ 3 การออกแบบระบบ", "บทที่ 4 ความคืบหน้าและการประเมินผล", "บทที่ 5 แผนภาคการศึกษาที่ 2", "เอกสารอ้างอิง",
        "ภาคผนวก ก ภาพหน้าจอของระบบต้นแบบ", "ภาคผนวก ข ดัชนีเอกสาร SRS SDS และ STS"]
starts = []
for i, p in enumerate(d):
    lines = [l.strip() for l in p.get_text().splitlines() if l.strip()][:3]
    for k in keys:
        if any((l == k or (l.startswith(k) and k.startswith("บทที่"))) and "..." not in l for l in lines[:2]) and k not in [s[0] for s in starts]:
            starts.append((k, i)); break
# fraction of the last page used
def used(p):
    b = [bl[3] for bl in p.get_text("blocks")]
    return (max(b) - 108) / (842 - 108 - 72) if b else 0
starts.append(("end", len(d)))
for (k, a), (_, b) in zip(starts, starts[1:]):
    print(f"{b - a:3d} pages  last page used {used(d[b - 1]):.2f}  {k}")
appx = [i for k, i in starts if k.startswith("ภาคผนวก")]
print("cover+approval:", starts[0][1], " total pages:", len(d), " without appendices:", appx[0] if appx else len(d))
