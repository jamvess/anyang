"""Replace the ⟦EQ:3.5⟧ marker run with hand-written OMML (Word's UnicodeMath build-up breaks this one)."""
import re, sys, zipfile, shutil
src, dst, font = sys.argv[1], sys.argv[2], sys.argv[3]
def r(t, plain=False):
    pr = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ''
    return f'<m:r>{pr}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr><m:t xml:space="preserve">{t}</m:t></m:r>'
def thai(t):
    return (f'<m:r><m:rPr><m:nor/></m:rPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
            f'<w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr><m:t xml:space="preserve">{t}</m:t></m:r>')
def sub(b, s): return f'<m:sSub><m:e>{r(b)}</m:e><m:sub>{r(s)}</m:sub></m:sSub>'
def mn(args): return (f'<m:func><m:fName>{r("min", True)}</m:fName><m:e><m:d><m:e>{r(args)}</m:e></m:d></m:e></m:func>')
D, T = sub("d", "max"), sub("d", "target")
rows = [(r("m"), thai("ถ้า ") + D + r("≥") + T),
        (mn("m, 0.725"), thai("ถ้า ") + D + r("=") + T + r("−1")),
        (mn("m, 0.5"), thai("ถ้า ") + D + r("≤") + T + r("−2"))]
mr = "".join(f'<m:mr><m:e>{a}</m:e><m:e>{b}</m:e></m:mr>' for a, b in rows)
mat = ('<m:m><m:mPr><m:mcs><m:mc><m:mcPr><m:count m:val="2"/><m:mcJc m:val="left"/></m:mcPr></m:mc></m:mcs>'
       '<m:cGp m:val="1"/></m:mPr>' + mr + '</m:m>')
omml = ('<m:oMath>' + sub("m", "eff") + r("=") +
        '<m:d><m:dPr><m:begChr m:val="{"/><m:endChr m:val=""/></m:dPr><m:e>' + mat + '</m:e></m:d></m:oMath>')
tmp = dst + ".tmp"
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
    for it in zi.infolist():
        data = zi.read(it.filename)
        if it.filename == "word/document.xml":
            x = data.decode("utf-8")
            assert 'xmlns:m=' in x[:3000]
            x, n = re.subn(r'<w:r>(?:(?!</w:r>).)*?⟦EQ:3\.5⟧</w:t></w:r>', omml, x, flags=re.S)
            assert n == 1, n
            data = x.encode("utf-8")
        zo.writestr(it, data)
shutil.move(tmp, dst)
print("injected 3.5")
