"""한빛식당(가상) 점심 기록 정제 — 안내서 「4. 정제 규칙」 / workbench/day3/outputs/lunch_rules.md.

원본 labs/day3/lab-c/hanbit_lunch_log.csv 는 읽기만 한다.
결과: workbench/day3/outputs/lunch_clean.csv, lunch_clean_log.md
실행: uv run python scripts/lunch_clean.py
"""

from __future__ import annotations

import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT_DIR = ROOT / "workbench/day3/outputs"
OUT_CSV = OUT_DIR / "lunch_clean.csv"
OUT_LOG = OUT_DIR / "lunch_clean_log.md"

# 수강생 결정(프롬프트): '수기 집계' 줄은 뺀다
HANDWRITTEN_DECISION = "뺀다"  # "뺀다" 또는 "×10 보정"

COLS = ["날짜", "요일", "날씨", "최고기온", "메인메뉴", "행사", "월급날", "출근예정", "식수", "비고"]
WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]
WEEKDAY_ALIAS = {
    **{k: k for k in WEEKDAY_KO},
    **{k + "요일": k for k in WEEKDAY_KO},
    "Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금", "Sat": "토", "Sun": "일",
}
WEATHER_MAP = {
    "맑음": "맑음", "맑": "맑음", "sunny": "맑음",
    "흐림": "흐림", "구름많음": "흐림", "cloudy": "흐림",
    "비": "비", "rain": "비", "우천": "비", "소나기": "비", "흐리고 비": "비",
    "눈": "눈", "snow": "눈",
    "": "모름",
}
MENU_MAP = {"돈까스": "돈가스", "카레라이스": "카레", "제육": "제육볶음",
            "치킨마요덮밥": "치킨마요", "김치 찌개": "김치찌개"}
EVENT_MAP = {"외부손님": "외부 손님 방문", "전사교육": "전사 교육"}


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def parse_date(s: str) -> date:
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mon, day = int(m[1]), int(m[2])
        return date(2025 if mon >= 10 else 2026, mon, day)
    raise ValueError(f"날짜를 읽을 수 없음: {s!r}")


def main() -> None:
    df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df = df[COLS].copy()
    df["_order"] = range(len(df))  # 원본 순서(R4 '나중 줄' 판정용)
    n_start = len(df)
    log: list[tuple[str, str, int, int]] = []  # (규칙, 할 일, 고친/뺀 줄 수, 남은 줄 수)

    # R1 날짜 통일
    new_date = df["날짜"].map(lambda s: parse_date(s).isoformat())
    n = int((new_date != df["날짜"]).sum())
    df["날짜"] = new_date
    log.append(("R1", "날짜를 YYYY-MM-DD로 고침", n, len(df)))

    # R2 요일 다시 계산 — 적힌 요일이 실제와 달랐던 줄만 센다
    true_wd = df["날짜"].map(lambda s: WEEKDAY_KO[date.fromisoformat(s).weekday()])
    written = df["요일"].map(lambda s: WEEKDAY_ALIAS.get(s.strip()))
    n = int((written != true_wd).sum())
    r2_rows = df.loc[written != true_wd, ["날짜", "요일"]].assign(실제=true_wd[written != true_wd])
    df["요일"] = true_wd
    log.append(("R2", "요일을 날짜에서 다시 계산(실제와 달랐던 줄)", n, len(df)))

    # R3 휴무 빼기
    mask = df["비고"].str.strip() == "휴무"
    df = df[~mask]
    log.append(("R3", "휴무 줄 뺌", int(mask.sum()), len(df)))

    # R4 같은 날짜 두 줄 — 재집계 줄, 없으면 나중 줄
    df = df.assign(_re=df["비고"].str.contains("재집계").astype(int))
    keep = (df.sort_values(["날짜", "_re", "_order"])
              .drop_duplicates("날짜", keep="last"))
    n = len(df) - len(keep)
    df = keep.sort_values("_order").drop(columns="_re")
    log.append(("R4", "같은 날짜 두 줄 중 하나 뺌", n, len(df)))

    # R5 식수 빈칸 빼기
    mask = df["식수"].str.strip() == ""
    df = df[~mask]
    log.append(("R5", "식수 빈칸 줄 뺌", int(mask.sum()), len(df)))

    # R10 출근예정 빈칸 채우기 — 같은 요일 바로 앞 기록 4개(출근예정 있는 줄)의 median, 반올림
    df = df.sort_values(["날짜", "_order"]).copy()
    r10_rows = []
    for idx in df.index[df["출근예정"].str.strip() == ""]:
        d, wd = df.at[idx, "날짜"], df.at[idx, "요일"]
        prev = df[(df["요일"] == wd) & (df["날짜"] < d) & (df["출근예정"].str.strip() != "")]
        last4 = prev.sort_values("날짜").tail(4)["출근예정"].astype(int)
        val = round_half_up(float(last4.median()))
        df.at[idx, "출근예정"] = str(val)
        r10_rows.append((d, wd, list(last4), float(last4.median()), val))
    log.append(("R10", "출근예정 빈칸을 같은 요일 앞 4개 median으로 채움", len(r10_rows), len(df)))

    # R6 불가능해 보이는 식수 — '수기 집계' 줄은 수강생 결정대로
    meals = df["식수"].astype(int)
    att = df["출근예정"].astype(int)
    hand = df["비고"].str.strip() == "수기 집계"
    r6_rows = df.loc[hand | (meals > att) | (meals < att * 0.2), ["날짜", "출근예정", "식수", "비고"]]
    if HANDWRITTEN_DECISION == "×10 보정":
        df.loc[hand, "식수"] = (meals[hand] * 10).astype(str)
        meals = df["식수"].astype(int)
        drop = (~hand) & ((meals > att) | (meals < att * 0.2))
        n_fixed = int(hand.sum()) + int(drop.sum())
    else:  # 뺀다
        drop = hand | (meals > att) | (meals < att * 0.2)
        n_fixed = int(drop.sum())
    df = df[~drop]
    log.append(("R6", f"불가능해 보이는 식수 줄 처리('수기 집계' = {HANDWRITTEN_DECISION})", n_fixed, len(df)))

    # R7 날씨 통일
    unknown = sorted(set(df["날씨"].str.strip()) - set(WEATHER_MAP))
    if unknown:
        raise ValueError(f"R7 표에 없는 날씨: {unknown}")
    new = df["날씨"].str.strip().map(WEATHER_MAP)
    n = int((new != df["날씨"]).sum())
    df["날씨"] = new
    log.append(("R7", "날씨를 맑음·흐림·비·눈(빈칸=모름)으로", n, len(df)))

    # R8 최고기온 숫자만
    new = df["최고기온"].str.replace("℃", "", regex=False).str.replace("°C", "", regex=False) \
                     .str.replace(r"\s+", "", regex=True)
    bad = new[(new != "") & ~new.str.fullmatch(r"-?\d+(\.\d+)?")]
    if not bad.empty:
        raise ValueError(f"R8 뒤에도 숫자가 아닌 최고기온: {bad.tolist()}")
    n = int((new != df["최고기온"]).sum())
    df["최고기온"] = new
    log.append(("R8", "최고기온 단위·공백 뗌", n, len(df)))

    # R9 이름 통일 — 메뉴 · 행사 따로 세어 더함
    n_menu = int(df["메인메뉴"].isin(MENU_MAP).sum())
    n_event = int(df["행사"].isin(EVENT_MAP).sum())
    df["메인메뉴"] = df["메인메뉴"].replace(MENU_MAP)
    df["행사"] = df["행사"].replace(EVENT_MAP)
    log.append(("R9", f"메뉴·행사 이름 통일(메뉴 {n_menu} + 행사 {n_event})", n_menu + n_event, len(df)))

    # 마지막 정리
    df["월급날"] = (df["월급날"].str.strip() == "Y").astype(int)
    df["출근예정"] = df["출근예정"].astype(int)
    df["식수"] = df["식수"].astype(int)
    df = df.sort_values("날짜")[COLS].reset_index(drop=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    # 로그
    L = ["# 한빛식당(가상) 점심 기록 정제 로그\n",
         "- 규칙: `workbench/day3/outputs/lunch_rules.md` · 코드: `scripts/lunch_clean.py`",
         "- 세는 법: 그 규칙을 적용할 때 남아 있는 줄에서 센다. R2는 실제와 달랐던 요일만, R9는 메뉴 + 행사.\n",
         f"**처음 {n_start}줄 → 남은 {len(df)}줄**\n",
         "| 적용 순서 | 규칙 | 한 일 | 고친(뺀) 줄 수 | 남은 줄 수 |",
         "|---:|---|---|---:|---:|"]
    for i, (rule, what, n, left) in enumerate(log, 1):
        L.append(f"| {i} | {rule} | {what} | {n} | {left} |")
    L.append("\n## 자세히\n")
    L.append("**R2 — 적힌 요일이 실제와 달랐던 줄**\n")
    L.append("| 날짜 | 적힌 요일 | 실제 요일 |\n|---|---|---|")
    for _, r in r2_rows.iterrows():
        L.append(f"| {r['날짜']} | {r['요일']} | {r['실제']} |")
    L.append("\n**R10 — 출근예정 채운 줄**\n")
    L.append("| 날짜 | 요일 | 앞 4개(오래된 것부터) | median | 채운 값 |\n|---|---|---|---:|---:|")
    for d, wd, vals, med, val in r10_rows:
        L.append(f"| {d} | {wd} | {' · '.join(map(str, vals))} | {med:g} | {val} |")
    L.append(f"\n**R6 — 처리한 줄('수기 집계' = {HANDWRITTEN_DECISION})**\n")
    L.append("| 날짜 | 출근예정 | 식수 | 비고 | 처리 |\n|---|---:|---:|---|---|")
    for _, r in r6_rows.iterrows():
        how = ("×10 보정" if HANDWRITTEN_DECISION == "×10 보정" and r["비고"] == "수기 집계" else "뺌")
        L.append(f"| {r['날짜']} | {r['출근예정']} | {r['식수']} | {r['비고'] or '(빈칸)'} | {how} |")
    L.append("")
    OUT_LOG.write_text("\n".join(L), encoding="utf-8")

    print(f"처음 {n_start}줄 → 남은 {len(df)}줄")
    for rule, what, n, left in log:
        print(f"  {rule}: {n} ({what}) → {left}")
    print("R10:", r10_rows)
    print("R6:", r6_rows.to_dict("records"))
    print(f"→ {OUT_CSV.relative_to(ROOT)}, {OUT_LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
