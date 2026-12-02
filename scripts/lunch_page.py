"""한빛식당(가상) 밥 예보 페이지 — 안내서 「5. 감 검증」 · 「6. 페이지 규칙」.

workbench/day3/outputs/lunch_clean.csv 를 읽어 계산하고
workbench/day3/outputs/hanbit_lunch.html 한 장을 쓴다(같은 입력이면 같은 페이지).
지금 구역: 머리 → 영양사님 감 검증
실행: uv run python scripts/lunch_page.py
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "workbench/day3/outputs/lunch_clean.csv"
MEMO = ROOT / "labs/day3/lab-c/nutritionist_memo.md"
OUT = ROOT / "workbench/day3/outputs/hanbit_lunch.html"

THRESHOLD = 2.0  # 100명당 2명 — 사람이 정한 '차이 있음' 선

ACCENT = "#0F766E"   # 강조(맞음)
WARN = "#C2410C"     # 경고(틀림)
GRAY = "#6B7280"     # 반만
BAR_GRAY = "#CBD5E1"


# ---------------------------------------------------------------- 데이터
def load_clean() -> pd.DataFrame:
    df = pd.read_csv(CLEAN, encoding="utf-8-sig", dtype={"행사": str, "비고": str})
    df["행사"] = df["행사"].fillna("")
    df["per100"] = df["식수"] / df["출근예정"] * 100
    return df


def load_beliefs() -> list[str]:
    """메모의 '제가 믿는 다섯 가지' 글을 그대로 읽는다(굵은 글씨 표시만 뗀다)."""
    text = MEMO.read_text(encoding="utf-8")
    block = text.split("## 제가 믿는 다섯 가지", 1)[1].split("##", 1)[0]
    items = re.findall(r"^\d+\.\s+(.+)$", block, flags=re.M)
    return [i.replace("**", "").strip() for i in items]


# ---------------------------------------------------------------- 감 검증 계산
def verdict(diff_as_believed: float) -> str:
    """믿음 방향으로 잰 차이(+면 믿음대로)."""
    if diff_as_believed >= THRESHOLD:
        return "맞음"
    if diff_as_believed <= -THRESHOLD:
        return "틀림"
    return "반만"


def group(df: pd.DataFrame, mask, label: str) -> dict:
    sub = df[mask]
    return {"label": label, "value": round(float(sub["per100"].mean()), 1), "n": int(len(sub)),
            "_raw": float(sub["per100"].mean())}


def two_way(card_id, belief, a, b, believed_higher: str, note: str) -> dict:
    """a, b 두 묶음 비교. believed_higher: 믿음상 더 높아야 하는 쪽('a' 또는 'b')."""
    diff = a["_raw"] - b["_raw"] if believed_higher == "a" else b["_raw"] - a["_raw"]
    v = verdict(diff)
    gap = abs(a["value"] - b["value"])  # 화면 글은 화면에 보이는 두 숫자의 차이로 쓴다(판정은 반올림 전 값)
    hi, lo = (a, b) if a["_raw"] >= b["_raw"] else (b, a)
    if gap < THRESHOLD:
        reading = f"{a['label']}과 {b['label']}의 차이가 100명당 {gap:.1f}명으로 기준(2명)보다 작습니다."
    else:
        reading = f"{hi['label']}이 {lo['label']}보다 100명당 {gap:.1f}명 많습니다."
    return {"id": card_id, "belief": belief, "kind": "two", "groups": [strip(a), strip(b)],
            "verdict": v, "reading": reading, "note": note}


def strip(g: dict) -> dict:
    return {k: v for k, v in g.items() if not k.startswith("_")}


def build_beliefs(df: pd.DataFrame, texts: list[str]) -> list[dict]:
    base = df[(df["행사"] == "") & (df["월급날"] == 0)]  # 행사 없고 월급날 아닌 날
    cards = []

    # 믿음 1 비 vs 맑음 — 비가 더 많아야
    cards.append(two_way("b1", texts[0],
                         group(base, base["날씨"] == "비", "비 오는 날"),
                         group(base, base["날씨"] == "맑음", "맑은 날"), "a",
                         "흐림 · 눈 · 모름인 날은 넣지 않았습니다."))

    # 믿음 2 금 vs 월–목 — 금이 더 적어야
    cards.append(two_way("b2", texts[1],
                         group(base, base["요일"] == "금", "금요일"),
                         group(base, base["요일"].isin(["월", "화", "수", "목"]), "월–목"), "b", ""))

    # 믿음 3 메뉴별(높은 순) — 돈가스 1등, 2등보다 2명 이상
    m = (base.groupby("메인메뉴")["per100"].agg(["mean", "size"])
             .sort_values(["mean"], ascending=False))
    groups = [{"label": k, "value": round(float(r["mean"]), 1), "n": int(r["size"])} for k, r in m.iterrows()]
    first, second = m.index[0], m.index[1]
    if first == "돈가스" and m.iloc[0]["mean"] - m.iloc[1]["mean"] >= THRESHOLD:
        v = "맞음"
    elif m.iloc[0]["mean"] - m.loc["돈가스", "mean"] < THRESHOLD:
        v = "반만"
    else:
        v = "틀림"
    rank = list(m.index).index("돈가스") + 1
    gap_top = m.iloc[0]["mean"] - m.loc["돈가스", "mean"]
    if first == "돈가스":
        reading = (f"돈가스가 1등입니다. 2등 {second}보다 100명당 "
                   f"{m.iloc[0]['mean'] - m.iloc[1]['mean']:.1f}명 많습니다.")
    else:
        reading = (f"1등은 {first}입니다. 돈가스는 {len(m)}개 메뉴 중 {rank}등으로, "
                   f"1등보다 100명당 {gap_top:.1f}명 적습니다.")
    cards.append({"id": "b3", "belief": texts[2], "kind": "menu", "groups": groups,
                  "verdict": v, "reading": reading, "highlight": "돈가스",
                  "note": "메뉴마다 날 수가 다릅니다. 날 수가 적은 메뉴는 흔들리기 쉽습니다."})

    # 믿음 4 31도 이상 vs 25–31도 — 더우면 더 적어야
    t = base[base["최고기온"].notna()]
    hot = group(t, t["최고기온"] >= 31, "31도 이상")
    warm = group(t, (t["최고기온"] >= 25) & (t["최고기온"] < 31), "25–31도")
    c4 = two_way("b4", texts[3], hot, warm, "b",
                 f"31도 이상인 날은 {hot['n']}일입니다. 최고기온이 빈칸인 날은 넣지 않았습니다.")
    c4["hot_days"] = hot["n"]
    cards.append(c4)

    # 믿음 5 월 vs 화–목 — 월이 더 적어야
    cards.append(two_way("b5", texts[4],
                         group(base, base["요일"] == "월", "월요일"),
                         group(base, base["요일"].isin(["화", "수", "목"]), "화–목"), "b", ""))

    # 메모에 없던 규칙 — 월급날(모두) vs 보통 날
    pay = group(df, df["월급날"] == 1, "월급날")
    normal = group(base, base.index == base.index, "보통 날")
    gap = pay["value"] - normal["value"]
    if abs(pay["_raw"] - normal["_raw"]) >= THRESHOLD:
        reading = (f"월급날이 보통 날보다 100명당 {abs(gap):.1f}명 "
                   f"{'많습니다' if gap > 0 else '적습니다'}. 기준(2명)을 넘는 차이입니다.")
    else:
        reading = f"월급날과 보통 날의 차이가 100명당 {abs(gap):.1f}명으로 기준(2명)보다 작습니다."
    cards.append({"id": "pay", "belief": "월급날에는 식수가 달라진다 — 메모에는 없던 규칙입니다.",
                  "kind": "two", "groups": [strip(pay), strip(normal)], "verdict": "메모에 없던 규칙",
                  "reading": reading,
                  "note": "월급날은 행사가 있는 날까지 모두 넣었고, 보통 날은 행사 없고 월급날 아닌 날입니다."})
    return cards


# ---------------------------------------------------------------- HTML
CSS = f"""
*{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%}}
body{{margin:0;background:#F4F5F7;color:#1F2937;font-family:'Noto Sans KR',sans-serif;
 font-size:16px;line-height:1.6;word-break:keep-all;overflow-wrap:break-word}}
.wrap{{max-width:1080px;margin:0 auto;padding:32px 20px 64px}}
header{{padding:8px 0 24px;border-bottom:1px solid #E2E5EA;margin-bottom:32px}}
header h1{{margin:0 0 6px;font-size:32px;font-weight:700;letter-spacing:-0.02em}}
header p{{margin:0;color:#4B5563;font-size:15px}}
section h2{{font-size:22px;margin:0 0 6px;letter-spacing:-0.01em}}
section .lead{{margin:0 0 20px;color:#4B5563;font-size:15px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}}
.card{{background:#fff;border:1px solid #E2E5EA;border-radius:12px;padding:20px;min-width:0}}
.card.wide{{grid-column:1/-1}}
.card.extra{{border-style:dashed}}
.card-top{{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}}
.num{{font-size:14px;color:#6B7280;font-weight:500}}
.badge{{flex:none;display:inline-block;padding:2px 12px;border-radius:999px;font-size:14px;font-weight:700;color:#fff}}
.badge.ok{{background:{ACCENT}}} .badge.half{{background:{GRAY}}} .badge.no{{background:{WARN}}}
.badge.extra{{background:#fff;color:#374151;border:1px solid #9CA3AF}}
.quote{{margin:6px 0 14px;font-size:17px;font-weight:500}}
.pair{{display:flex;gap:12px;margin-bottom:10px}}
.pair div{{flex:1;background:#F4F5F7;border-radius:8px;padding:10px 12px}}
.pair b{{display:block;font-size:26px;line-height:1.2;font-variant-numeric:tabular-nums}}
.pair span{{font-size:14px;color:#4B5563}}
.chart{{position:relative;height:110px;margin:6px 0 10px}}
.chart.menu{{height:340px}}
.reading{{margin:0;font-size:15px}}
.note{{margin:6px 0 0;font-size:14px;color:#6B7280}}
.unit{{font-size:14px;color:#6B7280;margin:0 0 20px}}
@media (max-width:480px){{
 .wrap{{padding:20px 14px 48px}} header h1{{font-size:26px}}
 .grid{{grid-template-columns:1fr}} .pair b{{font-size:22px}}
}}
"""

JS = f"""
const DATA = JSON.parse(document.getElementById('page-data').textContent);
Chart.defaults.font.family = "'Noto Sans KR', sans-serif";
Chart.defaults.font.size = 14;
Chart.defaults.color = '#4B5563';
const COLORS = {{'맞음':'{ACCENT}','반만':'{GRAY}','틀림':'{WARN}','메모에 없던 규칙':'{ACCENT}'}};
const valueLabels = {{
  id:'valueLabels',
  afterDatasetsDraw(chart){{
    const {{ctx}} = chart; const ds = chart.data.datasets[0];
    chart.getDatasetMeta(0).data.forEach((bar,i)=>{{
      ctx.save(); ctx.fillStyle='#1F2937'; ctx.font='500 14px "Noto Sans KR", sans-serif';
      ctx.textBaseline='middle'; ctx.fillText(ds.data[i].toFixed(1), bar.x+6, bar.y); ctx.restore();
    }});
  }}
}};
DATA.beliefs.forEach(card=>{{
  const el = document.getElementById('chart-'+card.id); if(!el) return;
  const main = COLORS[card.verdict];
  const colors = card.kind==='menu'
    ? card.groups.map(g=> g.label===card.highlight ? main : '{BAR_GRAY}')
    : card.groups.map((g,i)=> i===0 ? main : '{BAR_GRAY}');
  new Chart(el, {{
    type:'bar',
    data:{{labels:card.groups.map(g=>g.label),
          datasets:[{{data:card.groups.map(g=>g.value),backgroundColor:colors,borderRadius:4,barThickness:card.kind==='menu'?18:24}}]}},
    options:{{indexAxis:'y',maintainAspectRatio:false,animation:false,
      layout:{{padding:{{right:44}}}},
      plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:(c)=>`100명당 ${{c.raw.toFixed(1)}}명 · ${{card.groups[c.dataIndex].n}}일`}}}}}},
      scales:{{x:{{beginAtZero:true,max:100,grid:{{color:'#EEF0F3'}},ticks:{{stepSize:25}}}},
              y:{{grid:{{display:false}}}}}}}}
  }});
}});
"""

BADGE_CLASS = {"맞음": "ok", "반만": "half", "틀림": "no", "메모에 없던 규칙": "extra"}


def card_html(c: dict, idx: int | None) -> str:
    e = html.escape
    num = f"믿음 {idx}" if idx else "메모에 없던 규칙"
    classes = "card" + (" wide" if c["kind"] == "menu" else "") + (" extra" if c["id"] == "pay" else "")
    badge = c["verdict"]
    out = [f'<article class="{classes}">',
           f'<div class="card-top"><span class="num">{num}</span>'
           f'<span class="badge {BADGE_CLASS[badge]}">{e(badge)}</span></div>',
           f'<p class="quote">{e(c["belief"])}</p>']
    if c["kind"] == "two":
        a, b = c["groups"]
        out.append('<div class="pair">'
                   f'<div><span>{e(a["label"])} · {a["n"]}일</span><b>{a["value"]:.1f}</b></div>'
                   f'<div><span>{e(b["label"])} · {b["n"]}일</span><b>{b["value"]:.1f}</b></div></div>')
        out.append(f'<div class="chart"><canvas id="chart-{c["id"]}" '
                   f'aria-label="{e(a["label"])} {a["value"]:.1f}, {e(b["label"])} {b["value"]:.1f}"></canvas></div>')
    else:
        top = c["groups"][0]
        dk = next(g for g in c["groups"] if g["label"] == c["highlight"])
        out.append('<div class="pair">'
                   f'<div><span>돈가스 · {dk["n"]}일</span><b>{dk["value"]:.1f}</b></div>'
                   f'<div><span>1등 {e(top["label"])} · {top["n"]}일</span><b>{top["value"]:.1f}</b></div></div>')
        out.append(f'<div class="chart menu"><canvas id="chart-{c["id"]}" aria-label="메뉴별 100명당 식수"></canvas></div>')
    out.append(f'<p class="reading">{e(c["reading"])}</p>')
    if c.get("note"):
        out.append(f'<p class="note">{e(c["note"])}</p>')
    out.append("</article>")
    return "\n".join(out)


def section_beliefs(cards: list[dict]) -> str:
    body = [card_html(c, i + 1 if c["id"] != "pay" else None) for i, c in enumerate(cards)]
    return f"""<section id="beliefs">
<h2>영양사님 감 검증</h2>
<p class="lead">정 영양사님(가상)이 30년 동안 믿어 온 다섯 가지를 지난 기록으로 확인했습니다.
출근 인원이 다른 날도 견줄 수 있게 <b>출근 100명당 식수</b>(식수 ÷ 출근예정 × 100)로 비교하고,
행사가 없고 월급날이 아닌 날만 썼습니다.</p>
<p class="unit">판정: 100명당 2명 이상 차이 나면 '차이 있음'(2명은 사람이 정한 선).
믿음대로 차이가 있으면 <b>맞음</b>, 차이가 2명보다 작으면 <b>반만</b>, 믿음과 반대로 차이가 있으면 <b>틀림</b>.</p>
<div class="grid">
{chr(10).join(body)}
</div>
</section>"""


def header_html(df: pd.DataFrame) -> str:
    start, end = df["날짜"].min(), df["날짜"].max()
    return f"""<header>
<h1>한빛식당 밥 예보</h1>
<p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {start} – {end} · 만든 사람 총무팀 최 대리(가상)</p>
</header>"""


def render(df: pd.DataFrame, cards: list[dict]) -> str:
    data = {"beliefs": cards}
    data_json = json.dumps(data, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    sections = [section_beliefs(cards)]  # 다음 단계에서 구역을 이 앞에 더한다
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 밥 예보</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
{header_html(df)}
{chr(10).join(sections)}
</div>
<script type="application/json" id="page-data">{data_json}</script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script>{JS}</script>
</body>
</html>
"""


def main() -> None:
    df = load_clean()
    texts = load_beliefs()
    assert len(texts) == 5, texts
    cards = build_beliefs(df, texts)
    OUT.write_text(render(df, cards), encoding="utf-8")

    for c in cards:
        gs = " vs ".join(f"{g['label']} {g['value']:.1f}({g['n']}일)" for g in c["groups"][:2])
        if c["kind"] == "menu":
            gs = " > ".join(f"{g['label']} {g['value']:.1f}({g['n']})" for g in c["groups"])
        print(f"[{c['id']}] {c['verdict']} | {gs}")
        print(f"     {c['reading']}")
    print(f"→ {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
