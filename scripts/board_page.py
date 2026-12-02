"""3일차 실습 D — 바이어 리스크 보드 v1 (HTML 한 장).

입력: labs/day3/lab-d/buyer_board.csv (읽기만)
출력: workbench/day3/outputs/buyer_board.html
실행: uv run python scripts/board_page.py

화면의 숫자는 모두 이 스크립트가 CSV에서 계산해 넣는다. HTML은 손으로 고치지 않는다.
같은 입력이면 같은 결과(실행 시각 등 바뀌는 값을 넣지 않는다).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

# ── 토큰: workbench/day3/outputs/design.md 2절을 그대로 옮김. CSS는 이 값만 쓴다 ──
TOKENS = {
    # 색 6
    "bg": "#F6F6F3",
    "surface": "#FFFFFF",
    "border": "#E3E3DE",
    "text": "#17181A",
    "muted": "#5C5E63",
    "accent": "#1F4E79",
    # 등급 색 4
    "grade-s": "#1B7340",
    "grade-a": "#6F6200",
    "grade-b": "#A94A0B",
    "grade-c": "#B3261E",
    # 글꼴
    "font": "'Noto Sans KR', sans-serif",
    # 글자 크기 6
    "fs-xs": "12px",
    "fs-sm": "14px",
    "fs-md": "16px",
    "fs-lg": "20px",
    "fs-xl": "28px",
    "fs-2xl": "40px",
    # 간격 (4의 배수)
    "sp-1": "4px",
    "sp-2": "8px",
    "sp-3": "12px",
    "sp-4": "16px",
    "sp-6": "24px",
    "sp-8": "32px",
    "sp-12": "48px",
    # 모서리 · 그림자
    "radius-sm": "4px",
    "radius-md": "8px",
    "shadow": "none",
    # 레이아웃 · 선 · 줄 간격 (design.md 2-6)
    "content-max": "1280px",
    "line": "1px",
    "focus": "2px",
    "label-col": "144px",
    "lh-body": "1.5",
    "lh-tight": "1.2",
}

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs" / "day3" / "lab-d" / "buyer_board.csv"
OUT = ROOT / "workbench" / "day3" / "outputs" / "buyer_board.html"

BASE_DATE = "2026-09-30"
DEFAULT_LINE = 17  # %

COUNTRY_KO = {
    "ARE": "아랍에미리트", "BRA": "브라질", "CHN": "중국", "DEU": "독일",
    "EGY": "이집트", "GBR": "영국", "IDN": "인도네시아", "IND": "인도",
    "JPN": "일본", "MEX": "멕시코", "MYS": "말레이시아", "NGA": "나이지리아",
    "NLD": "네덜란드", "POL": "폴란드", "SAU": "사우디아라비아", "THA": "태국",
    "TUR": "튀르키예", "TWN": "대만", "USA": "미국", "VNM": "베트남",
}


def grade_of(pd30: float, line_pct: int) -> str:
    """C부터 검사. 선 t 이상 C, t/2 이상 B, t/4 이상 A, 나머지 S. (JS의 gradeOf와 같은 식)"""
    t = line_pct / 100
    if pd30 >= t:
        return "C"
    if pd30 >= t / 2:
        return "B"
    if pd30 >= t / 4:
        return "A"
    return "S"


def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if hasattr(v, "item"):
        v = v.item()
    return v


def load() -> pd.DataFrame:
    df = pd.read_csv(SRC, encoding="utf-8-sig")
    unknown = sorted(set(df["country_code"]) - set(COUNTRY_KO))
    if unknown:
        raise SystemExit(f"한글 이름이 없는 나라 코드: {unknown} — COUNTRY_KO에 더한 뒤 다시 실행")
    df["country_ko"] = df["country_code"].map(COUNTRY_KO)
    return df


def check(df: pd.DataFrame) -> None:
    regraded = df["pd_30d"].apply(lambda p: grade_of(p, DEFAULT_LINE))
    match = int((regraded == df["grade"]).sum())
    print(f"[검증] grade 열 vs {DEFAULT_LINE}% 규칙: {match}/{len(df)} 일치")
    if match != len(df):
        bad = df.loc[regraded != df["grade"], ["buyer_id", "pd_30d", "grade"]]
        print(bad.assign(regraded=regraded[bad.index]).to_string(index=False))
    counts = df["grade"].value_counts().reindex(list("SABC"), fill_value=0)
    print("[검증] 등급별 곳 수: " + " · ".join(f"{g} {n}" for g, n in counts.items()))
    total = int(df["open_ar_usd"].sum())
    c_ar = int(df.loc[df["grade"] == "C", "open_ar_usd"].sum())
    print(f"[검증] C등급 채권 ${c_ar:,} / 전체 채권 ${total:,} ({c_ar / total * 100:.1f}%)")
    od = df[df["overdue_usd"] > 0]
    print(f"[검증] 연체 금액 ${int(od['overdue_usd'].sum()):,} · {len(od)}곳")


def page_data(df: pd.DataFrame) -> dict:
    d = df.sort_values(["pd_30d", "buyer_id"], ascending=[False, True])
    cols = ["buyer_id", "buyer_name", "country_ko", "region",
            "open_ar_usd", "overdue_usd", "pd_30d", "signal_1"]
    rows = [{c: clean(r[c]) for c in cols} for _, r in d.iterrows()]
    regions = (df.groupby("region")["open_ar_usd"].sum()
               .sort_values(ascending=False, kind="mergesort"))
    return {
        "baseDate": BASE_DATE,
        "defaultLine": DEFAULT_LINE,
        "regions": list(regions.index),
        "buyers": rows,
    }


def root_css() -> str:
    return ":root{" + "".join(f"--{k}:{v};" for k, v in TOKENS.items()) + "}"


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--text)}
body{font-family:var(--font);font-size:var(--fs-md);line-height:var(--lh-body);word-break:keep-all;overflow-wrap:break-word}
.num{font-variant-numeric:tabular-nums;white-space:nowrap;text-align:right}
.wrap{max-width:var(--content-max);margin:0 auto;padding:var(--sp-12) var(--sp-8) var(--sp-8)}
section{margin-top:var(--sp-8)}
h1{font-size:var(--fs-xl);font-weight:700;color:var(--text);line-height:var(--lh-tight)}
h2{font-size:var(--fs-lg);font-weight:700;color:var(--text);margin-bottom:var(--sp-4)}
.sub{font-size:var(--fs-sm);color:var(--muted);margin-top:var(--sp-2)}
.card{background:var(--surface);border:var(--line) solid var(--border);border-radius:var(--radius-md);box-shadow:var(--shadow);padding:var(--sp-4);min-width:0}
.cap{font-size:var(--fs-sm);color:var(--muted)}
/* KPI */
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--sp-6)}
.kpi .label{font-size:var(--fs-sm);color:var(--muted)}
.kpi .big{display:block;font-size:var(--fs-2xl);font-weight:700;color:var(--text);line-height:var(--lh-tight);margin-top:var(--sp-2);text-align:left;overflow:hidden}
.kpi .big.c{color:var(--grade-c)}
.kpi .note{font-size:var(--fs-sm);color:var(--muted);margin-top:var(--sp-1)}
/* 등급 분포 + 슬라이더 */
.split{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:var(--sp-6)}
.gbar{display:flex;height:var(--sp-6);border-radius:var(--radius-sm);overflow:hidden;background:var(--border)}
.gbar span{display:block;height:100%}
.gS{background:var(--grade-s)}.gA{background:var(--grade-a)}.gB{background:var(--grade-b)}.gC{background:var(--grade-c)}
.tag{display:inline-block;min-width:var(--sp-6);padding:0 var(--sp-2);border-radius:var(--radius-sm);color:var(--surface);font-size:var(--fs-sm);font-weight:700;text-align:center;line-height:var(--lh-tight)}
.gtable{width:100%;border-collapse:collapse;margin-top:var(--sp-4);font-size:var(--fs-sm);color:var(--text)}
.gtable th{font-weight:400;color:var(--muted);text-align:left;padding:var(--sp-2) var(--sp-3);border-bottom:var(--line) solid var(--border)}
.gtable th.num{text-align:right}
.gtable td{padding:var(--sp-2) var(--sp-3);border-bottom:var(--line) solid var(--border)}
.gtable tr:last-child td{border-bottom:0}
.line-val{font-size:var(--fs-2xl);font-weight:700;color:var(--accent);line-height:var(--lh-tight);text-align:left;display:block;margin:var(--sp-2) 0}
input[type=range]{width:100%;accent-color:var(--accent);margin:var(--sp-2) 0}
input[type=range]:focus-visible{outline:var(--focus) solid var(--accent);outline-offset:var(--sp-1)}
.range-ends{display:flex;justify-content:space-between;font-size:var(--fs-xs);color:var(--muted)}
.delta{margin-top:var(--sp-4);font-size:var(--fs-sm);color:var(--text);padding-top:var(--sp-3);border-top:var(--line) solid var(--border)}
.rule{margin-top:var(--sp-2);font-size:var(--fs-xs);color:var(--muted)}
/* 상위 10 */
.top{width:100%;border-collapse:collapse;font-size:var(--fs-sm);color:var(--text)}
.top th{font-weight:400;color:var(--muted);text-align:left;padding:var(--sp-3);border-bottom:var(--line) solid var(--border);white-space:nowrap}
.top th.num{text-align:right}
.top td{padding:var(--sp-3);border-bottom:var(--line) solid var(--border);vertical-align:top}
.top tr:last-child td{border-bottom:0}
.top .name{font-weight:700}
.top .sig{color:var(--muted)}
.cards{display:none}
.bcard{border-top:var(--line) solid var(--border);padding:var(--sp-3) 0}
.bcard:first-child{border-top:0;padding-top:0}
.bcard .row1{display:flex;justify-content:space-between;gap:var(--sp-2);align-items:baseline}
.bcard .name{font-weight:700;font-size:var(--fs-md);color:var(--text);min-width:0}
.bcard .score{font-weight:700;font-size:var(--fs-md);color:var(--text)}
.bcard .meta{display:flex;flex-wrap:wrap;gap:var(--sp-1) var(--sp-3);font-size:var(--fs-sm);color:var(--muted);margin-top:var(--sp-1)}
.bcard .meta b{font-weight:400;color:var(--text)}
.bcard .sig{font-size:var(--fs-sm);color:var(--text);margin-top:var(--sp-1)}
/* 지역 */
.reg{display:grid;grid-template-columns:minmax(0,var(--label-col)) minmax(0,1fr) auto;gap:var(--sp-2) var(--sp-4);align-items:center;font-size:var(--fs-sm);color:var(--text);padding:var(--sp-2) 0}
.rbar{height:var(--sp-4);background:var(--border);border-radius:var(--radius-sm);overflow:hidden}
.rbar span{display:block;height:100%;background:var(--grade-c)}
.reg .vals{color:var(--muted)}
.reg .vals b{font-weight:700;color:var(--text)}
.legend{display:flex;gap:var(--sp-4);font-size:var(--fs-xs);color:var(--muted);margin-bottom:var(--sp-2)}
.sw{display:inline-block;width:var(--sp-3);height:var(--sp-3);border-radius:var(--radius-sm);vertical-align:middle;margin-right:var(--sp-1)}
footer{margin-top:var(--sp-12);padding-top:var(--sp-4);border-top:var(--line) solid var(--border);font-size:var(--fs-xs);color:var(--muted)}
@media (max-width:960px){
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--sp-4)}
  .split{grid-template-columns:minmax(0,1fr)}
}
@media (max-width:640px){
  .wrap{padding:var(--sp-8) var(--sp-4) var(--sp-6)}
  section{margin-top:var(--sp-6)}
  .kpi .big{font-size:var(--fs-xl)}
  .line-val{font-size:var(--fs-xl)}
  .top{display:none}
  .cards{display:block}
  .reg{grid-template-columns:minmax(0,1fr) auto}
  .reg .rbar{grid-column:1 / -1;grid-row:2}
}
"""

BODY = """
<div class="wrap">
<header>
  <h1>바이어 리스크 한눈에</h1>
  <p class="sub">기준일 __BASE__ · (가상) 한빛정밀(주) 바이어 150곳 · 합성 데이터</p>
</header>

<section aria-label="핵심 숫자">
  <div class="kpis">
    <div class="card kpi"><div class="label">위험 바이어(C등급)</div><span class="big num c" id="k-c-n"></span><div class="note" id="k-c-n-note"></div></div>
    <div class="card kpi"><div class="label">C등급 채권</div><span class="big num c" id="k-c-ar"></span><div class="note" id="k-c-ar-note"></div></div>
    <div class="card kpi"><div class="label">전체 채권</div><span class="big num" id="k-ar"></span><div class="note" id="k-ar-note"></div></div>
    <div class="card kpi"><div class="label">연체 금액</div><span class="big num" id="k-od"></span><div class="note" id="k-od-note"></div></div>
  </div>
</section>

<section class="split">
  <div class="card">
    <h2>신호등 등급 분포</h2>
    <div class="gbar" id="gbar" role="img"></div>
    <table class="gtable">
      <thead><tr><th>등급</th><th class="num">곳 수</th><th class="num">비중</th><th class="num">채권</th></tr></thead>
      <tbody id="gtbody"></tbody>
    </table>
  </div>
  <div class="card">
    <h2><label for="line">위험 선</label></h2>
    <p class="cap">위험 점수가 이 선 이상이면 C등급</p>
    <span class="line-val num" id="line-val"></span>
    <input type="range" id="line" min="5" max="30" step="1" value="__LINE__" aria-describedby="delta">
    <div class="range-ends"><span>5%</span><span>30%</span></div>
    <p class="delta" id="delta" aria-live="polite"></p>
    <p class="rule" id="rule"></p>
  </div>
</section>

<section class="card">
  <h2>위험 상위 10 — 이번 주 전화할 곳</h2>
  <table class="top">
    <thead><tr><th>바이어</th><th>나라</th><th>등급</th><th class="num">위험 점수</th><th class="num">채권</th><th class="num">연체</th><th>위험 신호</th></tr></thead>
    <tbody id="top-body"></tbody>
  </table>
  <div class="cards" id="top-cards"></div>
</section>

<section class="card">
  <h2>지역별 채권</h2>
  <div class="legend"><span><i class="sw" style="background:var(--grade-c)"></i>지금 C등급인 채권</span><span><i class="sw" style="background:var(--border)"></i>나머지 채권</span></div>
  <div id="regions"></div>
</section>

<footer>(가상) 합성 데이터 · 기준일 __BASE__ · 위험 점수는 판단을 돕는 값이고 결정은 사람이 합니다</footer>
</div>
"""

JS = """
const D = JSON.parse(document.getElementById('board-data').textContent);
const B = D.buyers;
const G = ['S','A','B','C'];
const usd = v => '$' + Math.round(v).toLocaleString('en-US');
const pct1 = v => (v * 100).toFixed(1) + '%';
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const dash = v => (v === null || v === undefined || v === '') ? '–' : v;

function gradeOf(p, linePct) {
  const t = linePct / 100;
  if (p >= t) return 'C';
  if (p >= t / 2) return 'B';
  if (p >= t / 4) return 'A';
  return 'S';
}
function summary(linePct) {
  const g = {S:{n:0,ar:0},A:{n:0,ar:0},B:{n:0,ar:0},C:{n:0,ar:0}};
  const reg = {}; D.regions.forEach(r => reg[r] = {ar:0, c:0});
  const grades = B.map(b => {
    const k = gradeOf(b.pd_30d, linePct);
    g[k].n += 1; g[k].ar += b.open_ar_usd;
    reg[b.region].ar += b.open_ar_usd;
    if (k === 'C') reg[b.region].c += b.open_ar_usd;
    return k;
  });
  return {g, reg, grades};
}
const TOTAL_AR = B.reduce((s, b) => s + b.open_ar_usd, 0);
const OD = B.filter(b => b.overdue_usd > 0);
const OD_SUM = OD.reduce((s, b) => s + b.overdue_usd, 0);
const BASE = summary(D.defaultLine);
const tag = k => '<span class="tag g' + k + '">' + k + '</span>';

const FS = ['--fs-2xl','--fs-xl','--fs-lg','--fs-md'];
function fit(el) {
  el.style.fontSize = '';
  let i = FS.findIndex(v => getComputedStyle(el).fontSize === getComputedStyle(document.documentElement).getPropertyValue(v).trim());
  if (i < 0) i = 0;
  while (el.scrollWidth > el.clientWidth && i < FS.length - 1) {
    i += 1; el.style.fontSize = 'var(' + FS[i] + ')';
  }
}
function fitAll() { document.querySelectorAll('.big, .line-val').forEach(fit); }

function render(linePct) {
  const s = summary(linePct);
  const c = s.g.C;
  document.getElementById('line-val').textContent = linePct + '%';
  document.getElementById('k-c-n').textContent = c.n + '곳';
  document.getElementById('k-c-n-note').textContent = '전체 ' + B.length + '곳 중 · 위험 선 ' + linePct + '%';
  document.getElementById('k-c-ar').textContent = usd(c.ar);
  document.getElementById('k-c-ar-note').textContent = '전체 채권의 ' + pct1(c.ar / TOTAL_AR);
  document.getElementById('k-ar').textContent = usd(TOTAL_AR);
  document.getElementById('k-ar-note').textContent = B.length + '곳 합계';
  document.getElementById('k-od').textContent = usd(OD_SUM);
  document.getElementById('k-od-note').textContent = '연체가 있는 곳 ' + OD.length + '곳';

  const bar = document.getElementById('gbar');
  bar.innerHTML = G.map(k => '<span class="g' + k + '" style="width:' + (s.g[k].n / B.length * 100) + '%"></span>').join('');
  bar.setAttribute('aria-label', G.map(k => k + '등급 ' + s.g[k].n + '곳').join(', '));
  document.getElementById('gtbody').innerHTML = G.map(k =>
    '<tr><td>' + tag(k) + '</td><td class="num">' + s.g[k].n + '곳</td><td class="num">' + pct1(s.g[k].n / B.length) +
    '</td><td class="num">' + usd(s.g[k].ar) + '</td></tr>').join('');

  const dn = c.n - BASE.g.C.n, da = c.ar - BASE.g.C.ar;
  const sign = v => (v > 0 ? '+' : v < 0 ? '−' : '±');
  document.getElementById('delta').textContent = (linePct === D.defaultLine)
    ? '처음 선 ' + D.defaultLine + '% 그대로입니다'
    : (dn === 0 && da === 0)
      ? '처음 ' + D.defaultLine + '%보다 C등급 변화 없음'
      : '처음 ' + D.defaultLine + '%보다 C등급 ' + sign(dn) + Math.abs(dn) + '곳 · ' + sign(da) + usd(Math.abs(da));
  const t = linePct;
  document.getElementById('rule').textContent =
    'C ' + t + '% 이상 · B ' + (t / 2).toFixed(1) + '% 이상 · A ' + (t / 4).toFixed(2) + '% 이상 · 나머지 S';

  const top = B.slice(0, 10);
  document.getElementById('top-body').innerHTML = top.map((b, i) =>
    '<tr><td class="name">' + esc(b.buyer_name) + '</td><td>' + esc(b.country_ko) + '</td><td>' + tag(s.grades[i]) +
    '</td><td class="num">' + pct1(b.pd_30d) + '</td><td class="num">' + usd(b.open_ar_usd) + '</td><td class="num">' +
    usd(b.overdue_usd) + '</td><td class="sig">' + esc(dash(b.signal_1)) + '</td></tr>').join('');
  document.getElementById('top-cards').innerHTML = top.map((b, i) =>
    '<div class="bcard"><div class="row1"><span class="name">' + esc(b.buyer_name) + '</span><span class="num score">' +
    tag(s.grades[i]) + ' ' + pct1(b.pd_30d) + '</span></div>' +
    '<div class="meta"><span>' + esc(b.country_ko) + '</span><span>채권 <b class="num">' + usd(b.open_ar_usd) +
    '</b></span><span>연체 <b class="num">' + usd(b.overdue_usd) + '</b></span></div>' +
    '<div class="sig">' + esc(dash(b.signal_1)) + '</div></div>').join('');

  const maxAr = Math.max(...D.regions.map(r => s.reg[r].ar));
  document.getElementById('regions').innerHTML = D.regions.map(r => {
    const x = s.reg[r];
    return '<div class="reg"><span>' + esc(r) + '</span>' +
      '<div class="rbar" style="width:' + (x.ar / maxAr * 100) + '%" role="img" aria-label="' + esc(r) + ' 채권 ' + usd(x.ar) + ', C등급 ' + usd(x.c) + '">' +
      '<span style="width:' + (x.ar ? x.c / x.ar * 100 : 0) + '%"></span></div>' +
      '<span class="vals num"><b>' + usd(x.ar) + '</b> · C ' + usd(x.c) + '</span></div>';
  }).join('');
  fitAll();
}
const slider = document.getElementById('line');
slider.addEventListener('input', () => render(Number(slider.value)));
window.addEventListener('resize', fitAll);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitAll);
render(Number(slider.value));
"""


def build_html(data: dict) -> str:
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    body = BODY.replace("__BASE__", BASE_DATE).replace("__LINE__", str(DEFAULT_LINE))
    return (
        "<!doctype html>\n<html lang=\"ko\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>바이어 리스크 한눈에</title>\n"
        "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">\n"
        "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>\n"
        "<link href=\"https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap\" rel=\"stylesheet\">\n"
        f"<style>{root_css()}{CSS}</style>\n"
        "</head>\n<body>\n"
        f"{body}\n"
        f"<script type=\"application/json\" id=\"board-data\">{data_json}</script>\n"
        f"<script>{JS}</script>\n"
        "</body>\n</html>\n"
    )


def main() -> None:
    df = load()
    check(df)
    html = build_html(page_data(df))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8", newline="\n")
    print(f"[완료] {OUT.relative_to(ROOT).as_posix()} ({len(html.encode('utf-8')):,} bytes)")


if __name__ == "__main__":
    main()
