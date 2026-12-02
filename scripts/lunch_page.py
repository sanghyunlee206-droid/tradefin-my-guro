"""한빛식당(가상) 밥 예보 페이지 — 안내서 「5. 감 검증」 · 「6. 페이지 규칙」.

workbench/day3/outputs/lunch_clean.csv 를 읽어 계산하고
workbench/day3/outputs/hanbit_lunch.html 한 장을 쓴다(같은 입력이면 같은 페이지).
지금 구역: 머리 → 예보 성적표 → 영양사님 감 검증
실행: uv run python scripts/lunch_page.py
"""

from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.linear_model import LinearRegression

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


# ---------------------------------------------------------------- 예보관 시험 계산
TEST_START = "2026-09-14"
CAT_COLS = ["요일", "날씨", "메인메뉴", "행사"]
NUM_COLS = ["최고기온", "월급날", "출근예정"]
MENU_MULT = {"돈가스": 1.1, "카레": 1.1, "샐러드": 0.9}
COST_PER_MEAL = 4500  # 1인분 원가(가정)
BUFFER = 10           # AI 준비 = 예보 + 10


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def make_features(rows: pd.DataFrame, temp_fill: float, columns: list[str] | None = None) -> pd.DataFrame:
    """재료: 요일 · 날씨 · 최고기온(빈칸 = 배우는 기간 가운데 값) · 메인메뉴 · 행사(빈칸 = '없음') · 월급날 · 출근예정."""
    x = rows[CAT_COLS + NUM_COLS].copy()
    x["행사"] = x["행사"].replace("", "없음").fillna("없음")
    x["최고기온"] = x["최고기온"].fillna(temp_fill)
    x = pd.get_dummies(x, columns=CAT_COLS)  # drop_first 없이
    if columns is not None:  # 배울 때와 같은 열로 맞추고, 없는 열은 0
        x = x.reindex(columns=columns, fill_value=0)
    return x.astype(float)


def formula_for(df: pd.DataFrame, day: str, weekday: str, menu: str) -> tuple[float, list[int]]:
    """영양사님 공식: 그날 전 같은 요일 실제 식수 4개(가까운 날부터)의 평균 × 메뉴 배수."""
    prev = df[(df["요일"] == weekday) & (df["날짜"] < day)].sort_values("날짜", ascending=False).head(4)
    vals = prev["식수"].astype(int).tolist()
    return sum(vals) / len(vals) * MENU_MULT.get(menu, 1.0), vals


def build_score(df: pd.DataFrame) -> dict:
    train = df[df["날짜"] < TEST_START]
    test = df[df["날짜"] >= TEST_START]
    temp_fill = float(train["최고기온"].median())
    x_train = make_features(train, temp_fill)
    cols = list(x_train.columns)
    x_test = make_features(test, temp_fill, cols)
    y_train = train["식수"].astype(float)
    y_test = test["식수"].astype(float).to_numpy()

    models = {
        "선형 회귀": LinearRegression(),
        "LightGBM": LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=15,
                                  min_child_samples=5, random_state=42, verbose=-1),
    }
    preds, mae = {}, {}
    for name, m in models.items():
        m.fit(x_train, y_train)
        preds[name] = m.predict(x_test)
        mae[name] = float(abs(preds[name] - y_test).mean())
    chosen = min(mae, key=mae.get)
    other = [n for n in mae if n != chosen][0]

    days = []
    for (_, r), p in zip(test.iterrows(), preds[chosen]):
        f, prev4 = formula_for(df, r["날짜"], r["요일"], r["메인메뉴"])
        actual = int(r["식수"])
        ai_fc = round_half_up(p)
        ai_prep = ai_fc + BUFFER
        f_prep = round_half_up(f)
        days.append({
            "date": r["날짜"], "label": f"{int(r['날짜'][5:7])}/{int(r['날짜'][8:10])}",
            "weekday": r["요일"], "menu": r["메인메뉴"], "weather": r["날씨"], "event": r["행사"],
            "actual": actual, "ai_raw": float(p), "ai": ai_fc, "ai_prep": ai_prep,
            "formula_raw": f, "formula": f_prep, "prev4": prev4,
            "ai_left": max(ai_prep - actual, 0), "ai_short": max(actual - ai_prep, 0),
            "f_left": max(f_prep - actual, 0), "f_short": max(actual - f_prep, 0),
        })
    n = len(days)
    ai_left = sum(d["ai_left"] for d in days)
    f_left = sum(d["f_left"] for d in days)
    summary = {
        "ai_mae": round(mae[chosen], 1),
        "f_mae": round(sum(abs(d["formula_raw"] - d["actual"]) for d in days) / n, 1),
        "ai_left": ai_left, "ai_left_won": ai_left * COST_PER_MEAL,
        "f_left": f_left, "f_left_won": f_left * COST_PER_MEAL,
        "ai_short": sum(d["ai_short"] for d in days), "f_short": sum(d["f_short"] for d in days),
        "ai_short_days": sum(1 for d in days if d["ai_short"] > 0),
        "f_short_days": sum(1 for d in days if d["f_short"] > 0),
    }
    marks = {
        "2026-09-23": "추석 연휴 전날 · 돈가스 · 월급날",
        "2026-09-30": "비 오는 수요일 · 카레",
    }
    for d in days:
        d["mark"] = marks.get(d["date"], "")
    return {
        "_model": models[chosen], "_cols": cols, "_temp_fill": temp_fill,
        "train_n": len(train), "test_n": n, "test_start": test["날짜"].min(), "test_end": test["날짜"].max(),
        "train_start": train["날짜"].min(), "train_end": train["날짜"].max(),
        "mae": {k: round(v, 1) for k, v in mae.items()}, "chosen": chosen, "other": other,
        "days": days, "summary": summary,
    }


# ---------------------------------------------------------------- 다음 주 예보 계산
PLAN = ROOT / "labs/day3/lab-c/next_week_plan.csv"


def belief_numbers(cards: list[dict]) -> dict:
    """코멘트에 끼워 넣을 감 검증 숫자(이미 계산한 값을 그대로 쓴다)."""
    by = {c["id"]: c for c in cards}
    g = lambda cid, i: by[cid]["groups"][i]["value"]  # noqa: E731
    menu = {x["label"]: x["value"] for x in by["b3"]["groups"]}
    return {
        "rain_gap": round(g("b1", 0) - g("b1", 1), 1),
        "fri_gap": round(g("b2", 1) - g("b2", 0), 1),
        "pay_gap": round(g("pay", 1) - g("pay", 0), 1),
        "menu": menu, "menu_last": by["b3"]["groups"][-1]["label"],
    }


def build_next_week(df: pd.DataFrame, score: dict, cards: list[dict]) -> dict:
    plan = pd.read_csv(PLAN, encoding="utf-8-sig", dtype={"행사": str, "월급날": str})
    rows = pd.DataFrame({
        "날짜": plan["날짜"], "요일": plan["요일"], "메인메뉴": plan["메인메뉴"],
        "날씨": plan["날씨예보"], "최고기온": plan["최고기온예보"].astype(float),
        "행사": plan["행사"].fillna(""), "월급날": (plan["월급날"].fillna("").str.strip() == "Y").astype(int),
        "출근예정": plan["출근예정"].astype(int),
    })
    cols = score["_cols"]
    x = make_features(rows, score["_temp_fill"], cols)
    # 배울 때 없던 값이면 그 열이 0으로만 남는다 — 놓치지 않게 확인
    raw = pd.get_dummies(rows[CAT_COLS].assign(행사=rows["행사"].replace("", "없음")))
    unseen = [c for c in raw.columns if c not in cols]
    preds = score["_model"].predict(x)

    bn = belief_numbers(cards)
    usual_att = int(df["출근예정"].median())
    days = []
    for (_, r), p in zip(rows.iterrows(), preds):
        f, prev4 = formula_for(df, r["날짜"], r["요일"], r["메인메뉴"])
        fc = round_half_up(p)
        f_prep = round_half_up(f)
        days.append({
            "date": r["날짜"], "label": f"{int(r['날짜'][5:7])}/{int(r['날짜'][8:10])}",
            "weekday": r["요일"], "menu": r["메인메뉴"], "weather": r["날씨"],
            "temp": float(r["최고기온"]), "event": r["행사"], "payday": int(r["월급날"]),
            "att": int(r["출근예정"]), "forecast": fc, "prep": fc + BUFFER,
            "formula": f_prep, "prev4": prev4, "diff": fc - f_prep, "_raw": float(p),
        })
    hi = max(days, key=lambda d: d["forecast"])
    lo = min(days, key=lambda d: d["forecast"])
    for d in days:
        d["tag"] = "이번 주 가장 많은 날" if d is hi else ("이번 주 가장 적은 날" if d is lo else "")
        d["comment"] = comment_for(d, bn, usual_att)
    return {"days": days, "high": hi["date"], "low": lo["date"], "unseen": unseen,
            "chosen": score["chosen"], "usual_att": usual_att}


def josa(word: str, pair: str) -> str:
    """받침에 맞는 조사: pair = '은는' · '이가' · '으로로'."""
    ch = word[-1]
    code = ord(ch) - 0xAC00
    has = 0 <= code <= 11171 and code % 28 != 0
    if pair == "으로로":
        return word + ("으로" if has and code % 28 != 8 else "로")  # ㄹ 받침은 '로'
    return word + (pair[0] if has else pair[1])


def comment_for(d: dict, bn: dict, usual_att: int) -> str:
    """영양사님께 드리는 한 줄 — 그날 조건과 공식과의 차이를 근거로. 숫자는 계산값만.
    AI가 '왜' 그렇게 봤는지는 단정하지 않는다: 조건(지난 기록의 숫자)과 공식과의 차이를 나란히 적는다."""
    why = []
    if d["payday"]:
        why.append(f"월급날이에요(지난 기록에서 월급날은 보통 날보다 출근 100명당 {bn['pay_gap']:.1f}명 적었어요)")
    if d["weekday"] == "금":
        why.append(f"금요일이에요(월–목보다 100명당 {bn['fri_gap']:.1f}명 적었어요)")
    if d["event"] == "전사 교육":
        why.append(f"전사 교육으로 출근예정이 {d['att']}명, 평소({usual_att}명)보다 많아요")
    elif d["event"]:
        why.append(f"{josa(d['event'], '이가')} 있는 날이에요")
    if d["weather"] == "비":
        why.append(f"비 예보가 있어요(비 오는 날은 맑은 날보다 100명당 {bn['rain_gap']:.1f}명 더 오셨어요)")
    if d["menu"] == bn["menu_last"]:
        why.append(f"{josa(d['menu'], '은는')} 100명당 식수가 가장 낮은 메뉴였어요({bn['menu'][d['menu']]:.1f}명)")
    if not why:
        why.append(f"{d['weekday']}요일 · {d['weather']} · {josa(d['menu'], '으로로')} 특별한 조건이 없는 날이에요")

    gap = d["diff"]
    if abs(gap) <= 5:
        vs = f"예보는 공식({d['formula']}인분)과 거의 같아요"
    else:
        vs = f"예보는 공식({d['formula']}인분)보다 {abs(gap)}명 {'적어요' if gap < 0 else '많아요'}"
    return "영양사님, " + ". ".join(why[:2]) + f". {vs}."


# ---------------------------------------------------------------- 그날의 점심(옵션 ⑥) — 전구 + 식판
def ieyo(word: str) -> str:
    code = ord(word[-1]) - 0xAC00
    return word + ("이에요" if 0 <= code <= 11171 and code % 28 else "예요")


# 식단(메인 + 반찬 4 = 5찬, 밥 · 국)은 메인메뉴에 맞춰 AI가 짠 예시 — 기록에 없는 정보다.
# 담당 조리원은 모두 가상 인물. 역할을 나눠 생물(생고기 · 생선)과 비가열 음식이 한 사람 손을 거치지 않게 한다.
STAFF = {
    "main": ("김민서(가상)", "메인 · 생물 손질"),
    "rice_soup": ("박준호(가상)", "밥 · 국"),
    "hot": ("이서연(가상)", "가열 반찬"),
    "cold": ("한도윤(가상)", "비가열 반찬 · 김치"),
}
# (구분, 메뉴, HOT/COLD, 담당 역할)
DAY_PLANS = {
    "제육볶음": {
        "dishes": [("메인", "제육볶음", "HOT", "main"), ("밥", "흑미밥", "HOT", "rice_soup"),
                   ("국", "애호박 된장국", "HOT", "rice_soup"), ("반찬", "쌈채소 · 쌈장", "COLD", "cold"),
                   ("반찬", "계란찜", "HOT", "hot"), ("반찬", "콩나물무침", "COLD", "cold"),
                   ("반찬", "배추김치", "COLD", "cold")],
        "veg": "상추 · 깻잎 · 콩나물 · 애호박 · 대파 · 양파",
        "raw": [("돼지고기 앞다리살", "육류"), ("계란", "난류")],
    },
    "샐러드": {
        "dishes": [("메인", "리코타 샐러드", "COLD", "cold"), ("밥", "귀리밥", "HOT", "rice_soup"),
                   ("국", "두부 미소국", "HOT", "rice_soup"), ("반찬", "닭가슴살 구이", "HOT", "main"),
                   ("반찬", "단호박찜", "HOT", "hot"), ("반찬", "연근조림", "HOT", "hot"),
                   ("반찬", "깍두기", "COLD", "cold")],
        "veg": "양상추 · 어린잎 · 방울토마토 · 단호박 · 연근 · 대파",
        "raw": [("닭가슴살", "가금류")],
    },
    "카레": {
        "dishes": [("메인", "카레", "HOT", "main"), ("밥", "쌀밥", "HOT", "rice_soup"),
                   ("국", "유부 장국", "HOT", "rice_soup"), ("반찬", "양배추 샐러드", "COLD", "cold"),
                   ("반찬", "감자채볶음", "HOT", "hot"), ("반찬", "단무지무침", "COLD", "cold"),
                   ("반찬", "깍두기", "COLD", "cold")],
        "veg": "양배추 · 당근 · 감자 · 양파 · 대파",
        "raw": [("돼지고기 카레용", "육류")],
    },
    "생선구이": {
        "dishes": [("메인", "고등어구이", "HOT", "main"), ("밥", "쌀밥", "HOT", "rice_soup"),
                   ("국", "소고기 미역국", "HOT", "rice_soup"), ("반찬", "시금치나물", "COLD", "cold"),
                   ("반찬", "도토리묵무침", "COLD", "cold"), ("반찬", "감자채볶음", "HOT", "hot"),
                   ("반찬", "배추김치", "COLD", "cold")],
        "veg": "시금치 · 상추 · 오이 · 감자 · 양파 · 불린 미역",
        "raw": [("소고기 양지(국)", "육류"), ("고등어", "어류")],
    },
    "돈가스": {
        "dishes": [("메인", "돈가스", "HOT", "main"), ("밥", "쌀밥", "HOT", "rice_soup"),
                   ("국", "가쓰오 우동국", "HOT", "rice_soup"), ("반찬", "양배추 샐러드", "COLD", "cold"),
                   ("반찬", "마카로니 샐러드", "COLD", "cold"), ("반찬", "단무지", "COLD", "cold"),
                   ("반찬", "깍두기", "COLD", "cold")],
        "veg": "양배추 · 오이 · 당근 · 쪽파",
        "raw": [("돼지고기 등심", "육류"), ("계란(튀김옷)", "난류")],
    },
}
RAW_ORDER = ["육류", "어류", "가금류", "난류"]  # 채소 다음, 위험이 낮은 것부터

# 1인분 영양 추정치(일반 단체급식 레시피 기준 — 실제 레시피 · 분량으로 다시 계산해야 함, 확인 필요)
# 이름: (열량 kcal, 탄수화물 g, 단백질 g, 지방 g, 나트륨 mg, [알레르기 유발 식품])
NUTRI = {
    "흑미밥": (310, 68, 6, 1, 2, []), "쌀밥": (315, 70, 5, 0.6, 2, []), "귀리밥": (305, 64, 8, 2, 2, []),
    "애호박 된장국": (60, 6, 4, 2, 750, ["대두"]), "두부 미소국": (70, 5, 6, 3, 700, ["대두"]),
    "유부 장국": (55, 4, 4, 3, 650, ["대두", "밀"]), "소고기 미역국": (95, 3, 9, 5, 700, ["쇠고기", "대두"]),
    "가쓰오 우동국": (45, 5, 3, 1, 800, ["대두", "밀"]),
    "제육볶음": (330, 14, 20, 21, 720, ["돼지고기", "대두", "밀"]),
    "리코타 샐러드": (210, 10, 9, 15, 250, ["우유", "토마토"]),
    "카레": (330, 34, 12, 16, 880, ["돼지고기", "우유", "밀", "대두"]),
    "고등어구이": (210, 0, 18, 15, 380, ["고등어"]),
    "돈가스": (470, 32, 22, 28, 680, ["돼지고기", "난류", "밀", "우유", "대두", "토마토"]),
    "쌈채소 · 쌈장": (35, 5, 2, 1, 300, ["대두", "밀"]), "계란찜": (80, 1, 7, 5, 250, ["난류"]),
    "콩나물무침": (30, 3, 3, 1.5, 220, ["대두"]), "배추김치": (12, 2, 1, 0.2, 280, ["새우"]),
    "닭가슴살 구이": (140, 2, 25, 3, 300, ["닭고기", "대두"]), "단호박찜": (70, 16, 1.5, 0.2, 5, []),
    "연근조림": (70, 15, 1.5, 0.5, 330, ["대두", "밀"]), "깍두기": (14, 3, 0.5, 0.1, 260, ["새우"]),
    "양배추 샐러드": (55, 4, 1, 4, 90, ["난류", "대두"]), "감자채볶음": (95, 13, 1.5, 4, 200, []),
    "단무지무침": (25, 5, 0.3, 0.5, 400, []), "시금치나물": (30, 3, 2, 1.5, 200, ["대두"]),
    "도토리묵무침": (70, 12, 1.5, 2, 350, ["대두", "밀"]),
    "마카로니 샐러드": (150, 16, 3, 8, 200, ["밀", "난류", "대두"]), "단무지": (10, 2, 0.2, 0, 300, []),
}
# 비교 기준 — 2020 한국인 영양소 섭취기준(성인): 에너지 비율 탄수화물 55–65% · 단백질 7–20% · 지방 15–30%,
# 나트륨 하루 2,300mg(만성질환위험감소섭취량). 현장 적용 전 확인 필요.
AMDR = {"탄수화물": (55, 65), "단백질": (7, 20), "지방": (15, 30)}
SODIUM_DAY = 2300


def nutrition_summary(names: list[str]) -> dict:
    rows = [NUTRI[n] for n in names]
    kcal = sum(r[0] for r in rows)
    c, p, f = (sum(r[i] for r in rows) for i in (1, 2, 3))
    na = sum(r[4] for r in rows)
    e_c, e_p, e_f = c * 4, p * 4, f * 9
    e_sum = e_c + e_p + e_f
    ratio = {"탄수화물": e_c / e_sum * 100, "단백질": e_p / e_sum * 100, "지방": e_f / e_sum * 100}
    checks = []
    for k, v in ratio.items():
        lo, hi = AMDR[k]
        pct = round(v)  # 화면에 보이는 값으로 판정해 '20% 높음' 같은 어긋남을 막는다
        checks.append({"name": k, "pct": pct, "range": f"{lo}–{hi}%",
                       "state": "높음" if pct > hi else ("낮음" if pct < lo else "범위 안")})
    allergens = []
    for r in rows:
        for a in r[5]:
            if a not in allergens:
                allergens.append(a)
    return {"kcal": round(kcal), "carb": round(c), "prot": round(p), "fat": round(f), "sodium": round(na),
            "sodium_pct": round(na / SODIUM_DAY * 100), "ratio": checks, "allergens": allergens}


def cooking_steps(plan: dict) -> list[dict]:
    """조리 순서 — 깨끗한 것에서 더러운 것으로, 비가열은 먼저 끝내 냉장, 가열은 배식에 가깝게."""
    def staff(role):
        return {"who": STAFF[role][0], "role": role}

    dishes = plan["dishes"]
    names = lambda pred: " · ".join(d[1] for d in dishes if pred(d))  # noqa: E731
    raw = sorted(plan["raw"], key=lambda r: RAW_ORDER.index(r[1]))
    steps = [
        {"zone": "전처리", **staff("cold"), "what": f"채소 씻기 · 소독 — {plan['veg']}",
         "why": "생물보다 먼저. 깨끗한 것부터 손질해요."},
        {"zone": "전처리", **staff("main"), "what": "생물 손질 — " + " → ".join(f"{n}({k})" for n, k in raw),
         "why": "채소용과 다른 싱크 · 작업대에서. 칼 · 도마는 재료별로 따로, 끝나면 손 씻고 앞치마 바꾸기."},
        {"zone": "비가열", **staff("cold"), "what": names(lambda d: d[2] == "COLD"),
         "why": "가열 음식보다 먼저 끝내고 바로 덮어서 냉장. 이 담당은 생물을 만지지 않아요."},
        {"zone": "가열", **staff("rice_soup"), "what": names(lambda d: d[0] == "밥") + " 안치기",
         "why": "오래 걸리는 것부터 불에 올려요."},
    ]
    hot_sides = names(lambda d: d[3] == "hot")
    if hot_sides:
        steps.append({"zone": "가열", **staff("hot"), "what": hot_sides, "why": "보온고에 옮겨 따뜻하게 유지."})
    steps.append({"zone": "가열", **staff("rice_soup"), "what": names(lambda d: d[0] == "국"),
                  "why": "배식 시작에 맞춰 끓여 둬요."})
    steps.append({"zone": "가열", **staff("main"), "what": names(lambda d: d[3] == "main"),
                  "why": "배식에 가장 가까운 시간에. 중심온도는 식당 HACCP 기준대로 재고 적어 두기."})
    steps.append({"zone": "배식", "who": "모두", "role": "", "what": "HOT은 보온고에서, COLD는 배식 직전에 냉장고에서",
                  "why": "배식대에서 HOT과 COLD 칸을 떨어뜨려 놓아요."})
    return steps


def build_lunchbox(nw: dict) -> list[dict]:
    """다음 주 예보에서 이미 계산한 숫자만 쓴다(새 예측 없음). 식단 · 조리 순서는 위 DAY_PLANS(예시)."""
    out = []
    for d in nw["days"]:
        plan = DAY_PLANS[d["menu"]]
        main_name = next(x[1] for x in plan["dishes"] if x[0] == "메인")
        out.append({
            "date": d["date"], "label": d["label"], "weekday": d["weekday"], "menu": d["menu"],
            "weather": d["weather"], "event": d["event"], "payday": d["payday"],
            "att": d["att"], "forecast": d["forecast"], "prep": d["prep"],
            "pct": round(d["forecast"] / d["att"] * 100),
            "headline": f"{d['label']}({d['weekday']}) 오늘의 메인은 {ieyo(main_name)}!",
            "dishes": [{"kind": k, "name": n, "temp": t, "who": STAFF[r][0],
                        "kcal": NUTRI[n][0], "carb": NUTRI[n][1], "prot": NUTRI[n][2], "fat": NUTRI[n][3],
                        "sodium": NUTRI[n][4], "allergens": NUTRI[n][5]} for k, n, t, r in plan["dishes"]],
            "nutri": nutrition_summary([x[1] for x in plan["dishes"]]),
            "steps": cooking_steps(plan),
        })
    return out


FACE = """<g class="face"><circle cx="{x1}" cy="{y}" r="3.2" fill="#3B2F2F"/><circle cx="{x2}" cy="{y}" r="3.2" fill="#3B2F2F"/>
<circle cx="{x1h}" cy="{yh}" r="1" fill="#fff"/><circle cx="{x2h}" cy="{yh}" r="1" fill="#fff"/>
<path d="M{mx1} {my} q{mq} 5 {mw} 0" stroke="#3B2F2F" stroke-width="2" fill="none" stroke-linecap="round"/>
<ellipse cx="{c1}" cy="{cy}" rx="5" ry="3" fill="#FF8FA3" opacity=".7"/><ellipse cx="{c2}" cy="{cy}" rx="5" ry="3" fill="#FF8FA3" opacity=".7"/></g>"""


def face(cx: float, cy: float, gap: float = 9) -> str:
    return FACE.format(x1=cx - gap, x2=cx + gap, y=cy, x1h=cx - gap + 1, x2h=cx + gap + 1, yh=cy - 1,
                       mx1=cx - 4, my=cy + 6, mq=4, mw=8, c1=cx - gap - 7, c2=cx + gap + 7, cy=cy + 6)


MAIN_DISH = {
    "돈가스": """<rect x="140" y="36" width="80" height="58" rx="18" fill="#D9963F"/>
<path d="M150 50 l60 0 M148 62 l64 0 M150 74 l60 0" stroke="#B9772A" stroke-width="2" stroke-dasharray="3 5"/>
<path d="M146 44 q10 -8 20 0 t20 0 t20 0 t14 0" stroke="#6B3A1E" stroke-width="5" fill="none" stroke-linecap="round"/>""",
    "카레": """<ellipse cx="180" cy="66" rx="48" ry="32" fill="#E0A526"/>
<ellipse cx="180" cy="62" rx="40" ry="24" fill="#EDB83A"/>
<rect x="150" y="46" width="12" height="12" rx="3" fill="#F07B2C"/><rect x="198" y="72" width="11" height="11" rx="3" fill="#F07B2C"/>
<rect x="196" y="44" width="13" height="12" rx="4" fill="#F6E2A6"/><rect x="152" y="74" width="12" height="11" rx="4" fill="#F6E2A6"/>""",
    "제육볶음": """<path d="M138 70 q8 -30 30 -24 q18 -14 34 4 q22 2 18 26 q-6 20 -40 18 q-40 2 -42 -24z" fill="#D2452E"/>
<path d="M150 58 q10 -6 18 2 M190 52 q10 -4 16 6 M168 84 q12 -4 22 2" stroke="#A8301E" stroke-width="3" fill="none" stroke-linecap="round"/>
<circle cx="160" cy="48" r="3" fill="#7BC24F"/><circle cx="208" cy="80" r="3" fill="#7BC24F"/><circle cx="184" cy="46" r="2.5" fill="#F5F0E6"/>""",
    "생선구이": """<ellipse cx="172" cy="66" rx="40" ry="22" fill="#C9D3DC"/>
<path d="M210 66 l20 -18 l0 36z" fill="#AEB9C4"/>
<path d="M150 56 l8 20 M164 52 l8 26 M178 52 l8 26 M192 56 l6 18" stroke="#8C6A4A" stroke-width="3" stroke-linecap="round"/>
<circle cx="230" cy="44" r="6" fill="#F4E04D"/>""",
    "샐러드": """<circle cx="160" cy="62" r="18" fill="#7BC24F"/><circle cx="196" cy="58" r="20" fill="#5FAF3A"/>
<circle cx="180" cy="78" r="18" fill="#8FD162"/><circle cx="214" cy="78" r="12" fill="#7BC24F"/>
<circle cx="150" cy="80" r="7" fill="#E8483C"/><circle cx="208" cy="44" r="6" fill="#E8483C"/>
<circle cx="172" cy="46" r="2.5" fill="#F4D03F"/><circle cx="196" cy="86" r="2.5" fill="#F4D03F"/><circle cx="224" cy="64" r="2.5" fill="#F4D03F"/>""",
}
DEFAULT_DISH = """<ellipse cx="180" cy="66" rx="46" ry="30" fill="#F2C9A0"/><ellipse cx="180" cy="62" rx="36" ry="20" fill="#F7DAB9"/>"""
FACE_POS = {"생선구이": (166, 64, 8), "샐러드": (184, 68, 9)}


# ---------------------------------------------------------------- HTML
CSS = f"""
:root{{--ink:#1F2937;--muted:#4B5563;--grid:#EEF0F3;--accent:{ACCENT};--warn:{WARN};--line-formula:#9CA3AF;
 --bar-off:{BAR_GRAY};--v-ok:{ACCENT};--v-half:{GRAY};--v-no:{WARN}}}
.legend i.l-actual{{border-color:var(--ink)}} .legend i.l-ai{{border-color:var(--accent)}}
.legend i.l-formula{{border-color:var(--line-formula);border-top-style:dashed}}
.lb-legend i.on{{background:#FFD24D}} .lb-legend i.off{{background:#374151}}
.vs .sub{{margin:0 0 6px;font-size:14px;color:#6B7280}}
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
section+section{{margin-top:48px}}
.judges{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:10px}}
.judge{{background:#fff;border:1px solid #E2E5EA;border-radius:12px;padding:16px 18px}}
.judge.pick{{border:2px solid {ACCENT}}}
.judge .name{{font-size:15px;font-weight:700;display:flex;justify-content:space-between;gap:8px;align-items:center}}
.judge .big{{font-size:30px;font-weight:700;line-height:1.2;margin-top:4px;font-variant-numeric:tabular-nums}}
.judge .big small{{font-size:15px;font-weight:500;color:#4B5563;margin-left:4px}}
.motto{{margin:4px 0 2px;font-size:16px;font-weight:700}}
.fixed{{margin:0 0 20px;font-size:14px;color:#6B7280}}
.chartbox{{background:#fff;border:1px solid #E2E5EA;border-radius:12px;padding:16px 18px;margin-bottom:16px}}
.chartbox h3,.vs h3{{margin:0 0 8px;font-size:17px}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;color:#374151;margin-bottom:8px}}
.legend i{{display:inline-block;width:18px;height:0;border-top:3px solid;vertical-align:middle;margin-right:6px}}
.line-chart{{position:relative;height:300px}}
.events{{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:8px}}
.events li{{font-size:15px;background:#F4F5F7;border-radius:8px;padding:8px 12px}}
.events b{{color:{WARN}}}
.vs-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}
.vs{{background:#fff;border:1px solid #E2E5EA;border-radius:12px;padding:16px 18px;min-width:0}}
.vs .row{{display:flex;justify-content:space-between;align-items:baseline;gap:8px;padding:8px 0;border-top:1px solid #EEF0F3}}
.vs .row:first-of-type{{border-top:0}}
.vs .who{{font-size:14px;color:#4B5563}}
.vs .val{{text-align:right;font-variant-numeric:tabular-nums}}
.vs .val b{{font-size:22px}}
.vs .val span{{display:block;font-size:14px;color:#6B7280}}
.vs .row.ai .who{{color:{ACCENT};font-weight:700}}
.week{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}}
.day{{background:#fff;border:1px solid #E2E5EA;border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:6px;min-width:0}}
.day.high{{border:2px solid {ACCENT}}}
.day.low{{border:2px solid #4B5563}}
.day .when{{display:flex;justify-content:space-between;align-items:baseline;gap:6px}}
.day .when b{{font-size:20px}}
.day .when span{{font-size:15px;color:#4B5563}}
.day .tag{{align-self:flex-start;font-size:14px;font-weight:700;padding:1px 10px;border-radius:999px;color:#fff;background:{ACCENT}}}
.day.low .tag{{background:#4B5563}}
.day .people{{font-size:40px;font-weight:700;line-height:1.1;letter-spacing:-0.02em;font-variant-numeric:tabular-nums}}
.day .people small{{font-size:18px;font-weight:500;margin-left:2px}}
.day .prep{{font-size:17px;font-weight:700;color:{ACCENT}}}
.day .formula{{font-size:14px;color:#6B7280}}
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}}
.chip{{font-size:14px;padding:1px 10px;border-radius:999px;border:1px solid #CBD5E1;background:#F8FAFC;color:#374151}}
.chip.warn{{border-color:{WARN};color:{WARN};background:#fff}}
.day .comment{{margin:4px 0 0;font-size:14px;line-height:1.55;color:#374151;border-top:1px solid #EEF0F3;padding-top:8px}}
.lb-days{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}}
.lb-days button{{font:inherit;font-size:15px;font-weight:500;padding:8px 14px;border-radius:999px;border:1px solid #CBD5E1;
 background:#fff;color:#374151;cursor:pointer;min-height:44px}}
.lb-days button[aria-pressed="true"]{{background:{ACCENT};border-color:{ACCENT};color:#fff;font-weight:700}}
.lb-days button:focus-visible{{outline:3px solid {ACCENT};outline-offset:2px}}
.lb{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:16px;align-items:start}}
.lb-panel{{background:#fff;border:1px solid #E2E5EA;border-radius:16px;padding:18px;min-width:0}}
.lb-head{{font-size:20px;font-weight:700;margin:0 0 4px}}
.lb-sub{{font-size:14px;color:#6B7280;margin:0 0 12px}}
.menu-list{{list-style:none;margin:0;padding:0}}
.menu-list li{{display:grid;grid-template-columns:3em minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:9px 0;border-top:1px solid #EEF0F3}}
.menu-list li:first-child{{border-top:0}}
.menu-list .k{{font-size:14px;color:#6B7280}}
.menu-list .n{{font-size:16px;font-weight:500;min-width:0}}
.menu-list li.main .n{{font-weight:700;color:{ACCENT}}}
.menu-list .t{{font-size:14px;font-weight:700;padding:1px 9px;border-radius:6px;border:1.5px solid;letter-spacing:.04em;justify-self:end}}
.menu-list .t.hot{{color:{WARN};border-color:{WARN}}}
.menu-list .t.cold{{color:{ACCENT};border-color:{ACCENT}}}
.menu-list .w{{grid-column:2/4;font-size:14px;color:#4B5563}}
.steps{{background:#fff;border:1px solid #E2E5EA;border-radius:16px;padding:18px;margin-top:16px}}
.steps h3{{margin:0 0 4px;font-size:18px}}
.steps .rule{{margin:0 0 12px;font-size:14px;color:#4B5563}}
.steps ol{{list-style:none;margin:0;padding:0;display:grid;gap:10px;counter-reset:s}}
.steps li{{counter-increment:s;display:grid;grid-template-columns:2.2em minmax(0,1fr);gap:2px 10px;padding:10px 12px;background:#F7F8FA;border-radius:10px}}
.steps li::before{{content:counter(s);grid-row:1/3;width:2em;height:2em;border-radius:50%;background:#1F2937;color:#fff;display:grid;place-items:center;font-weight:700;font-size:14px}}
.steps .head{{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;font-size:15px}}
.steps .zone{{font-size:14px;font-weight:700;padding:0 8px;border-radius:6px;background:#E5E7EB;color:#374151}}
.steps .zone.z-cold{{background:#E6F2F1;color:{ACCENT}}}
.steps .zone.z-hot{{background:#FBEDE6;color:{WARN}}}
.steps .who{{font-weight:700}}
.steps .what{{font-weight:500}}
.steps .why{{font-size:14px;color:#4B5563}}
.lb-staff{{display:flex;flex-wrap:wrap;gap:6px 14px;margin:12px 0 0;padding:0;list-style:none;font-size:14px;color:#4B5563}}
.menu-list .nu{{grid-column:2/4;font-size:14px;color:#374151;font-variant-numeric:tabular-nums}}
.al{{grid-column:2/4;display:flex;flex-wrap:wrap;gap:4px}}
.alg{{font-size:14px;padding:0 8px;border-radius:6px;border:1px solid #CBD5E1;color:#374151;background:#F8FAFC}}
.nutri{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:0 0 12px}}
.nt{{background:#F7F8FA;border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}}
.nt.wide{{grid-column:1/-1}}
.nt .nl{{font-size:14px;color:#6B7280}}
.nt .nb{{font-size:22px;font-variant-numeric:tabular-nums}}
.nt .ns{{font-size:14px;color:#4B5563}}
.nt.flag .nb{{color:{WARN}}}
.ratio{{display:flex;flex-wrap:wrap;gap:6px}}
.rp{{font-size:14px;padding:1px 8px;border-radius:6px;background:#E6F2F1;color:{ACCENT}}}
.rp.flag{{background:#FBEDE6;color:{WARN}}}
.lb-count{{font-size:44px;font-weight:700;line-height:1.1;font-variant-numeric:tabular-nums;letter-spacing:-0.02em}}
.lb-count small{{font-size:18px;font-weight:500;color:#4B5563;margin-left:4px}}
.lb-meta{{font-size:15px;color:#374151;margin:2px 0 12px}}
.bulbs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(11px,1fr));gap:4px;padding:12px;background:#1F2937;border-radius:12px}}
.bulb{{aspect-ratio:1;border-radius:50%;background:#374151;transition:background .25s ease, box-shadow .25s ease}}
.bulb.on{{background:#FFD24D;box-shadow:0 0 6px 1px rgba(255,210,77,.75)}}
.lb-legend{{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;color:#4B5563;margin-top:10px}}
.lb-legend i{{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px}}
.lb-note{{font-size:14px;color:#6B7280;margin:10px 0 0}}
@media (prefers-reduced-motion:reduce){{ .bulb{{transition:none}} }}
@media (max-width:760px){{ .lb{{grid-template-columns:1fr}} }}
@media (max-width:1000px){{ .week{{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}} }}
@media (max-width:760px){{ .vs-grid{{grid-template-columns:1fr}} }}
@media (max-width:480px){{ .week{{grid-template-columns:1fr}} .day .people{{font-size:36px}} }}
@media (max-width:480px){{
 .wrap{{padding:20px 14px 48px}} header h1{{font-size:26px}}
 .grid{{grid-template-columns:1fr}} .pair b{{font-size:22px}}
 .judges{{grid-template-columns:1fr}} .line-chart{{height:260px}}
}}
"""

CSS_SHARE = """
/* 주방 '패스' 보드: 스테인리스 바탕 위에 오늘 주문서(그날의 점심)를 맨 앞에 걸고, 아래로 주간 예보 · 성적표 · 감 검증. 큰 숫자는 간판체. */
:root{
  --bg:#ECF0EF; --surface:#FFFFFF; --sunken:#F4F7F6; --ink:#14201E; --muted:#56655F; --line:#D3DCD9; --grid:#E6ECEA;
  --accent:#0B7A6C; --accent-soft:#DDF0EC; --on-accent:#FFFFFF;
  --hot:#C8531C; --hot-soft:#FBE8DD; --cold:#2C74B3; --cold-soft:#E1EDF8;
  --warn:#C8531C; --line-formula:#8E9C98; --bar-off:#C9D3D0; --v-ok:#0B7A6C; --v-half:#7B8783; --v-no:#C8531C;
  --board:#16211F; --bulb-off:#2B3836; --bulb-on:#FFC93C;
  --display:'Do Hyeon','IBM Plex Sans KR',system-ui,sans-serif;
  --body:'IBM Plex Sans KR','Apple SD Gothic Neo','Malgun Gothic',system-ui,sans-serif;
}
@media (prefers-color-scheme: dark){ :root:not([data-theme="light"]){
  --bg:#0E1514; --surface:#16201E; --sunken:#1C2826; --ink:#E4ECEA; --muted:#9CAEA9; --line:#2A3835; --grid:#24312F;
  --accent:#35BFA9; --accent-soft:#163B35; --on-accent:#08201C;
  --hot:#FF8B52; --hot-soft:#3A2418; --cold:#6DB2EC; --cold-soft:#17293A;
  --warn:#FF8B52; --line-formula:#7F8F8B; --bar-off:#33433F; --v-ok:#35BFA9; --v-half:#8A9894; --v-no:#FF8B52;
  --board:#0A100F; --bulb-off:#22302D; --bulb-on:#FFC93C; color-scheme:dark } }
:root[data-theme="dark"]{
  --bg:#0E1514; --surface:#16201E; --sunken:#1C2826; --ink:#E4ECEA; --muted:#9CAEA9; --line:#2A3835; --grid:#24312F;
  --accent:#35BFA9; --accent-soft:#163B35; --on-accent:#08201C;
  --hot:#FF8B52; --hot-soft:#3A2418; --cold:#6DB2EC; --cold-soft:#17293A;
  --warn:#FF8B52; --line-formula:#7F8F8B; --bar-off:#33433F; --v-ok:#35BFA9; --v-half:#8A9894; --v-no:#FF8B52;
  --board:#0A100F; --bulb-off:#22302D; --bulb-on:#FFC93C; color-scheme:dark }
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font-family:var(--body);font-size:16px;line-height:1.65;word-break:keep-all;overflow-wrap:break-word}
.wrap{max-width:1120px;margin:0 auto;padding-block:28px 72px;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
h1,h2,h3{text-wrap:balance}
b,.num-t{font-variant-numeric:tabular-nums}

/* 머리 */
header{display:grid;gap:14px;padding-bottom:22px;margin-bottom:28px;border-bottom:2px solid var(--ink)}
header .eyebrow{margin:0;font-size:14px;font-weight:500;color:var(--muted);letter-spacing:.06em}
header h1{margin:0;font-family:var(--display);font-weight:400;font-size:clamp(40px,7vw,68px);line-height:1;letter-spacing:-.01em}
header p{margin:0;color:var(--muted);font-size:15px}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}
.toc a{display:inline-flex;align-items:center;min-height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line);
  background:var(--surface);color:var(--ink);text-decoration:none;font-size:15px;font-weight:500}
.toc a:hover{border-color:var(--accent);color:var(--accent)}
.toc a:focus-visible,button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}

/* 구역 */
section{scroll-margin-top:16px}
section+section{margin-top:64px}
section h2{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 6px;font-family:var(--display);font-weight:400;font-size:clamp(28px,4vw,38px);line-height:1.15}
section .lead{margin:0 0 20px;color:var(--muted);font-size:15px;max-width:68ch}
.unit{font-size:14px;color:var(--muted);margin:0 0 20px;max-width:68ch}
.note{margin:6px 0 0;font-size:14px;color:var(--muted)}

/* 그날의 점심 — 맨 앞 주문서 */
#lunchbox{background:var(--surface);border:1px solid var(--line);border-radius:22px;padding:clamp(18px,3vw,30px);
  box-shadow:0 1px 0 var(--line),0 18px 40px -30px rgba(10,30,26,.35)}
.lb-days{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:20px}
.lb-days button{font:inherit;font-size:15px;font-weight:500;min-height:44px;padding:0 16px;border-radius:12px;border:1px solid var(--line);
  background:var(--sunken);color:var(--ink);cursor:pointer}
.lb-days button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--surface);font-weight:700}
.lb{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);gap:20px;align-items:start}
.lb-panel{min-width:0}
.lb-head{font-family:var(--display);font-size:clamp(24px,3vw,30px);line-height:1.2;margin:0 0 4px}
.lb-sub{font-size:14px;color:var(--muted);margin:0 0 10px}
.menu-list{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}
.menu-list li{display:grid;grid-template-columns:3.2em minmax(0,1fr) auto;gap:2px 12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.menu-list .k{font-size:14px;color:var(--muted)}
.menu-list .n{font-size:17px;font-weight:500;min-width:0}
.menu-list li.main .n{font-weight:700;font-size:19px}
.menu-list .t{font-size:14px;font-weight:700;padding:2px 10px;border-radius:8px;letter-spacing:.06em;justify-self:end}
.menu-list .t.hot{color:var(--hot);background:var(--hot-soft)}
.menu-list .t.cold{color:var(--cold);background:var(--cold-soft)}
.menu-list .w{grid-column:2/4;font-size:14px;color:var(--muted)}
.lb-staff{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 14px;margin:14px 0 0;padding:0;list-style:none;font-size:14px;color:var(--muted)}
.lb-note{font-size:14px;color:var(--muted);margin:12px 0 0}
.menu-list .nu{grid-column:2/4;font-size:14px;color:var(--ink);opacity:.85;font-variant-numeric:tabular-nums}
.al{grid-column:2/4;display:flex;flex-wrap:wrap;gap:4px;margin-top:2px}
.alg{font-size:14px;padding:0 8px;border-radius:6px;border:1px solid var(--line);color:var(--muted);background:var(--sunken)}
.nutri{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:4px 0 14px}
.nt{background:var(--sunken);border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;gap:2px;min-width:0}
.nt.wide{grid-column:1/-1}
.nt .nl{font-size:14px;color:var(--muted)}
.nt .nb{font-family:var(--display);font-weight:400;font-size:30px;line-height:1.1;font-variant-numeric:tabular-nums}
.nt .ns{font-size:14px;color:var(--muted)}
.nt.flag .nb{color:var(--hot)}
.ratio{display:flex;flex-wrap:wrap;gap:6px;margin-top:2px}
.rp{font-size:14px;font-weight:500;padding:1px 9px;border-radius:7px;background:var(--accent-soft);color:var(--accent)}
.rp.flag{background:var(--hot-soft);color:var(--hot)}
.lb-panel.board{background:var(--board);border-radius:18px;padding:20px;color:#EAF2F0}
.lb-count{font-family:var(--display);font-size:clamp(56px,9vw,88px);line-height:1;font-variant-numeric:tabular-nums}
.lb-count small{font-family:var(--body);font-size:17px;font-weight:500;color:#B9C8C4;margin-left:8px}
.lb-meta{font-size:15px;color:#B9C8C4;margin:8px 0 14px}
.bulbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(10px,1fr));gap:4px}
.bulb{aspect-ratio:1;max-width:100%;border-radius:50%;background:var(--bulb-off);transition:background .25s ease,box-shadow .25s ease}
.bulb.on{background:var(--bulb-on);box-shadow:0 0 7px 1px rgba(255,201,60,.7)}
.lb-legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;color:#B9C8C4;margin-top:14px}
.lb-legend i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:0}
.lb-legend i.on{background:var(--bulb-on)} .lb-legend i.off{background:#4A5A57}
.steps{margin-top:24px;padding-top:22px;border-top:2px dashed var(--line)}
.steps h3{margin:0 0 4px;font-family:var(--display);font-weight:400;font-size:26px}
.steps .rule{margin:0 0 14px;font-size:14px;color:var(--muted);max-width:76ch}
.steps ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;counter-reset:s}
.steps li{counter-increment:s;display:grid;grid-template-columns:2.2em minmax(0,1fr);gap:2px 12px;padding:12px 14px;background:var(--sunken);border-radius:12px;min-width:0}
.steps li::before{content:counter(s);grid-row:1/3;width:2em;height:2em;border-radius:50%;background:var(--ink);color:var(--surface);
  display:grid;place-items:center;font-family:var(--display);font-size:17px}
.steps .head{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;font-size:15px}
.steps .zone{font-size:14px;font-weight:700;padding:0 8px;border-radius:6px;background:var(--line);color:var(--ink)}
.steps .zone.z-cold{background:var(--cold-soft);color:var(--cold)}
.steps .zone.z-hot{background:var(--hot-soft);color:var(--hot)}
.steps .who{font-weight:700}
.steps .what{font-weight:500;flex-basis:100%}
.steps .why{font-size:14px;color:var(--muted)}

/* 다음 주 예보 */
.week{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
.day{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:6px;min-width:0}
.day.high{border:2px solid var(--accent)}
.day.low{border:2px solid var(--muted)}
.day .when{display:flex;justify-content:space-between;align-items:baseline;gap:6px}
.day .when b{font-family:var(--display);font-weight:400;font-size:24px}
.day .when span{font-size:14px;color:var(--muted)}
.day .tag{align-self:flex-start;font-size:14px;font-weight:700;padding:1px 10px;border-radius:999px;color:var(--on-accent);background:var(--accent)}
.day.low .tag{background:var(--muted);color:var(--surface)}
.day .people{font-family:var(--display);font-size:46px;line-height:1;font-variant-numeric:tabular-nums}
.day .people small{font-family:var(--body);font-size:16px;margin-left:2px;color:var(--muted)}
.day .prep{font-size:16px;font-weight:700;color:var(--accent)}
.day .formula{font-size:14px;color:var(--muted)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}
.chip{font-size:14px;padding:1px 10px;border-radius:999px;border:1px solid var(--line);background:var(--sunken);color:var(--ink)}
.chip.warn{border-color:var(--warn);color:var(--warn);background:transparent}
.day .comment{margin:4px 0 0;font-size:14px;line-height:1.6;color:var(--muted);border-top:1px solid var(--line);padding-top:8px}

/* 예보 성적표 */
.judges{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:10px}
.judge{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.judge.pick{border:2px solid var(--accent)}
.judge .name{font-size:15px;font-weight:700;display:flex;justify-content:space-between;gap:8px;align-items:center}
.judge .big{font-family:var(--display);font-size:44px;line-height:1.1;margin-top:4px;font-variant-numeric:tabular-nums}
.judge .big small{font-family:var(--body);font-size:15px;color:var(--muted);margin-left:6px}
.motto{margin:8px 0 2px;font-size:17px;font-weight:700}
.fixed{margin:0 0 20px;font-size:14px;color:var(--muted)}
.chartbox{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:14px}
.chartbox h3,.vs h3{margin:0 0 8px;font-size:17px}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;color:var(--muted);margin-bottom:8px}
.legend i{display:inline-block;width:18px;height:0;border-top:3px solid;vertical-align:middle;margin-right:6px}
.legend i.l-actual{border-color:var(--ink)} .legend i.l-ai{border-color:var(--accent)}
.legend i.l-formula{border-color:var(--line-formula);border-top-style:dashed}
.line-chart{position:relative;height:300px}
.events{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:8px}
.events li{font-size:15px;background:var(--sunken);border-radius:10px;padding:8px 12px}
.events b{color:var(--warn)}
.vs-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.vs{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px 18px;min-width:0}
.vs .sub{margin:0 0 6px;font-size:14px;color:var(--muted)}
.vs .row{display:flex;justify-content:space-between;align-items:baseline;gap:8px;padding:8px 0;border-top:1px solid var(--line)}
.vs .row:first-of-type{border-top:0}
.vs .who{font-size:14px;color:var(--muted)}
.vs .val{text-align:right;font-variant-numeric:tabular-nums}
.vs .val b{font-family:var(--display);font-weight:400;font-size:28px}
.vs .val span{display:block;font-size:14px;color:var(--muted)}
.vs .row.ai .who{color:var(--accent);font-weight:700}

/* 감 검증 */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:20px;min-width:0}
.card.wide{grid-column:1/-1}
.card.extra{border-style:dashed}
.card-top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.num{font-size:14px;color:var(--muted);font-weight:500}
.badge{flex:none;display:inline-block;padding:2px 12px;border-radius:999px;font-size:14px;font-weight:700;color:var(--on-accent)}
.badge.ok{background:var(--v-ok)} .badge.half{background:var(--v-half);color:var(--surface)} .badge.no{background:var(--v-no);color:var(--surface)}
.badge.extra{background:transparent;color:var(--ink);border:1px solid var(--muted)}
.quote{margin:6px 0 14px;font-size:17px;font-weight:500}
.pair{display:flex;gap:12px;margin-bottom:10px}
.pair div{flex:1;background:var(--sunken);border-radius:10px;padding:10px 12px;min-width:0}
.pair b{display:block;font-family:var(--display);font-weight:400;font-size:32px;line-height:1.15}
.pair span{font-size:14px;color:var(--muted)}
.chart{position:relative;height:110px;margin:6px 0 10px}
.chart.menu{height:340px}
.reading{margin:0;font-size:15px}

@media (prefers-reduced-motion:reduce){ .bulb{transition:none} }
@media (max-width:1000px){ .week{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))} }
@media (max-width:820px){ .lb{grid-template-columns:1fr} .vs-grid{grid-template-columns:1fr} }
@media (max-width:520px){
  .week,.grid,.judges{grid-template-columns:1fr} .lb-staff{grid-template-columns:1fr}
  .steps ol{grid-template-columns:1fr} .line-chart{height:260px} .pair b{font-size:26px}
}
"""

JS = f"""
const DATA = JSON.parse(document.getElementById('page-data').textContent);
const V = (n)=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const FONT = getComputedStyle(document.body).fontFamily;
Chart.defaults.font.family = FONT;
Chart.defaults.font.size = 14;
Chart.defaults.color = V('--muted');
const COLORS = {{'맞음':V('--v-ok'),'반만':V('--v-half'),'틀림':V('--v-no'),'메모에 없던 규칙':V('--accent')}};
const valueLabels = {{
  id:'valueLabels',
  afterDatasetsDraw(chart){{
    const {{ctx}} = chart; const ds = chart.data.datasets[0];
    chart.getDatasetMeta(0).data.forEach((bar,i)=>{{
      ctx.save(); ctx.fillStyle=V('--ink'); ctx.font='500 14px '+FONT;
      ctx.textBaseline='middle'; ctx.fillText(ds.data[i].toFixed(1), bar.x+6, bar.y); ctx.restore();
    }});
  }}
}};
(function(){{
  const LB = DATA.lunchbox; if(!LB) return;
  const $ = (id)=>document.getElementById(id);
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let timers = [];
  function show(i){{
    timers.forEach(clearTimeout); timers = [];
    const d = LB[i];
    document.querySelectorAll('.lb-days button').forEach(b=>b.setAttribute('aria-pressed', String(+b.dataset.i===i)));
    $('lb-head').textContent = d.headline;
    const tags = [d.weather, d.event, d.payday ? '월급날' : ''].filter(Boolean).join(' · ');
    $('lb-sub').textContent = tags;
    const el = (tag, cls, text)=>{{ const e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }};
    const ml = $('lb-menu'); ml.textContent='';
    d.dishes.forEach(x=>{{
      const li = el('li', x.kind==='메인' ? 'main' : '');
      li.append(el('span','k',x.kind), el('span','n',x.name), el('span','t '+x.temp.toLowerCase(),x.temp), el('span','w','담당 '+x.who));
      const fmt = (v)=> Number.isInteger(v) ? v : v.toFixed(1);
      li.append(el('span','nu',`${{x.kcal}}kcal · 탄 ${{fmt(x.carb)}}g · 단 ${{fmt(x.prot)}}g · 지 ${{fmt(x.fat)}}g · 나트륨 ${{x.sodium.toLocaleString()}}mg`));
      if(x.allergens.length){{ const al = el('span','al'); x.allergens.forEach(a=>al.appendChild(el('span','alg',a))); li.appendChild(al); }}
      ml.appendChild(li);
    }});
    const N = d.nutri, nbox = $('lb-nutri'); nbox.textContent='';
    const tile = (label, big, sub, cls)=>{{ const t=el('div','nt'+(cls?' '+cls:'')); t.append(el('span','nl',label), el('b','nb',big)); if(sub) t.appendChild(el('span','ns',sub)); nbox.appendChild(t); }};
    tile('열량', `${{N.kcal.toLocaleString()}}kcal`, `탄 ${{N.carb}}g · 단 ${{N.prot}}g · 지 ${{N.fat}}g`);
    tile('나트륨', `${{N.sodium.toLocaleString()}}mg`, `하루 기준 2,300mg의 ${{N.sodium_pct}}%`, N.sodium_pct>50?'flag':'');
    const rt = el('div','nt wide'); rt.appendChild(el('span','nl','탄 · 단 · 지 에너지 비율(성인 기준 범위)'));
    const rr = el('div','ratio'); N.ratio.forEach(r=>{{ const s=el('span','rp'+(r.state==='범위 안'?'':' flag')); s.textContent=`${{r.name}} ${{r.pct}}% (${{r.range}}) ${{r.state}}`; rr.appendChild(s); }});
    rt.appendChild(rr); nbox.appendChild(rt);
    const at = el('div','nt wide'); at.appendChild(el('span','nl','알레르기 유발 식품'));
    const al = el('div','al'); (N.allergens.length?N.allergens:['없음']).forEach(a=>al.appendChild(el('span','alg',a))); at.appendChild(al); nbox.appendChild(at);
    const ol = $('lb-steps'); ol.textContent='';
    d.steps.forEach(s=>{{
      const li = el('li'); const head = el('div','head');
      const z = s.zone==='비가열' ? 'z-cold' : s.zone==='가열' ? 'z-hot' : '';
      head.append(el('span','zone '+z,s.zone), el('span','who',s.who), el('span','what',s.what));
      li.append(head, el('div','why',s.why)); ol.appendChild(li);
    }});
    $('lb-meta').textContent = `출근 예정 ${{d.att}}명 중 ${{d.forecast}}명(약 ${{d.pct}}%) · 준비 ${{d.prep}}인분`;
    const box = $('lb-bulbs'); box.innerHTML = '';
    const frag = document.createDocumentFragment(); const bulbs = [];
    for(let k=0;k<d.att;k++){{ const s=document.createElement('span'); s.className='bulb'; frag.appendChild(s); bulbs.push(s); }}
    box.appendChild(frag);
    const count = $('lb-count');
    if(reduce){{ bulbs.slice(0,d.forecast).forEach(b=>b.classList.add('on')); count.textContent=d.forecast; return; }}
    const total = 1600, steps = 40, per = Math.ceil(d.forecast/steps);
    for(let s=0;s<steps;s++){{
      timers.push(setTimeout(()=>{{
        const end = Math.min(d.forecast, (s+1)*per);
        for(let k=s*per;k<end;k++) bulbs[k].classList.add('on');
        count.textContent = end;
      }}, 120 + s*total/steps));
    }}
  }}
  document.querySelectorAll('.lb-days button').forEach(b=>b.addEventListener('click',()=>show(+b.dataset.i)));
  show(0);
}})();
(function(){{
  const S = DATA.score; const el = document.getElementById('chart-score'); if(!S||!el) return;
  const marker = {{
    id:'marker',
    afterDraw(chart){{
      const {{ctx, chartArea:a, scales:{{x}}}} = chart;
      S.days.forEach((d,i)=>{{
        if(!d.mark) return;
        const px = x.getPixelForValue(i);
        ctx.save(); ctx.strokeStyle=V('--warn'); ctx.setLineDash([4,4]); ctx.lineWidth=1.5;
        ctx.beginPath(); ctx.moveTo(px,a.top); ctx.lineTo(px,a.bottom); ctx.stroke();
        ctx.setLineDash([]); ctx.fillStyle=V('--warn'); ctx.font='700 14px '+FONT;
        ctx.textAlign = px > (a.left+a.right)/2 ? 'right' : 'left';
        ctx.fillText(d.label, px + (ctx.textAlign==='right' ? -6 : 6), a.top+14); ctx.restore();
      }});
    }}
  }};
  new Chart(el, {{
    type:'line',
    data:{{labels:S.days.map(d=>d.label), datasets:[
      {{label:'실제', data:S.days.map(d=>d.actual), borderColor:V('--ink'), backgroundColor:V('--ink'), borderWidth:2.5, pointRadius:3}},
      {{label:'우리 예보관', data:S.days.map(d=>d.ai), borderColor:V('--accent'), backgroundColor:V('--accent'), borderWidth:2.5, pointRadius:3}},
      {{label:'영양사님 공식', data:S.days.map(d=>d.formula), borderColor:V('--line-formula'), backgroundColor:V('--line-formula'), borderWidth:2, borderDash:[6,4], pointRadius:2}}
    ]}},
    options:{{maintainAspectRatio:false, animation:false, interaction:{{mode:'index',intersect:false}},
      plugins:{{legend:{{display:false}}, tooltip:{{callbacks:{{
        title:(it)=>{{const d=S.days[it[0].dataIndex]; return `${{d.label}}(${{d.weekday}}) ${{d.menu}}`;}},
        label:(c)=>`${{c.dataset.label}} ${{c.raw}}명`}}}}}},
      scales:{{y:{{title:{{display:true,text:'명'}}, grid:{{color:V('--grid')}}}},
              x:{{grid:{{display:false}}, ticks:{{autoSkip:true, maxRotation:0}}}}}}}},
    plugins:[marker]
  }});
}})();
DATA.beliefs.forEach(card=>{{
  const el = document.getElementById('chart-'+card.id); if(!el) return;
  const main = COLORS[card.verdict];
  const colors = card.kind==='menu'
    ? card.groups.map(g=> g.label===card.highlight ? main : V('--bar-off'))
    : card.groups.map((g,i)=> i===0 ? main : V('--bar-off'));
  new Chart(el, {{
    type:'bar',
    data:{{labels:card.groups.map(g=>g.label),
          datasets:[{{data:card.groups.map(g=>g.value),backgroundColor:colors,borderRadius:4,barThickness:card.kind==='menu'?18:24}}]}},
    options:{{indexAxis:'y',maintainAspectRatio:false,animation:false,
      layout:{{padding:{{right:44}}}},
      plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:(c)=>`100명당 ${{c.raw.toFixed(1)}}명 · ${{card.groups[c.dataIndex].n}}일`}}}}}},
      scales:{{x:{{beginAtZero:true,max:100,grid:{{color:V('--grid')}},ticks:{{stepSize:25}}}},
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


def section_next(nw: dict) -> str:
    e = html.escape
    cards = []
    for d in nw["days"]:
        cls = "day" + (" high" if d["date"] == nw["high"] else "") + (" low" if d["date"] == nw["low"] else "")
        chips = [f'<span class="chip">{e(d["weather"])} · {d["temp"]:g}도</span>',
                 f'<span class="chip">{e(d["menu"])}</span>']
        if d["event"]:
            chips.append(f'<span class="chip">{e(d["event"])}</span>')
        if d["payday"]:
            chips.append('<span class="chip warn">월급날</span>')
        tag = f'<span class="tag">{e(d["tag"])}</span>' if d["tag"] else ""
        cards.append(f"""<article class="{cls}">
<div class="when"><b>{d["label"]}</b><span>{d["weekday"]}요일</span></div>
{tag}
<div class="people">{d["forecast"]}<small>명</small></div>
<div class="prep">준비 {d["prep"]}인분</div>
<div class="formula">영양사님 공식이면 {d["formula"]}인분</div>
<div class="chips">{"".join(chips)}</div>
<p class="comment">{e(d["comment"])}</p>
</article>""")
    first, last = nw["days"][0]["date"], nw["days"][-1]["date"]
    return f"""<section id="next">
<h2>다음 주 예보</h2>
<p class="lead">{first} – {last}. 시험에서 이긴 우리 예보관({e(nw["chosen"])})에게 물었습니다.
준비 인분 = 예보 + {BUFFER}인분. 준비량은 영양사님이 정합니다.</p>
<div class="week">
{chr(10).join(cards)}
</div>
</section>"""


def section_lunchbox(lb: list[dict]) -> str:
    e = html.escape
    btns = "".join(
        f'<button type="button" data-i="{i}" aria-pressed="{"true" if i == 0 else "false"}">'
        f'{d["label"]}({d["weekday"]}) {e(d["menu"])}</button>' for i, d in enumerate(lb))
    return f"""<section id="lunchbox">
<h2>그날의 점심</h2>
<p class="lead">날짜를 눌러 보세요. 그날 식단과 담당, 조리 순서가 나오고, 출근 예정 인원만큼 깔린 전구 중 오실 것 같은 인원만큼 불이 켜져요.</p>
<div class="lb-days" role="group" aria-label="날짜 고르기">{btns}</div>
<div class="lb">
<div class="lb-panel">
<p class="lb-head" id="lb-head"></p>
<p class="lb-sub" id="lb-sub"></p>
<div class="nutri" id="lb-nutri" aria-label="이날 한 끼 영양"></div>
<ul class="menu-list" id="lb-menu"></ul>
<ul class="lb-staff">{"".join(f"<li>{e(n)} · {e(r)}</li>" for n, r in STAFF.values())}</ul>
<p class="lb-note">메인메뉴는 식당 계획표 그대로예요. 밥 · 국 · 반찬 4가지(5찬)는 메인에 맞춰 짜 본 예시이고, 조리원 이름은 모두 가상이에요.
영양 수치는 일반 단체급식 레시피 1인분 기준 추정치라 실제 레시피 · 분량으로 다시 계산해야 해요. 합계와 비율은 그 추정치로 계산했고,
비교 기준은 2020 한국인 영양소 섭취기준(성인)이에요(확인 필요).</p>
</div>
<div class="lb-panel board">
<div class="lb-count" aria-live="polite"><span id="lb-count">0</span><small>명 오실 것 같아요</small></div>
<p class="lb-meta" id="lb-meta"></p>
<div class="bulbs" id="lb-bulbs" aria-hidden="true"></div>
<div class="lb-legend"><span><i class="on"></i>켜진 전구 = 예보 식수 1명</span>
<span><i class="off"></i>꺼진 전구 = 출근하지만 밖에서 드실 분 1명</span></div>
</div>
</div>
<div class="steps">
<h3>조리 순서 — 동선이 섞이지 않게</h3>
<p class="rule">한 방향으로만 움직여요: 전처리 → 비가열 → 가열 → 배식. 깨끗한 것(채소)에서 위험한 것(생고기 · 생선) 순서로 손질하고,
비가열 담당은 생물을 만지지 않아요. 생물 담당은 손질이 끝나면 손 씻고 앞치마를 바꾼 뒤 가열 구역으로 가요.</p>
<ol id="lb-steps"></ol>
</div>
</section>"""


def section_score(s: dict) -> str:
    e = html.escape
    sm = s["summary"]
    judges = []
    for name in (s["chosen"], s["other"]):
        pick = name == s["chosen"]
        tag = '<span class="badge ok">우리 예보관</span>' if pick else ""
        judges.append(f'<div class="judge{" pick" if pick else ""}"><div class="name">{e(name)}{tag}</div>'
                      f'<div class="big">{s["mae"][name]:.1f}<small>인분 차이 / 하루 평균</small></div></div>')
    events = []
    for d in s["days"]:
        if not d["mark"]:
            continue
        events.append(f'<li><b>{d["label"]}({d["weekday"]})</b> {e(d["mark"])} — 실제 {d["actual"]}명 · '
                      f'우리 예보관 {d["ai"]}명 · 영양사님 공식 {d["formula"]}인분</li>')

    def won(v: int) -> str:
        return f"{v:,}원"

    vs = [
        ("하루 평균 몇 인분 차이", "예보와 실제의 차이 크기 평균",
         (f'<b>{sm["ai_mae"]:.1f}</b>인분', ""), (f'<b>{sm["f_mae"]:.1f}</b>인분', "")),
        ("남은 밥", f"시험 {s['test_n']}일 합계 · 1인분 4,500원(가정)",
         (f'<b>{sm["ai_left"]:,}</b>인분', won(sm["ai_left_won"])),
         (f'<b>{sm["f_left"]:,}</b>인분', won(sm["f_left_won"]))),
        ("모자란 밥", "모자란 인분 = 컵라면을 드신 분",
         (f'<b>{sm["ai_short"]:,}</b>인분', f'모자란 날 {sm["ai_short_days"]}일'),
         (f'<b>{sm["f_short"]:,}</b>인분', f'모자란 날 {sm["f_short_days"]}일')),
    ]
    vs_html = []
    for title, sub, ai, f in vs:
        vs_html.append(
            f'<div class="vs"><h3>{title}</h3><p class="sub">{sub}</p>'
            f'<div class="row ai"><span class="who">AI(예보 + {BUFFER})</span>'
            f'<span class="val">{ai[0]}{f"<span>{ai[1]}</span>" if ai[1] else ""}</span></div>'
            f'<div class="row"><span class="who">영양사님 공식</span>'
            f'<span class="val">{f[0]}{f"<span>{f[1]}</span>" if f[1] else ""}</span></div></div>')
    return f"""<section id="score">
<h2>예보 성적표</h2>
<p class="lead">{s["train_start"]} – {s["train_end"]} 기록({s["train_n"]}일)으로 배운 AI 예보관 두 명을,
배울 때 보여 주지 않은 최근 {s["test_n"]}일({s["test_start"]} – {s["test_end"]})로 시험했습니다.</p>
<div class="judges">
{chr(10).join(judges)}
</div>
<p class="motto">복잡한 쪽이 늘 이기지는 않는다 — 시험으로 고른다.</p>
<p class="fixed">예보관의 설정은 모두 같은 결과를 보려고 고정했습니다.</p>
<div class="chartbox">
<h3>시험 {s["test_n"]}일 — 실제와 예보</h3>
<div class="legend"><span><i class="l-actual"></i>실제</span>
<span><i class="l-ai"></i>우리 예보관({e(s["chosen"])})</span>
<span><i class="l-formula"></i>영양사님 공식</span></div>
<div class="line-chart"><canvas id="chart-score" aria-label="시험 기간 실제 식수와 예보"></canvas></div>
<ul class="events">
{chr(10).join(events)}
</ul>
</div>
<div class="vs-grid">
{chr(10).join(vs_html)}
</div>
</section>"""


def header_html(df: pd.DataFrame) -> str:
    start, end = df["날짜"].min(), df["날짜"].max()
    return f"""<header>
<h1>한빛식당 밥 예보</h1>
<p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {start} – {end} · 만든 사람 총무팀 최 대리(가상)</p>
</header>"""


def render(df: pd.DataFrame, cards: list[dict], score: dict, nw: dict, lb: list[dict]) -> str:
    score_json = {k: v for k, v in score.items() if not k.startswith("_")}
    score_json["days"] = [{k: v for k, v in d.items() if not k.endswith("_raw")} for d in score["days"]]
    nw_json = {**nw, "days": [{k: v for k, v in d.items() if not k.startswith("_")} for d in nw["days"]]}
    data = {"beliefs": cards, "score": score_json, "next_week": nw_json, "lunchbox": lb}
    data_json = json.dumps(data, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    # 머리 → 그날의 점심(옵션 ⑥, 수강생 요청으로 맨 위) → 다음 주 예보 → 예보 성적표 → 감 검증
    sections = [section_lunchbox(lb), section_next(nw), section_score(score), section_beliefs(cards)]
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


SHARE_OUT = ROOT / "workbench/day3/outputs/lunch_share.html"


def render_share(df: pd.DataFrame, cards: list[dict], score: dict, nw: dict, lb: list[dict]) -> str:
    """공유(Claude 아티팩트)용 — 같은 구역 · 같은 숫자, 디자인만 다르다. 문서 틀(doctype/head/body)은 게시할 때 붙는다."""
    full = render(df, cards, score, nw, lb)
    body = full.split('<div class="wrap">', 1)[1].rsplit("</body>", 1)[0]
    start, end = df["날짜"].min(), df["날짜"].max()
    head = f"""<header>
<p class="eyebrow">(가상) 한빛정밀(주) 본사 구내식당 · 총무팀 최 대리(가상)</p>
<h1>한빛식당 밥 예보</h1>
<p>점심 기록 {start} – {end}을 정리해 그날 식단과 다음 주 식수를 예보했어요. 회사 · 인물 · 기록은 모두 실습용 가상 자료예요.</p>
<ul class="toc"><li><a href="#lunchbox">그날의 점심</a></li><li><a href="#next">다음 주 예보</a></li>
<li><a href="#score">예보 성적표</a></li></ul>
</header>"""
    body = re.sub(r"<header>.*?</header>", lambda _: head, body, count=1, flags=re.S)
    # 공유본에서는 '영양사님 감 검증' 구역을 뺀다(수강생 요청). 실습용 hanbit_lunch.html에는 그대로 있다.
    body = re.sub(r'<section id="beliefs">.*?</section>', "", body, count=1, flags=re.S)
    return f"""<title>한빛식당 밥 예보</title>
<meta charset="utf-8">
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Do+Hyeon&family=IBM+Plex+Sans+KR:wght@400;500;700&display=swap">
<style>{CSS_SHARE}</style>
<div class="wrap">{body}"""


def main() -> None:
    df = load_clean()
    texts = load_beliefs()
    assert len(texts) == 5, texts
    cards = build_beliefs(df, texts)
    score = build_score(df)
    nw = build_next_week(df, score, cards)
    lb = build_lunchbox(nw)
    OUT.write_text(render(df, cards, score, nw, lb), encoding="utf-8")
    SHARE_OUT.write_text(render_share(df, cards, score, nw, lb), encoding="utf-8")
    print(f"→ {SHARE_OUT.relative_to(ROOT)} ({SHARE_OUT.stat().st_size:,} bytes)")
    print("[그날의 점심] " + " · ".join(f"{d['label']} {d['menu']} {d['forecast']}/{d['att']}({d['pct']}%)" for d in lb))

    print(f"[다음 주 예보] 우리 예보관 = {nw['chosen']} · 배울 때 없던 값: {nw['unseen'] or '없음'}")
    for d in nw["days"]:
        print(f"  {d['date']}({d['weekday']}) {d['menu']} {d['weather']} {d['temp']:g}도 "
              f"{d['event'] or '-'} 월급날={d['payday']} 출근 {d['att']} → 예보 {d['_raw']:.1f}→{d['forecast']} "
              f"· 준비 {d['prep']} · 공식 {d['formula']} {d['prev4']} {d['tag']}")
        print(f"     {d['comment']}")

    print(f"[예보 성적표] 배우는 {score['train_n']}일 · 시험 {score['test_n']}일 "
          f"({score['test_start']} – {score['test_end']})")
    print(f"  시험 성적: {score['mae']} → 우리 예보관 = {score['chosen']}")
    for d in score["days"]:
        print(f"  {d['date']}({d['weekday']}) {d['menu']:<5} 실제 {d['actual']} · AI {d['ai_raw']:.1f}→{d['ai']} "
              f"(준비 {d['ai_prep']}) · 공식 {d['formula_raw']:.2f}→{d['formula']} {d['prev4']} {d['mark']}")
    print(f"  요약: {score['summary']}")

    for c in cards:
        gs = " vs ".join(f"{g['label']} {g['value']:.1f}({g['n']}일)" for g in c["groups"][:2])
        if c["kind"] == "menu":
            gs = " > ".join(f"{g['label']} {g['value']:.1f}({g['n']})" for g in c["groups"])
        print(f"[{c['id']}] {c['verdict']} | {gs}")
        print(f"     {c['reading']}")
    print(f"→ {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
