// Build the progress report .docx from docs/report/progress-draft/*.md (formal section of each file).
// Usage: node build.js <repo root> <out.docx> [font]  (normally run through make.sh)
const fs = require("fs");
const path = require("path");
const S = __dirname;
const d = require("docx");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, BorderStyle,
  AlignmentType, HeadingLevel, TabStopType, ShadingType, Header, PageNumber, NumberFormat, LevelFormat,
  VerticalAlign, HeightRule, SectionType, PageBreak,
} = d;

const ROOT = process.argv[2];
const OUT = process.argv[3];
const FONT = process.argv[4] || "TH Sarabun New";
const D = path.join(ROOT, "docs/report/progress-draft");
const FIG = path.join(ROOT, "docs/report/figures");

const TEXT_W = 11906 - 2160 - 1440; // twips
const PT = (p) => p * 2; // half-points
const BODY_PT = Number(process.env.BODY_PT || 16);
const BODY = PT(BODY_PT), TABLE = PT(BODY_PT - 2);
const FIG_SCALE = { "fig-2-1-bkt-states": 0.7, "fig-3-1-one-turn": 0.55, "fig-3-5-ingestion": 0.62, "fig-3-8-merge-rules": 0.62 };

// ---------- sources ----------
function formal(file) {
  const parts = fs.readFileSync(path.join(D, file), "utf8").replace(/\r/g, "").split(/^---$/m);
  return parts.length >= 3 ? parts[1] : "";
}
const ls = fs.readdirSync(D);
const pick = (prefix) => ls.filter((f) => f.startsWith(prefix + "-") && f.endsWith(".md")).sort()[0];

const CHAPTERS = [
  ["บทที่ 1 บทนำ", [1, 2, 3, 4, 5, 6, 7].map((i) => pick(`1-${i}`))],
  ["บทที่ 2 ทฤษฎีและงานที่เกี่ยวข้อง", [1, 2, 4, 5, 6].map((i) => pick(`2-${i}`))], // 2-3 merged into 2-1 and 2-2 (3 ธ.ค.)
  ["บทที่ 3 การออกแบบระบบ", ["3-1", "3-2", "3-3", "3-5", "3-6", "3-6a", "3-6b", "3-7", "3-8", "3-9"].map(pick)], // 3-4 (use case) dropped 4 ธ.ค. for the 50-page total
  ["บทที่ 4 ความคืบหน้าและการประเมินผล", [1, 2, 3, 4, 5].map((i) => pick(`4-${i}`))], // 4-6 merged into 4-5 (3 ธ.ค.)
  ["บทที่ 5 แผนภาคการศึกษาที่ 2", ["5-1-development-plan.md", "5-2-evaluation-plan.md"]],
];

// citation key -> number, from the key table of 6-references.md
const CITE = {};
for (const m of fs.readFileSync(path.join(D, "6-references.md"), "utf8").matchAll(/^\| (\d+) \| ([^|]+?) \|/gm)) CITE[m[2]] = m[1];

const APPENDICES = ["7-appendix-a.md"]; // after the references (appendix B, the SRS/SDS/STS index, moved to specs/README.md on 4 ธ.ค.)

// ---------- inline ----------
const HL = /(❓|_{3,})/;
function textRuns(text, base) {
  // split for yellow highlight of open items
  return text.split(HL).filter((s) => s !== "").map((s) =>
    new TextRun({ ...base, text: s, ...(HL.test(s) ? { highlight: "yellow" } : {}) }));
}

function mathRuns(src, base) {
  // small LaTeX subset -> runs with sub/superscript
  let s = src
    .replace(/\\text\{([^}]*)\}/g, "\u0001$1\u0002")
    .replace(/\\geq/g, "≥").replace(/\\leq/g, "≤").replace(/\\cdot/g, "·").replace(/\\min/g, "min")
    .replace(/\\mid/g, "|").replace(/\\,/g, "").replace(/\\ /g, " ");
  const runs = [];
  let i = 0, upright = false;
  const push = (t, extra) => {
    if (!t) return;
    const parts = upright ? [t] : t.split(/([A-Za-z]+)/).filter(Boolean);
    for (const p of parts) runs.push(new TextRun({ ...base, ...extra, text: p, italics: !upright && /^[A-Za-z]+$/.test(p) && p !== "min" && p !== "round" }));
  };
  let buf = "";
  while (i < s.length) {
    const c = s[i];
    if (c === "\u0001") { push(buf); buf = ""; upright = true; i++; continue; }
    if (c === "\u0002") { push(buf); buf = ""; upright = false; i++; continue; }
    if (c === "_" || c === "^") {
      push(buf); buf = "";
      let arg;
      if (s[i + 1] === "{") { const j = s.indexOf("}", i); arg = s.slice(i + 2, j); i = j + 1; }
      else { arg = s[i + 1]; i += 2; }
      push(arg, c === "_" ? { subScript: true } : { superScript: true });
      continue;
    }
    buf += c; i++;
  }
  push(buf);
  return runs;
}

function inline(text, base = {}) {
  const runs = [];
  const re = /(\*\*[^*]+\*\*|\$[^$]+\$|`[^`]+`|\*[^*\s][^*]*\*|\[[^\[\]]*?\d{4}[a-z]?\])/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) runs.push(...textRuns(text.slice(last, m.index), base));
    const t = m[0];
    if (t.startsWith("**")) runs.push(...inline(t.slice(2, -2), { ...base, bold: true }));
    else if (t.startsWith("$")) runs.push(...mathRuns(t.slice(1, -1), base));
    else if (t.startsWith("`")) runs.push(new TextRun({ ...base, text: t.slice(1, -1), font: "Consolas", size: (base.size || BODY) - 6 }));
    else if (t.startsWith("[")) {
      const keys = t.slice(1, -1).split(/\s*;\s*/);
      const nums = keys.map((k) => CITE[k.trim()]);
      if (nums.every(Boolean)) runs.push(new TextRun({ ...base, text: nums.map((n) => `[${n}]`).join(", ") }));
      else runs.push(new TextRun({ ...base, text: t, highlight: "yellow" }));
    } else runs.push(...inline(t.slice(1, -1), { ...base, italics: true }));
    last = m.index + t.length;
  }
  if (last < text.length) runs.push(...textRuns(text.slice(last), base));
  return runs;
}

// ---------- blocks ----------
let listInstance = 0;
const P = (runs, opts = {}) => new Paragraph({ children: runs, ...opts });

function bodyPara(text) {
  const noIndent = text.startsWith("**") || text.startsWith("[");
  if (/^\[\d+\] /.test(text)) {
    return P(inline(text), { indent: { left: 567, hanging: 567 }, alignment: AlignmentType.LEFT, spacing: { after: 60 } });
  }
  return P(inline(text), { indent: noIndent ? undefined : { firstLine: 720 }, alignment: AlignmentType.LEFT });
}

function caption(text, kind) {
  const m = text.match(/^((?:ตาราง|รูป)ที่ \S+)\s*(.*)$/);
  return P([new TextRun({ text: m[1] + " ", bold: true }), ...inline(m[2])], {
    style: kind === "table" ? "TableCaption" : "FigureCaption",
  });
}

function pngFigure(file) {
  // screenshots: PNG only, size from the PNG header
  const data = fs.readFileSync(path.join(FIG, path.basename(file)));
  const pw = data.readUInt32BE(16), ph = data.readUInt32BE(20);
  // screenshots are taken at 2x on a 900 px wide window: 1/3 of the PNG width keeps the page text near 8 pt
  let w = Math.min((TEXT_W / 1440) * 96, pw / 3), h = (w * ph) / pw;
  const maxH = 260; // about a third of a page, so two screenshots fit on one page
  if (h > maxH) { w = (w * maxH) / h; h = maxH; }
  return P([new ImageRun({ type: "png", data, transformation: { width: Math.round(w), height: Math.round(h) } })],
    { alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 } });
}

function figure(file) {
  if (file.endsWith(".png")) return pngFigure(file);
  const name = path.basename(file, ".svg");
  const svg = fs.readFileSync(path.join(FIG, name + ".svg"));
  const png = fs.readFileSync(path.join(S, "out", "figpng", name + ".png"));
  const vb = svg.toString().match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  const fullW = (TEXT_W / 1440) * 96; // px
  let w = fullW * (FIG_SCALE[name] || 1);
  let h = (w * vb[2]) / vb[1];
  const maxH = 820;
  if (h > maxH) { w = (w * maxH) / h; h = maxH; }
  return P([new ImageRun({ type: "svg", data: svg, fallback: { type: "png", data: png }, transformation: { width: Math.round(w), height: Math.round(h) } })],
    { alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 } });
}

function placeholder(label, desc) {
  const cell = new TableCell({
    width: { size: TEXT_W, type: WidthType.DXA },
    verticalAlign: VerticalAlign.CENTER,
    shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" },
    children: [
      P([new TextRun({ text: `[${label}]`, bold: true, highlight: "yellow" })], { alignment: AlignmentType.CENTER }),
      ...(desc ? [P(inline(desc.trim()), { alignment: AlignmentType.CENTER })] : []),
    ],
  });
  return new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [TEXT_W],
    rows: [new TableRow({ height: { value: 2800, rule: HeightRule.ATLEAST }, cantSplit: true, children: [cell] })],
  });
}

function splitRow(line) {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const borders = { top: border, bottom: border, left: border, right: border, insideHorizontal: border, insideVertical: border };

function infoTable(lines) {
  // project-information block on the abstract pages (as in the department's example books)
  const rows = lines.filter((l) => !/^\|\s*:?-{3,}/.test(l)).map(splitRow).filter((r) => r.some((c) => c !== ""));
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const nb = { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none };
  const w0 = 2600, w1 = TEXT_W - w0;
  const cell = (t, w, bold) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: nb,
    children: t.split(/<br>/).map((x) => P(inline(x, { size: TABLE, ...(bold ? { bold: true } : {}) }), { alignment: AlignmentType.LEFT })) });
  return new Table({ width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [w0, w1], borders: nb,
    margins: { top: 0, bottom: 0, left: 0, right: 80 },
    rows: rows.map((r) => new TableRow({ cantSplit: true, children: [cell(r[0].replace(/\*\*/g, ""), w0, true), cell(r[1] || "", w1, false)] })) });
}

function table(lines, opts = {}) {
  const rows = lines.filter((l) => !/^\|\s*:?-{3,}/.test(l)).map(splitRow);
  const n = rows[0].length;
  const len = (s) => s.replace(/\*\*|\$|`/g, "").replace(/[ัิ-ฺ็-๎]/g, "").length;
  const weight = [];
  for (let c = 0; c < n; c++) {
    const ls = rows.map((r) => len(r[c] || ""));
    const max = Math.max(...ls), avg = ls.reduce((a, b) => a + b, 0) / ls.length;
    weight.push(Math.max(5, Math.min(max, 18) + avg * 0.9));
  }
  const tot = weight.reduce((a, b) => a + b, 0);
  const widths = weight.map((w) => Math.floor((w / tot) * TEXT_W));
  widths[n - 1] += TEXT_W - widths.reduce((a, b) => a + b, 0);
  const cellPara = (t, bold) => {
    const parts = t.split(/<br>/);
    return parts.map((p) => P(inline(p, { size: TABLE, ...(bold ? { bold: true } : {}) }), { alignment: AlignmentType.LEFT }));
  };
  const trs = rows.map((r, ri) => {
    const header = ri === 0 && !opts.noHeader;
    const group = !header && r.slice(1).every((c) => c === "") && n > 1;
    if (group) {
      return new TableRow({ cantSplit: true, children: [new TableCell({
        columnSpan: n, width: { size: TEXT_W, type: WidthType.DXA },
        shading: { type: ShadingType.CLEAR, fill: "EDEDED", color: "auto" }, children: cellPara(r[0]),
      })] });
    }
    return new TableRow({
      tableHeader: header, cantSplit: true,
      children: r.map((c, ci) => new TableCell({
        width: { size: widths[ci], type: WidthType.DXA },
        shading: header ? { type: ShadingType.CLEAR, fill: "D9D9D9", color: "auto" } : undefined,
        children: cellPara(c, header),
      })),
    });
  });
  return new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths, rows: trs, borders,
    margins: { top: 20, bottom: 20, left: 80, right: 80 },
  });
}

const EQS = [];
function equation(body) {
  const tag = (body.match(/\\tag\{([^}]+)\}/) || [])[1];
  EQS.push(tag);
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const nb = { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none };
  const tagW = 900;
  return new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [TEXT_W - tagW, tagW], borders: nb,
    rows: [new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: TEXT_W - tagW, type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER, borders: nb,
        children: [P([new TextRun({ text: `⟦EQ:${tag}⟧` })], { alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 } })] }),
      new TableCell({ width: { size: tagW, type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER, borders: nb,
        children: [P([new TextRun({ text: `(${tag})` })], { alignment: AlignmentType.RIGHT })] }),
    ] })],
  });
}

// The empty paragraph Word needs after a table. When a table ends a chapter, the next element starts a
// new page anyway, so the gap is swapped for a 1 pt line: otherwise it alone can spill onto a blank page.
const tableGaps = new Set();
function blocks(md, mode) {
  // mode: "body" (## = H2) or "front" (## = H1)
  const out = [];
  const L = md.split("\n");
  let para = [];
  const flush = () => { if (para.length) { out.push(bodyPara(para.join(" "))); para = []; } };
  const nextNonBlank = (i) => { let j = i + 1; while (j < L.length && L[j].trim() === "") j++; return j; };
  let pendingFigCaption = false, list = null, info = false;
  for (let i = 0; i < L.length; i++) {
    const line = L[i];
    if (line.trim() === "<!-- infotable -->") { flush(); info = true; continue; }
    if (line.trim() === "") { flush(); list = null; continue; }
    let m;
    if ((m = line.match(/^(#{2,4}) (.*)$/))) {
      flush(); list = null;
      const lv = m[1].length - (mode === "front" ? 1 : 0);
      const H = [null, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3, HeadingLevel.HEADING_4][lv];
      out.push(P(inline(m[2]), { heading: H }));
      continue;
    }
    if ((m = line.match(/^!\[[^\]]*\]\(([^)]+)\)/))) { flush(); out.push(figure(m[1])); pendingFigCaption = true; continue; }
    if ((m = line.match(/^> \*\*\[(รูปที่ [0-9ก-ฮ.]+)[^\]]*\]\*\*(.*)$/))) {
      flush(); out.push(placeholder(line.match(/\[(รูปที่[^\]]*)\]/)[1], m[2])); pendingFigCaption = true; continue;
    }
    if (pendingFigCaption && /^รูปที่ /.test(line)) { out.push(caption(line, "figure")); pendingFigCaption = false; continue; }
    if (/^ตารางที่ \S+ /.test(line) && (L[nextNonBlank(i)] || "").startsWith("|")) { flush(); out.push(caption(line, "table")); continue; }
    if (line.startsWith("|")) {
      flush(); const rows = [];
      while (i < L.length && L[i].startsWith("|")) rows.push(L[i++]);
      i--; out.push(info ? infoTable(rows) : table(rows)); info = false;
      const gap = P([new TextRun({ text: "", size: 12 })], { spacing: { before: 0, after: 0 } });
      tableGaps.add(gap); out.push(gap);
      continue;
    }
    if (line.startsWith("$$")) {
      flush(); let body = line;
      if (!(line.length > 2 && line.trim().endsWith("$$") && line.trim() !== "$$")) {
        while (++i < L.length && L[i].trim() !== "$$") body += "\n" + L[i];
      }
      out.push(equation(body)); continue;
    }
    if ((m = line.match(/^- (.*)$/))) {
      flush(); out.push(P(inline(m[1]), { numbering: { reference: "bullet", level: 0 }, alignment: AlignmentType.LEFT })); continue;
    }
    if ((m = line.match(/^(\d+)\. (.*)$/))) {
      flush(); if (list === null) list = ++listInstance;
      out.push(P(inline(m[2]), { numbering: { reference: "num", level: 0, instance: list }, alignment: AlignmentType.LEFT })); continue;
    }
    para.push(line.trim());
  }
  flush();
  return out;
}

// ---------- front matter ----------
const center = (text, o = {}) => P(textRuns(text, { size: o.size || BODY, bold: o.bold }), { alignment: AlignmentType.CENTER, spacing: { after: o.after ?? 0 } });
const blank = (n = 1) => Array.from({ length: n }, () => P([]));

// Cover and approval page follow the department's example books (KMUTT CPE progress reports):
// English cover with the university seal, then the same text with student IDs and the committee signatures.
const TITLE_TH = "อ่านยัง? : ระบบห้องติวเตรียมสอบด้วยปัญญาประดิษฐ์";
const TITLE_EN = "Anyang? (อ่านยัง?): AI-Powered Study Room for Exam Preparation";
const STUDENTS = [ // [English name, student ID]
  ["Mr. Vessapoo Sawangwong", "66070501051"],
  ["Miss Jantarat Saenglao", "66070501070"],
  ["Miss Monsicha Kontieng", "66070501080"],
];
const YEAR = "2026";
// university seal (official KMUTT CI file, figures/kmutt-seal.png), 1.5 inch wide
const seal = () => P([new ImageRun({ type: "png", data: fs.readFileSync(path.join(FIG, "kmutt-seal.png")), transformation: { width: 144, height: 144 } })], { alignment: AlignmentType.CENTER });
const sigRow = (name, role) => {
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const nb = { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none };
  const wL = 6000, wR = TEXT_W - wL;
  return new Table({ width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [wL, wR], borders: nb,
    rows: [new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: wL, type: WidthType.DXA }, borders: nb, children: [
        P([new TextRun({ text: ". ".repeat(44).trim() })], { alignment: AlignmentType.CENTER, spacing: { before: 360 } }),
        P(textRuns(`(${name})`, {}), { alignment: AlignmentType.CENTER }),
      ] }),
      new TableCell({ width: { size: wR, type: WidthType.DXA }, borders: nb, verticalAlign: VerticalAlign.CENTER,
        children: [P([new TextRun({ text: role })], { alignment: AlignmentType.LEFT })] }),
    ] })] });
};

// names and IDs in aligned columns, centered on the page (as in the example books)
const studentTable = () => {
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const nb = { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none };
  const wN = 3400, wI = 1800;
  const cell = (t, w) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: nb, children: [P(textRuns(t, {}), { alignment: AlignmentType.LEFT })] });
  return new Table({ width: { size: wN + wI, type: WidthType.DXA }, columnWidths: [wN, wI], borders: nb, alignment: AlignmentType.CENTER,
    rows: STUDENTS.map(([n, id]) => new TableRow({ children: [cell(n, wN), cell(id, wI)] })) });
};

const cover = [
  seal(),
  ...blank(1),
  center(TITLE_TH, { bold: true, after: 120 }),
  center(TITLE_EN, { bold: true }),
  ...blank(4),
  ...STUDENTS.map(([n]) => center(n.toUpperCase())),
  ...blank(5),
  center("A PROJECT SUBMITTED IN PARTIAL FULFILLMENT"),
  center("OF THE REQUIREMENTS FOR"),
  center("THE DEGREE OF BACHELOR OF ENGINEERING (COMPUTER ENGINEERING)"),
  center("FACULTY OF ENGINEERING"),
  center("KING MONGKUT'S UNIVERSITY OF TECHNOLOGY THONBURI"),
  center(YEAR),
];

const approval = [
  new Paragraph({ children: [new PageBreak()] }),
  ...blank(1),
  center(TITLE_TH, { after: 120 }),
  center(TITLE_EN),
  ...blank(2),
  studentTable(),
  ...blank(2),
  center("A Project Submitted in Partial Fulfillment"),
  center("of the Requirements for"),
  center("the Degree of Bachelor of Engineering (Computer Engineering)"),
  center("Faculty of Engineering"),
  center("King Mongkut's University of Technology Thonburi"),
  center(YEAR),
  ...blank(1),
  P([new TextRun({ text: "Project Committee" })]),
  sigRow("Assoc. Prof. Suthep Madarasmi, Ph.D.", "Project Advisor"),
  sigRow("Assoc. Prof. Natasha Dejdumrong, Ph.D.", "Committee Member"),
  sigRow("Asst. Prof. Nuttanart Muansuwan, Ph.D.", "Committee Member"),
  ...blank(2),
  center("Copyright reserved"),
];

const frontTitle = (t) => P([new TextRun({ text: t })], { style: "FrontTitle" });
const marker = (t) => P([new TextRun({ text: t, size: 2 })], { spacing: { before: 0, after: 0, line: 20, lineRule: "exact" } });
const tinyEnd = () => P([new TextRun({ text: "", size: 2 })], { spacing: { before: 0, after: 0, line: 20, lineRule: d.LineRuleType ? d.LineRuleType.EXACT : "exact" } });

const front = [
  ...blocks(formal("0-abstract.md"), "front"),
  frontTitle("สารบัญ"), marker("⟦TOC⟧"),
  frontTitle("สารบัญตาราง"), marker("⟦LOT⟧"),
  frontTitle("สารบัญรูป"), marker("⟦LOF⟧"),
  ...blocks(formal("0-abbreviations.md"), "front"),
  ...blocks(formal("0-revisions.md"), "front"),
];

const body = [];
for (const [title, files] of CHAPTERS) {
  body.push(P([new TextRun({ text: title })], { heading: HeadingLevel.HEADING_1 }));
  for (const f of files) body.push(...blocks(formal(f), "body"));
  if (tableGaps.has(body[body.length - 1])) body[body.length - 1] = tinyEnd();
}
body.push(...blocks(formal("6-references.md"), "front"));
for (const f of APPENDICES) body.push(...blocks(formal(f), "front"));

// ---------- document ----------
const run = (size, bold) => ({ font: FONT, size, bold });
const pageHeader = () => new Header({ children: [P([new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: BODY })], { alignment: AlignmentType.RIGHT })] });
const page = { size: { width: 11906, height: 16838 }, margin: { top: 2160, left: 2160, bottom: 1440, right: 1440, header: 1080, footer: 720 } };

const doc = new Document({
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: FONT, size: BODY }, paragraph: { spacing: { line: 240 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: run(PT(20), true), paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 0, after: 360 }, keepNext: true, pageBreakBefore: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: run(PT(18), true), paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: run(PT(16), true), paragraph: { spacing: { before: 160, after: 60 }, keepNext: true, outlineLevel: 2 } },
      { id: "Heading4", name: "Heading 4", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: run(PT(16), true), paragraph: { spacing: { before: 120, after: 0 }, keepNext: true, outlineLevel: 3 } },
      { id: "FrontTitle", name: "FrontTitle", basedOn: "Normal", next: "Normal",
        run: run(PT(20), true), paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 0, after: 120 }, pageBreakBefore: true } },
      { id: "TableCaption", name: "TableCaption", basedOn: "Normal", next: "Normal",
        run: run(BODY, false), paragraph: { spacing: { before: 160, after: 60 }, keepNext: true } },
      { id: "FigureCaption", name: "FigureCaption", basedOn: "Normal", next: "Normal",
        run: run(BODY, false), paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 } } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullet", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 1080, hanging: 360 } } } }] },
      { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 1080, hanging: 360 } } } }] },
    ],
  },
  sections: [
    { properties: { page }, children: [...cover, ...approval] },
    { properties: { page: { ...page, pageNumbers: { start: 1, formatType: NumberFormat.THAI_LETTERS } }, type: SectionType.NEXT_PAGE },
      headers: { default: pageHeader() }, children: front },
    { properties: { page: { ...page, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } }, type: SectionType.NEXT_PAGE },
      headers: { default: pageHeader() }, children: body },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log("wrote", OUT, "equations:", EQS.join(" "), "cites:", Object.keys(CITE).length);
});
