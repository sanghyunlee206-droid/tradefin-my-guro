"""한빛식당(가상) 입구 키오스크 — 세로형 터치스크린용 한 장.

숫자는 lunch_page.py와 같은 계산(우리 예보관 · 다음 주 계획)에서 가져온다.
식단의 밥 · 국 · 반찬 4가지는 메인메뉴에 맞춰 AI가 구성한 '제안 예시'다(기록에 없음).
결과: workbench/day3/outputs/lunch_kiosk.html (Claude 아티팩트로 게시하는 본문 — doctype/head 없음)
실행: uv run python scripts/lunch_kiosk.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lunch_page as lp  # noqa: E402

OUT = lp.ROOT / "workbench/day3/outputs/lunch_kiosk.html"

# ---------------------------------------------------------------- 식단 구성(AI 제안 예시)
# 5찬 = 메인 + 반찬 4. 각 반찬은 (이름, 그림 종류)
MENUS = {
    "제육볶음": {"rice": ("흑미밥", "black"), "soup": ("애호박 된장국", "doenjang"),
              "sides": [("쌈채소 · 쌈장", "wrap"), ("계란찜", "egg"), ("콩나물무침", "sprouts"), ("배추김치", "kimchi")]},
    "샐러드": {"rice": ("귀리밥", "multi"), "soup": ("두부 미소국", "miso"),
            "sides": [("닭가슴살 구이", "chicken"), ("단호박찜", "pumpkin"), ("연근조림", "lotus"), ("깍두기", "radish")]},
    "카레": {"rice": ("쌀밥", "white"), "soup": ("유부 장국", "clear"),
           "sides": [("양배추 샐러드", "slaw"), ("감자채볶음", "potato"), ("단무지무침", "pickle"), ("깍두기", "radish")]},
    "생선구이": {"rice": ("쌀밥", "white"), "soup": ("소고기 미역국", "miyeok"),
             "sides": [("시금치나물", "greens"), ("도토리묵무침", "mook"), ("감자채볶음", "potato"), ("배추김치", "kimchi")]},
    "돈가스": {"rice": ("쌀밥", "white"), "soup": ("가쓰오 우동국", "clear"),
            "sides": [("양배추 샐러드", "slaw"), ("마카로니 샐러드", "macaroni"), ("단무지", "pickle"), ("깍두기", "radish")]},
}
MAIN_LABEL = {"생선구이": "고등어구이", "샐러드": "리코타 샐러드"}  # 그림 옆 이름(기록의 메인메뉴는 따로 표시)


def side_svg(kind: str, cx: float, cy: float) -> str:
    """반찬 그림 — 칸 가운데(cx, cy) 기준 약 70×60 안에 그린다."""
    k = {
        "kimchi": f'<path d="M{cx-28} {cy+14} q4 -30 26 -26 q22 -8 28 18 q2 12 -10 12 q-24 6 -44 -4z" fill="#E2553F"/>'
                  f'<path d="M{cx-18} {cy+2} q10 -8 20 0 M{cx} {cy-6} q10 -6 16 4" stroke="#B83A28" stroke-width="2.5" fill="none" stroke-linecap="round"/>',
        "radish": "".join(f'<rect x="{cx+dx}" y="{cy+dy}" width="16" height="16" rx="3" fill="#E8693F" stroke="#C94F2B" stroke-width="1"/>'
                          for dx, dy in [(-26, -4), (-8, -12), (10, -2), (-16, 10), (4, 12)]),
        "greens": "".join(f'<path d="M{cx+dx} {cy+18} q{6+dx/6} -30 {18+dx/8} -34" stroke="#3F8F3A" stroke-width="4" fill="none" stroke-linecap="round"/>'
                          for dx in (-26, -14, -2, 10)) + f'<circle cx="{cx-6}" cy="{cy}" r="2" fill="#F5F0E6"/><circle cx="{cx+12}" cy="{cy-8}" r="2" fill="#F5F0E6"/>',
        "sprouts": "".join(f'<path d="M{cx+dx} {cy+18} q-4 -18 {4+dx/10} -30" stroke="#F1E6B8" stroke-width="3" fill="none" stroke-linecap="round"/>'
                           f'<circle cx="{cx+dx+4+dx/10}" cy="{cy-13}" r="4" fill="#F2D35B"/>' for dx in (-24, -12, 0, 12, 22)),
        "egg": f'<rect x="{cx-30}" y="{cy-18}" width="60" height="38" rx="14" fill="#F7D046"/>'
               f'<path d="M{cx-22} {cy-6} q8 -6 16 0 t16 0 t14 0" stroke="#E2B22C" stroke-width="2" fill="none"/>'
               f'<circle cx="{cx-10}" cy="{cy+6}" r="2.5" fill="#6DB33F"/><circle cx="{cx+12}" cy="{cy+8}" r="2.5" fill="#E8693F"/>',
        "wrap": f'<path d="M{cx-34} {cy+16} q-2 -36 30 -34 q34 -4 36 30 q-30 14 -66 4z" fill="#7BC24F"/>'
                f'<path d="M{cx-24} {cy+8} q20 -26 46 -4" stroke="#5E9E3A" stroke-width="2.5" fill="none"/>'
                f'<circle cx="{cx+22}" cy="{cy+12}" r="9" fill="#9A4F23"/>',
        "chicken": f'<path d="M{cx-30} {cy+6} q2 -26 30 -24 q30 2 28 24 q-28 18 -58 0z" fill="#E7C08B"/>'
                   f'<path d="M{cx-18} {cy-8} l10 18 M{cx-2} {cy-12} l10 20 M{cx+14} {cy-10} l8 16" stroke="#B9844A" stroke-width="3" stroke-linecap="round"/>',
        "pumpkin": f'<path d="M{cx-30} {cy+14} q-4 -32 30 -30 q34 -2 30 30z" fill="#F0A13A"/>'
                   f'<path d="M{cx-30} {cy+14} q30 -10 60 0" stroke="#4E7F3A" stroke-width="5" fill="none" stroke-linecap="round"/>',
        "lotus": "".join(f'<circle cx="{cx+dx}" cy="{cy+dy}" r="13" fill="#B97A45"/>'
                         f'<circle cx="{cx+dx-4}" cy="{cy+dy-3}" r="2.5" fill="#7A4A25"/><circle cx="{cx+dx+4}" cy="{cy+dy-3}" r="2.5" fill="#7A4A25"/>'
                         f'<circle cx="{cx+dx}" cy="{cy+dy+4}" r="2.5" fill="#7A4A25"/>' for dx, dy in [(-16, -2), (12, -8), (6, 14)]),
        "slaw": f'<ellipse cx="{cx}" cy="{cy+2}" rx="32" ry="22" fill="#E3F1C9"/>'
                + "".join(f'<path d="M{cx+dx} {cy+dy} q8 -4 16 0" stroke="#A8CF6E" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
                          for dx, dy in [(-24, -6), (-6, -12), (6, 2), (-18, 10), (10, 12)])
                + f'<path d="M{cx-14} {cy-2} l8 4 M{cx+14} {cy+6} l8 -3" stroke="#F07B2C" stroke-width="3" stroke-linecap="round"/>'
                + f'<path d="M{cx-26} {cy-10} q26 14 52 0" stroke="#FFF6DC" stroke-width="4" fill="none" stroke-linecap="round"/>',
        "potato": "".join(f'<path d="M{cx+dx} {cy+dy} l{24} {-6}" stroke="#F2CF63" stroke-width="5" stroke-linecap="round"/>'
                          for dx, dy in [(-28, -10), (-20, 0), (-30, 8), (-6, 12), (0, -4), (-12, -16)])
                  + f'<circle cx="{cx+14}" cy="{cy+4}" r="2.5" fill="#E8693F"/><circle cx="{cx-14}" cy="{cy+14}" r="2.5" fill="#6DB33F"/>',
        "pickle": "".join(f'<ellipse cx="{cx+dx}" cy="{cy+dy}" rx="13" ry="9" fill="#F6D847" stroke="#E2BE2C" stroke-width="1.5"/>'
                          for dx, dy in [(-16, -6), (10, -10), (-4, 10), (20, 8)]),
        "mook": "".join(f'<rect x="{cx+dx}" y="{cy+dy}" width="17" height="15" rx="3" fill="#8A5A3A"/>' for dx, dy in [(-26, -10), (-6, -14), (12, -6), (-18, 8), (4, 8)])
                + f'<path d="M{cx-28} {cy+4} q10 -8 20 0" stroke="#7BC24F" stroke-width="3" fill="none" stroke-linecap="round"/>',
        "macaroni": "".join(f'<path d="M{cx+dx} {cy+dy} a7 7 0 1 1 10 0" stroke="#F3D88A" stroke-width="5" fill="none" stroke-linecap="round"/>'
                            for dx, dy in [(-26, -4), (-10, -12), (6, -2), (-16, 12), (10, 12)])
                    + f'<circle cx="{cx+20}" cy="{cy-10}" r="2.5" fill="#E8693F"/><circle cx="{cx-4}" cy="{cy+4}" r="2.5" fill="#6DB33F"/>',
    }
    return f'<g>{k[kind]}</g>'


def rice_svg(kind: str, cx: float, cy: float) -> str:
    col = {"white": "#FFFFFF", "black": "#8E6C96", "multi": "#EADBC0"}[kind]
    dots = "" if kind == "white" else "".join(
        f'<circle cx="{cx+dx}" cy="{cy+dy}" r="2" fill="{"#5E3F66" if kind == "black" else "#B79A6A"}"/>'
        for dx, dy in [(-30, 10), (-10, -6), (8, 6), (26, 14), (-20, 24), (14, 26), (0, -18)])
    return (f'<path d="M{cx-52} {cy+40} q-6 -58 52 -66 q58 8 52 66z" fill="{col}" stroke="#E1E4E8" stroke-width="1.5"/>{dots}'
            + lp.face(cx, cy + 14, 8))


def soup_svg(kind: str, cx: float, cy: float) -> str:
    broth = {"doenjang": "#C98A45", "miso": "#D9A766", "clear": "#E9C88A", "miyeok": "#C4A06A"}[kind]
    extra = {
        "doenjang": f'<rect x="{cx-22}" y="{cy-10}" width="12" height="12" rx="2" fill="#F8F4EA"/><circle cx="{cx+16}" cy="{cy+4}" r="7" fill="#9BC25A"/>',
        "miso": f'<rect x="{cx-20}" y="{cy-8}" width="13" height="13" rx="2" fill="#FFF8EC"/><rect x="{cx+8}" y="{cy+2}" width="13" height="13" rx="2" fill="#FFF8EC"/>',
        "clear": f'<rect x="{cx-24}" y="{cy-8}" width="18" height="10" rx="3" fill="#E7B55E"/><rect x="{cx+6}" y="{cy+4}" width="18" height="10" rx="3" fill="#E7B55E"/>',
        "miyeok": f'<path d="M{cx-30} {cy} q10 -12 20 0 t20 0 t20 0" stroke="#2F5D3A" stroke-width="6" fill="none" stroke-linecap="round"/>'
                  f'<rect x="{cx+14}" y="{cy+6}" width="10" height="8" rx="2" fill="#8A4F3A"/>',
    }[kind]
    return (f'<ellipse cx="{cx}" cy="{cy+4}" rx="54" ry="40" fill="#F7EDE0" stroke="#E3D3BE" stroke-width="2"/>'
            f'<ellipse cx="{cx}" cy="{cy+2}" rx="44" ry="31" fill="{broth}"/>{extra}'
            f'<circle cx="{cx-10}" cy="{cy+14}" r="3.5" fill="#6DB33F"/><circle cx="{cx+24}" cy="{cy-12}" r="3" fill="#6DB33F"/>')


def kiosk_tray(menu: str) -> str:
    m = MENUS[menu]
    tops = [(16, 61), (114, 159), (212, 257), (310, 355)]  # (x, cx)
    sides = "".join(side_svg(kind, cx, 66) for (_, cx), (_, kind) in zip(tops, m["sides"]))
    s = 1.12  # 메인 그림(lunch_page의 식판 그림)을 가운데 칸에 맞춰 키운다
    main = (f'<g transform="translate({210 - 180 * s:.1f} {206 - 66 * s:.1f}) scale({s})">'
            f'{lp.MAIN_DISH.get(menu, lp.DEFAULT_DISH)}{lp.face(*lp.FACE_POS.get(menu, (180, 64, 10)))}</g>')
    return f"""<svg viewBox="0 0 420 300" role="img" aria-label="{menu} 식판 그림" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="steel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F3F5F7"/><stop offset=".55" stop-color="#D6DCE2"/><stop offset="1" stop-color="#EEF1F4"/></linearGradient></defs>
<rect x="4" y="4" width="412" height="292" rx="30" fill="url(#steel)" stroke="#B8C0C8" stroke-width="2"/>
<g fill="#E6EAEE" stroke="#C3CAD1" stroke-width="1.5">
{"".join(f'<rect x="{x}" y="16" width="94" height="100" rx="16"/>' for x, _ in tops)}
<rect x="16" y="124" width="122" height="160" rx="18"/><rect x="146" y="124" width="128" height="160" rx="18"/><rect x="282" y="124" width="122" height="160" rx="18"/></g>
{sides}
<g>{rice_svg(m["rice"][1], 77, 206)}</g>
<g>{soup_svg(m["soup"][1], 343, 204)}</g>
{main}
</svg>"""


def build_days() -> list[dict]:
    df = lp.load_clean()
    cards = lp.build_beliefs(df, lp.load_beliefs())
    score = lp.build_score(df)
    nw = lp.build_next_week(df, score, cards)
    days = []
    for d in nw["days"]:
        m = MENUS[d["menu"]]
        days.append({
            "date": d["date"], "weekday": d["weekday"], "weather": d["weather"], "temp": d["temp"],
            "event": d["event"], "payday": d["payday"], "att": d["att"],
            "forecast": d["forecast"], "prep": d["prep"],
            "main": d["menu"], "main_label": MAIN_LABEL.get(d["menu"], d["menu"]),
            "rice": m["rice"][0], "soup": m["soup"][0], "sides": [s[0] for s in m["sides"]],
            "svg": kiosk_tray(d["menu"]),
        })
    return days, score["chosen"]


# ---------------------------------------------------------------- 페이지
PAGE = r"""<title>한빛식당 입구 키오스크</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Jua&family=Noto+Sans+KR:wght@400;500;700;900&display=swap">
<style>
/* 세로형 키오스크(1080×1920)와 휴대폰을 한 단으로: 오늘 → 남은 식수 → 식판 → 번호 입력. 스테인리스 식당 입구 화면 한 가지 모습으로 고정. */
:root{
  --bg:#E9EEF2; --panel:#FFFFFF; --ink:#13202B; --muted:#55636F; --line:#D3DBE2;
  --accent:#0F766E; --accent-ink:#FFFFFF; --warn:#C2410C; --glow:#FFC83D; --steel:#C7D0D8;
  --display:'Jua','Noto Sans KR',system-ui,sans-serif;
  --body:'Noto Sans KR',system-ui,-apple-system,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;
  color-scheme:light;
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--body);font-size:clamp(16px,1.9vw,22px);
  line-height:1.5;word-break:keep-all;overflow-wrap:break-word;-webkit-tap-highlight-color:transparent}
.wrap{max-width:1080px;margin:0 auto;padding-block:clamp(14px,2.4vw,32px);
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));
  display:grid;gap:clamp(12px,1.8vw,22px)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:clamp(18px,2.4vw,30px);padding:clamp(16px,2.6vw,34px);min-width:0}

/* 오늘 */
.today{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:10px 20px}
.brand{font-size:clamp(15px,1.7vw,20px);color:var(--muted);font-weight:500;margin:0 0 2px}
.date{font-family:var(--display);font-size:clamp(34px,6vw,68px);line-height:1.05;margin:0;letter-spacing:-0.01em}
.wx{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:clamp(15px,1.8vw,21px);font-weight:700;padding:6px 14px;border-radius:999px;background:var(--bg);color:var(--ink);border:1px solid var(--line)}
.chip.temp{font-variant-numeric:tabular-nums}
.chip.flag{background:var(--panel);border-color:var(--warn);color:var(--warn)}
.chip.sample{background:var(--panel);border-style:dashed;color:var(--muted);font-weight:500}
.clock{font-variant-numeric:tabular-nums;color:var(--muted);font-weight:500;font-size:clamp(15px,1.8vw,21px)}

/* 남은 식수 */
.count{display:grid;gap:10px}
.count .label{font-size:clamp(17px,2.2vw,26px);font-weight:700;margin:0;color:var(--muted)}
.count .num{font-family:var(--display);font-size:clamp(84px,17vw,200px);line-height:.95;margin:0;font-variant-numeric:tabular-nums;letter-spacing:-0.02em}
.count .num small{font-size:.32em;margin-left:.15em;color:var(--muted)}
.count .num.bump{animation:bump .45s ease}
@keyframes bump{0%{transform:scale(1)}35%{transform:scale(.94)}100%{transform:scale(1)}}
.bar{height:clamp(14px,1.8vw,22px);background:var(--bg);border-radius:999px;overflow:hidden;border:1px solid var(--line)}
.bar i{display:block;height:100%;width:0;background:var(--accent);border-radius:999px;transition:width .4s ease}
.count .facts{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0;font-size:clamp(15px,1.8vw,21px);color:var(--ink)}
.count .facts b{font-variant-numeric:tabular-nums}
.state{font-weight:700;margin:0;font-size:clamp(16px,2vw,24px)}
.state.over{color:var(--warn)}
.state.ok{color:var(--accent)}

/* 식판 */
.menu{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:clamp(14px,2.4vw,30px);align-items:center}
.menu h2{font-family:var(--display);font-weight:400;font-size:clamp(26px,3.6vw,42px);margin:0 0 10px;line-height:1.15}
.tray svg{width:100%;height:auto;display:block}
.tray .face{transform-box:fill-box;transform-origin:center;animation:bob 2.6s ease-in-out infinite}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-2px)}}
.dishes{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.dishes li{display:flex;gap:12px;align-items:baseline;font-size:clamp(17px,2.1vw,25px);padding:4px 0;border-bottom:1px dashed var(--line)}
.dishes li:last-child{border-bottom:0}
.dishes .k{flex:none;width:3.2em;color:var(--muted);font-size:.78em;font-weight:500}
.dishes .main{font-weight:900;color:var(--accent)}
.menu-note{margin:10px 0 0;color:var(--muted);font-size:clamp(14px,1.5vw,17px)}

/* 번호 입력 */
.checkin h2{font-family:var(--display);font-weight:400;font-size:clamp(26px,3.6vw,42px);margin:0 0 4px}
.checkin .hint{margin:0 0 14px;color:var(--muted)}
.slots{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:clamp(8px,1.4vw,16px);max-width:560px;margin:0 auto 16px}
.slot{aspect-ratio:1/1.1;max-width:100%;border-radius:18px;border:2px solid var(--line);background:var(--bg);display:grid;place-items:center;
  font-family:var(--display);font-size:clamp(40px,7vw,84px);font-variant-numeric:tabular-nums}
.slot.filled{border-color:var(--accent);background:var(--panel)}
.slot.next{border-color:var(--ink)}
.pad{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(8px,1.4vw,16px);max-width:560px;margin:0 auto}
.key,.eat,.ghost{font:inherit;cursor:pointer;border-radius:18px;-webkit-user-select:none;user-select:none;touch-action:manipulation}
.key{min-height:clamp(64px,9vw,112px);font-family:var(--display);font-size:clamp(30px,5vw,58px);background:var(--panel);color:var(--ink);border:2px solid var(--line)}
.key.fn{font-family:var(--body);font-size:clamp(17px,2.2vw,26px);font-weight:700;color:var(--muted);background:var(--bg)}
.key:active{transform:translateY(1px);background:var(--bg)}
.eat{display:block;width:100%;max-width:560px;margin:16px auto 0;min-height:clamp(72px,10vw,124px);border:0;background:var(--accent);color:var(--accent-ink);
  font-family:var(--display);font-size:clamp(32px,5.4vw,62px)}
.eat:disabled{background:var(--steel);color:var(--panel);cursor:not-allowed}
.key:focus-visible,.eat:focus-visible,.ghost:focus-visible,select:focus-visible{outline:4px solid var(--glow);outline-offset:3px}
.confirm{max-width:560px;margin:16px auto 0;border:2px solid var(--warn);border-radius:18px;padding:16px 18px;background:var(--panel)}
.confirm p{margin:0 0 12px;font-weight:700}
.confirm .row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.ghost{min-height:64px;border:2px solid var(--line);background:var(--panel);color:var(--ink);font-weight:700;font-size:clamp(17px,2.1vw,24px)}
.ghost.go{background:var(--warn);border-color:var(--warn);color:var(--accent-ink)}
.toast{max-width:560px;margin:16px auto 0;text-align:center;font-weight:700;font-size:clamp(18px,2.4vw,28px);min-height:1.6em;color:var(--accent)}
.toast.err{color:var(--warn)}

/* 관리 */
.staff{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;justify-content:space-between;font-size:clamp(14px,1.5vw,17px);color:var(--muted)}
.staff label{display:flex;gap:8px;align-items:center}
.staff select,.staff .ghost{font:inherit;font-size:15px;min-height:44px;padding:0 12px;border-radius:12px;border:1px solid var(--line);background:var(--panel);color:var(--ink)}
.staff p{margin:0;flex-basis:100%}
.sync{font-weight:700}
.sync.local{color:var(--warn)}
@media (max-width:640px){ .menu{grid-template-columns:1fr} }
@media (prefers-reduced-motion:reduce){ .tray .face,.count .num.bump{animation:none} .bar i{transition:none} }
</style>

<div class="wrap">
  <section class="panel today" aria-label="오늘">
    <div>
      <p class="brand">(가상) 한빛정밀(주) 본사 구내식당 · 한빛식당</p>
      <h1 class="date" id="date">10월 21일 수요일</h1>
    </div>
    <div class="wx" id="wx"></div>
  </section>

  <section class="panel count" aria-label="남은 예상 식수">
    <p class="label" id="count-label">지금부터 오실 것 같은 분</p>
    <p class="num" id="remain" aria-live="polite">0<small>명</small></p>
    <div class="bar" role="img" id="bar-wrap" aria-label="식사 진행"><i id="bar"></i></div>
    <p class="facts"><span>예상 식수 <b id="f-forecast">0</b>명</span><span>지금까지 식사 <b id="f-eaten">0</b>명</span><span>준비 <b id="f-prep">0</b>인분</span></p>
    <p class="state ok" id="state"></p>
  </section>

  <section class="panel menu" aria-label="오늘의 식단">
    <div class="tray" id="tray"></div>
    <div>
      <h2>오늘의 식판</h2>
      <ul class="dishes" id="dishes"></ul>
      <p class="menu-note">메인메뉴는 식당 계획표 그대로이고, 밥 · 국 · 반찬은 메인에 맞춰 짜 본 예시예요.</p>
    </div>
  </section>

  <section class="panel checkin" aria-label="식사 체크">
    <h2>사원증 끝번호 4자리</h2>
    <p class="hint">번호를 누르고 <b>식사</b>를 눌러 주세요. 남은 식수가 한 분씩 줄어요.</p>
    <div class="slots" id="slots" aria-live="polite"></div>
    <div class="pad" id="pad"></div>
    <div class="confirm" id="confirm" hidden>
      <p id="confirm-text"></p>
      <div class="row"><button type="button" class="ghost" id="no">취소</button><button type="button" class="ghost go" id="yes">그래도 식사</button></div>
    </div>
    <button type="button" class="eat" id="eat" disabled>식사</button>
    <p class="toast" id="toast" role="status"></p>
  </section>

  <section class="staff" aria-label="관리">
    <label for="day">날짜(관리용) <select id="day"></select></label>
    <button type="button" class="ghost" id="undo">방금 기록 취소</button>
    <span class="sync" id="sync">기록 저장소 연결 중</span>
    <p>예상 식수: 한빛식당 밥 예보의 우리 예보관(__MODEL__) · 준비 = 예보 + 10인분 · 회사와 인물은 모두 가상입니다.</p>
  </section>
</div>

<script type="application/json" id="kiosk-data">__DATA__</script>
<script>
(function(){
  const DAYS = JSON.parse(document.getElementById('kiosk-data').textContent);
  const $ = (id)=>document.getElementById(id);
  const WD = {월:'월요일',화:'화요일',수:'수요일',목:'목요일',금:'금요일'};
  const LS_KEY = 'hanbit-kiosk-taps';
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // 오늘 날짜가 계획에 있으면 그날, 없으면 첫날(예시)
  const pad2 = (n)=>String(n).padStart(2,'0');
  const now = new Date();
  const todayIso = `${now.getFullYear()}-${pad2(now.getMonth()+1)}-${pad2(now.getDate())}`;
  let cur = Math.max(0, DAYS.findIndex(d=>d.date===todayIso));
  const isSample = ()=> DAYS[cur].date !== todayIso;

  let digits = '';
  let taps = [];            // 이 날짜의 기록 [{id, id4, at}]
  let db = null, unsub = null, mode = 'loading', lastRef = null, lastLocal = null, readOnly = false;

  // ---------- 화면 그리기
  function renderDay(){
    const d = DAYS[cur];
    const [y,m,dd] = d.date.split('-').map(Number);
    $('date').textContent = `${m}월 ${dd}일 ${WD[d.weekday]}`;
    const wx = $('wx'); wx.textContent = '';
    const chip = (t, cls)=>{ const s=document.createElement('span'); s.className='chip'+(cls?' '+cls:''); s.textContent=t; wx.appendChild(s); };
    chip(`${d.weather} 예보`); chip(`최고 ${d.temp}°C`, 'temp');
    if(d.event) chip(d.event);
    if(d.payday) chip('월급날', 'flag');
    if(isSample()) chip('예시 날짜', 'sample');
    const clock = document.createElement('span'); clock.className='clock'; clock.id='clock'; wx.appendChild(clock); tick();
    $('tray').innerHTML = d.svg;  // 스크립트가 만든 그림
    const ul = $('dishes'); ul.textContent='';
    const li = (k, v, main)=>{ const e=document.createElement('li'); const a=document.createElement('span'); a.className='k'; a.textContent=k;
      const b=document.createElement('span'); b.textContent=v; if(main) b.className='main'; e.append(a,b); ul.appendChild(e); };
    li('메인', d.main_label + (d.main_label!==d.main ? ` (${d.main})` : ''), true);
    li('밥', d.rice); li('국', d.soup);
    d.sides.forEach((s,i)=>li(i===0?'반찬':'', s));
    $('f-forecast').textContent = d.forecast; $('f-prep').textContent = d.prep;
    renderCount(false);
  }
  function tick(){ const c=$('clock'); if(!c) return; const t=new Date(); c.textContent=`${pad2(t.getHours())}:${pad2(t.getMinutes())}`; }
  setInterval(tick, 30000);

  function renderCount(bump){
    const d = DAYS[cur], eaten = taps.length, remain = d.forecast - eaten;
    const num = $('remain');
    num.firstChild.nodeValue = Math.abs(remain);
    $('count-label').textContent = remain >= 0 ? '지금부터 오실 것 같은 분' : '예상보다 더 오신 분';
    $('f-eaten').textContent = eaten;
    $('bar').style.width = Math.min(100, eaten / d.forecast * 100) + '%';
    $('bar-wrap').setAttribute('aria-label', `예상 ${d.forecast}명 중 ${eaten}명 식사`);
    const st = $('state'), left = d.prep - eaten;
    if(remain > 20){ st.className='state ok'; st.textContent = `준비한 ${d.prep}인분 중 ${left}인분이 남아 있어요.`; }
    else if(left >= 0){ st.className='state over'; st.textContent = `예상 인원에 거의 다 왔어요. 준비분은 ${left}인분 남았어요.`; }
    else { st.className='state over'; st.textContent = `준비한 ${d.prep}인분보다 ${-left}분 더 오셨어요. 주방에 알려 주세요.`; }
    if(bump && !reduce){ num.classList.remove('bump'); void num.offsetWidth; num.classList.add('bump'); }
  }

  function renderSlots(){
    const s = $('slots'); s.textContent='';
    for(let i=0;i<4;i++){ const e=document.createElement('div'); e.className='slot'+(digits[i]?' filled':'')+(i===digits.length?' next':'');
      e.textContent = digits[i] || ''; s.appendChild(e); }
    s.setAttribute('aria-label', digits ? `입력한 번호 ${digits.split('').join(' ')}` : '번호를 눌러 주세요');
    $('eat').disabled = digits.length !== 4 || readOnly;
  }

  // ---------- 번호판
  const keys = ['1','2','3','4','5','6','7','8','9','C','0','←'];
  keys.forEach(k=>{
    const b=document.createElement('button'); b.type='button'; b.className='key'+(k==='C'||k==='←'?' fn':'');
    b.textContent = k==='C' ? '다시' : k==='←' ? '지우기' : k;
    b.setAttribute('aria-label', k==='C'?'전부 지우기':k==='←'?'한 자리 지우기':k);
    b.addEventListener('click', ()=>press(k)); $('pad').appendChild(b);
  });
  function press(k){
    wake();
    $('confirm').hidden = true;
    if(k==='C') digits=''; else if(k==='←') digits=digits.slice(0,-1); else if(digits.length<4) digits+=k;
    toast(''); renderSlots();
  }
  document.addEventListener('keydown', e=>{
    if(/^[0-9]$/.test(e.key)) press(e.key); else if(e.key==='Backspace') press('←');
    else if(e.key==='Enter' && !$('eat').disabled) $('eat').click();
  });

  $('eat').addEventListener('click', ()=>{
    if(digits.length!==4) return;
    if(taps.some(t=>t.id4===digits)){
      $('confirm-text').textContent = `${digits}번은 오늘 이미 식사로 기록됐어요. 끝번호가 같은 동료일 수 있어요. 식사로 기록할까요?`;
      $('confirm').hidden = false; return;
    }
    record();
  });
  $('no').addEventListener('click', ()=>{ $('confirm').hidden=true; digits=''; renderSlots(); toast(''); });
  $('yes').addEventListener('click', ()=>{ $('confirm').hidden=true; record(); });

  async function record(){
    const id4 = digits, d = DAYS[cur], at = new Date().toISOString();
    digits=''; renderSlots();
    if(mode==='db'){
      try{ lastRef = await db.collection('meals').add({date:d.date, id4, at}); toast(`${id4}님, 맛있게 드세요.`); }
      catch(e){
        if(e && e.code==='invalid_argument'){ readOnly=true; renderSlots(); toast('이 화면은 기록 권한이 없어요. 관리자에게 알려 주세요.', true); }
        else if(e && e.code==='quota_exceeded'){ toast('기록 저장 공간이 가득 찼어요. 관리자에게 알려 주세요.', true); }
        else toast('기록하지 못했어요. 잠시 뒤 다시 눌러 주세요.', true);
      }
    } else {
      const t = {id:'l'+Date.now(), id4, at, date:d.date}; lastLocal = t;
      taps.push(t); saveLocal(); renderCount(true); toast(`${id4}님, 맛있게 드세요.`);
    }
  }

  $('undo').addEventListener('click', async ()=>{
    if(mode==='db' && lastRef){ try{ await lastRef.delete(); lastRef=null; toast('방금 기록을 취소했어요.'); }catch(e){ toast('취소하지 못했어요.', true); } }
    else if(mode!=='db' && lastLocal){ taps = taps.filter(t=>t!==lastLocal); lastLocal=null; saveLocal(); renderCount(true); toast('방금 기록을 취소했어요.'); }
    else toast('취소할 기록이 없어요.', true);
  });

  let toastTimer;
  function toast(msg, err){ const t=$('toast'); t.textContent=msg; t.className='toast'+(err?' err':''); clearTimeout(toastTimer); if(msg) toastTimer=setTimeout(()=>{t.textContent='';}, 4000); }

  // ---------- 날짜(관리용)
  DAYS.forEach((d,i)=>{ const o=document.createElement('option'); o.value=i; const [,m,dd]=d.date.split('-').map(Number);
    o.textContent=`${m}/${dd}(${d.weekday}) ${d.main}`; $('day').appendChild(o); });
  $('day').value = cur;
  $('day').addEventListener('change', e=>{ cur=+e.target.value; lastRef=null; lastLocal=null; renderDay(); subscribe(); });

  // ---------- 저장: 공유 저장소(db), 없으면 이 화면에서만(localStorage)
  function loadLocal(){ try{ const all=JSON.parse(localStorage.getItem(LS_KEY)||'[]'); return all.filter(t=>t.date===DAYS[cur].date); }catch(e){ return []; } }
  function saveLocal(){ try{ const all=JSON.parse(localStorage.getItem(LS_KEY)||'[]').filter(t=>t.date!==DAYS[cur].date); localStorage.setItem(LS_KEY, JSON.stringify(all.concat(taps))); }catch(e){} }
  function setSync(text, local){ const s=$('sync'); s.textContent=text; s.className='sync'+(local?' local':''); }

  function subscribe(){
    if(unsub){ unsub(); unsub=null; }
    if(mode!=='db'){ taps = loadLocal(); renderCount(false); return; }
    taps = []; renderCount(false);
    setSync('기록 저장소 연결 중', false);
    const timer = setTimeout(()=>setSync('기록 저장소에 아직 닿지 않았어요. 숫자가 늦을 수 있어요.', true), 10000);
    const date = DAYS[cur].date;
    unsub = db.collection('meals').where('date','==',date).onSnapshot(snap=>{
      if(DAYS[cur].date!==date) return;
      const before = taps.length;
      taps = snap.docs.map(doc=>({id:doc.id, ...doc.data()}));
      if(!snap.metadata.fromCache){ clearTimeout(timer); setSync('모든 화면과 함께 세는 중', false); }
      renderCount(taps.length!==before);
    }, err=>{
      clearTimeout(timer);
      mode='local'; setSync('저장소에 닿지 않아 이 화면에서만 세는 중', true); taps = loadLocal(); renderCount(false);
    });
  }

  // 화면 꺼짐 막기(키오스크) — 거절돼도 괜찮다
  let lock=null; async function wake(){ if(lock||!('wakeLock' in navigator)) return; try{ lock=await navigator.wakeLock.request('screen'); lock.addEventListener('release',()=>{lock=null;}); }catch(e){} }

  renderDay(); renderSlots();
  mode='local'; taps=loadLocal(); renderCount(false); setSync('이 화면에서만 세는 중(저장소 확인 중)', true);
  const c = window.claude;
  if(c && typeof c.use==='function'){
    c.use('db').then(x=>{ if(x){ db=x; mode='db'; subscribe(); } else setSync('이 화면에서만 세는 중 — 새로고침하면 이 기기에만 남아요', true); })
     .catch(()=>setSync('이 화면에서만 세는 중', true));
  } else setSync('이 화면에서만 세는 중 — 새로고침하면 이 기기에만 남아요', true);
})();
</script>
"""


def main() -> None:
    days, chosen = build_days()
    data = json.dumps(days, ensure_ascii=False, sort_keys=True).replace("<", "\\u003c")
    html_text = PAGE.replace("__DATA__", data).replace("__MODEL__", chosen)
    OUT.write_text(html_text, encoding="utf-8")
    for d in days:
        print(f"{d['date']}({d['weekday']}) {d['weather']} {d['temp']:g}°C 예보 {d['forecast']} 준비 {d['prep']} "
              f"| {d['main_label']} · {d['rice']} · {d['soup']} · {' · '.join(d['sides'])}")
    print(f"→ {OUT.relative_to(lp.ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
