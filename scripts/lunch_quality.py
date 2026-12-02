"""한빛식당(가상) 점심 기록 데이터 진단 — 안내서 「3. 데이터 진단」.

원본 labs/day3/lab-c/hanbit_lunch_log.csv 는 읽기만 하고,
진단 결과를 workbench/day3/outputs/lunch_quality.md 에 쓴다.
실행: uv run python scripts/lunch_quality.py
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT = ROOT / "workbench/day3/outputs/lunch_quality.md"

WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]
WEEKDAY_ALIAS = {
    **{k: k for k in WEEKDAY_KO},
    **{k + "요일": k for k in WEEKDAY_KO},
    "Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금", "Sat": "토", "Sun": "일",
}
WEATHER_STD = {"맑음", "흐림", "비", "눈"}
MENU_VARIANTS = ["돈까스", "카레라이스", "제육", "치킨마요덮밥", "김치 찌개"]
EVENT_VARIANTS = ["외부손님", "전사교육"]


def parse_date(s: str) -> date | None:
    """판정용 임시 해석(원본은 바꾸지 않는다)."""
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mon, day = int(m[1]), int(m[2])
        return date(2025 if mon >= 10 else 2026, mon, day)
    return None


def to_int(s: str) -> int | None:
    s = s.strip()
    return int(s) if re.fullmatch(r"-?\d+", s) else None


def examples(sub: pd.DataFrame, col: str | list[str], n: int = 2) -> str:
    if sub.empty:
        return "-"
    out = []
    for _, r in sub.head(n).iterrows():
        if isinstance(col, list):
            out.append("`" + ",".join(r[c] for c in col) + "`")
        else:
            v = r[col]
            out.append(f"`{v}`" if v != "" else "(빈칸)")
    return " · ".join(out)


def main() -> None:
    df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df["_line"] = df.index + 2  # 파일의 줄 번호(헤더가 1)
    df["_date"] = df["날짜"].map(parse_date)
    df["_wd_true"] = df["_date"].map(lambda d: WEEKDAY_KO[d.weekday()] if d else None)
    df["_wd_written"] = df["요일"].map(lambda s: WEEKDAY_ALIAS.get(s.strip()))
    df["_att"] = df["출근예정"].map(to_int)
    df["_meals"] = df["식수"].map(to_int)

    n_rows = len(df)
    unparsed = df[df["_date"].isna()]
    dmin, dmax = df["_date"].dropna().min(), df["_date"].dropna().max()

    holiday = df["비고"].str.strip() == "휴무"
    work = df[~holiday]

    rows: list[tuple[str, int, str]] = []

    # 1 날짜 형식 섞임
    bad_date = df[~df["날짜"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")]
    fmt_kinds = {
        "YYYY/MM/DD": df["날짜"].str.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}").sum(),
        "YYYY.M.D": df["날짜"].str.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}").sum(),
        "M월 D일(연도 없음)": df["날짜"].str.fullmatch(r"\d{1,2}월\s*\d{1,2}일").sum(),
    }
    rows.append(("날짜 형식 섞임", len(bad_date),
                 examples(bad_date.drop_duplicates("날짜").iloc[[0, -1]], "날짜")
                 + "<br>내역: " + " · ".join(f"{k} {v}" for k, v in fmt_kinds.items())))

    # 2 요일 표기 섞임
    bad_wd = df[~df["요일"].isin(["월", "화", "수", "목", "금"])]
    long_ko = bad_wd["요일"].str.endswith("요일").sum()
    eng = bad_wd["요일"].str.fullmatch(r"[A-Za-z]+").sum()
    ex = pd.concat([bad_wd[bad_wd["요일"].str.endswith("요일")].head(1),
                    bad_wd[bad_wd["요일"].str.fullmatch(r"[A-Za-z]+")].head(1)])
    rows.append(("요일 표기 섞임", len(bad_wd),
                 examples(ex, "요일") + f"<br>내역: '○요일' {long_ko} · 영어 {eng}"))

    # 3 같은 날짜가 두 줄
    dup = df[df["_date"].notna() & df["_date"].duplicated(keep=False)]
    dup_groups = dup.groupby("_date")
    n_same = sum(1 for _, g in dup_groups if g[["식수", "비고"]].drop_duplicates().shape[0] == 1)
    n_diff = dup_groups.ngroups - n_same
    rows.append(("같은 날짜가 두 줄", len(dup),
                 examples(dup.drop_duplicates("_date").head(2), "날짜")
                 + f"<br>{dup_groups.ngroups}개 날짜 — 완전히 같은 줄 {n_same}쌍 · 식수/비고 다른 줄 {n_diff}쌍"))

    # 4 휴무 줄
    rows.append(("휴무 줄", int(holiday.sum()),
                 examples(df[holiday], ["날짜", "요일", "출근예정", "식수", "비고"])))

    # 5 식수 빈칸
    meals_blank = df[df["식수"].str.strip() == ""]
    rows.append(("식수 빈칸", len(meals_blank), examples(meals_blank, ["날짜", "식수", "비고"])))

    # 6 불가능해 보이는 식수
    w = work[work["_att"].notna() & work["_meals"].notna()]
    too_many = w[w["_meals"] > w["_att"]]
    too_few = w[w["_meals"] < w["_att"] * 0.2]
    impossible = pd.concat([too_many, too_few]).sort_values("_line")
    rows.append(("불가능해 보이는 식수(출근예정보다 많음 · 20% 미만)", len(impossible),
                 examples(impossible, ["날짜", "출근예정", "식수", "비고"])
                 + f"<br>내역: 많음 {len(too_many)} · 20% 미만 {len(too_few)}"))

    # 7 날씨 표기 섞임
    bad_weather = work[~work["날씨"].isin(WEATHER_STD)]
    weather_blank = (bad_weather["날씨"].str.strip() == "").sum()
    variants = bad_weather.loc[bad_weather["날씨"] != "", "날씨"].value_counts()
    rows.append(("날씨 표기 섞임(휴무 제외)", len(bad_weather),
                 examples(bad_weather[bad_weather["날씨"] != ""].drop_duplicates("날씨"), "날씨")
                 + f"<br>빈칸 {weather_blank} · 변형: "
                 + " · ".join(f"`{k}` {v}" for k, v in variants.items())))

    # 8 최고기온 단위 · 빈칸
    temp = work["최고기온"]
    unit = work[temp.str.contains("℃|°C", regex=True)]
    t_blank = work[temp.str.strip() == ""]
    rows.append(("최고기온 단위(℃ · °C) 붙음", len(unit),
                 examples(pd.concat([unit[unit["최고기온"].str.contains("℃")].head(1),
                                     unit[unit["최고기온"].str.contains("°C")].head(1)]), "최고기온")
                 + f"<br>내역: ℃ {unit['최고기온'].str.contains('℃').sum()}"
                 f" · °C {unit['최고기온'].str.contains('°C').sum()}"))
    rows.append(("최고기온 빈칸(휴무 제외)", len(t_blank), examples(t_blank, ["날짜", "날씨", "최고기온"])))

    # 9 메뉴 · 행사 이름 섞임
    menu_bad = df[df["메인메뉴"].isin(MENU_VARIANTS)]
    event_bad = df[df["행사"].isin(EVENT_VARIANTS)]
    menu_detail = " · ".join(f"`{k}` {v}" for k, v in menu_bad["메인메뉴"].value_counts().items())
    event_detail = " · ".join(f"`{k}` {v}" for k, v in event_bad["행사"].value_counts().items())
    rows.append(("메뉴 이름 섞임", len(menu_bad),
                 examples(menu_bad.drop_duplicates("메인메뉴"), "메인메뉴") + f"<br>{menu_detail}"))
    rows.append(("행사 이름 섞임", len(event_bad),
                 examples(event_bad.drop_duplicates("행사"), "행사") + f"<br>{event_detail}"))

    # 10 출근예정 빈칸
    att_blank = df[df["출근예정"].str.strip() == ""]
    rows.append(("출근예정 빈칸", len(att_blank), examples(att_blank, ["날짜", "요일", "출근예정", "식수"])))

    # 참고: 적힌 요일이 실제 요일과 다름
    wd_wrong = df[df["_wd_written"].notna() & df["_wd_true"].notna()
                  & (df["_wd_written"] != df["_wd_true"])]

    # 비고
    memo = df.loc[df["비고"].str.strip() != "", "비고"].value_counts()

    # ---------- 보고서 ----------
    L: list[str] = []
    L.append("# 한빛식당(가상) 점심 기록 데이터 진단\n")
    L.append(f"- 원본: `labs/day3/lab-c/hanbit_lunch_log.csv`(읽기만 함) · 코드: `scripts/lunch_quality.py`")
    L.append("- 예시는 원본 글자 그대로 옮겼다. '휴무 제외'로 적힌 항목은 휴무 줄(값이 원래 비어 있음)을 빼고 셌다.\n")

    L.append("## 1. 기본 정보\n")
    L.append("| 항목 | 값 |\n|---|---|")
    L.append(f"| 줄 수(머리줄 제외) | {n_rows} |")
    L.append(f"| 열 수 | {len(df.columns) - 6} |")
    L.append(f"| 열 이름 | {' · '.join(c for c in df.columns if not c.startswith('_'))} |")
    L.append(f"| 날짜 범위 | {dmin} – {dmax} |")
    L.append(f"| 날짜를 읽지 못한 줄 | {len(unparsed)} |")
    L.append(f"| 휴무 뺀 줄 | {len(work)} |\n")

    L.append("## 2. 엉망인 곳 — 종류별\n")
    L.append("| 종류 | 줄 수 | 예시(원본 그대로) · 내역 |\n|---|---:|---|")
    for kind, n, ex in rows:
        L.append(f"| {kind} | {n} | {ex} |")
    L.append(f"| (참고) 적힌 요일이 실제 요일과 다름 | {len(wd_wrong)} | "
             + (" · ".join(f"`{r['날짜']}` 적힘 {r['요일']} → 실제 {r['_wd_true']}"
                           for _, r in wd_wrong.iterrows()) or "-") + " |")
    L.append("")
    L.append("> 판정선: '불가능해 보이는 식수'는 식수 > 출근예정, 또는 식수 < 출근예정 × 20%(정제 규칙 R6와 같은 선).\n")

    L.append("## 3. 비고 열\n")
    L.append("| 비고 글 | 줄 수 |\n|---|---:|")
    for k, v in memo.items():
        L.append(f"| {k} | {v} |")
    L.append(f"| (빈칸) | {(df['비고'].str.strip() == '').sum()} |\n")

    L.append("## 4. 사람이 정해야 할 줄\n")
    L.append("식수가 불가능해 보이는 줄이다. 빈칸 · 휴무 · 중복은 정제 규칙(R3 · R4 · R5)이 이미 처리 방법을 정했으므로 여기 넣지 않았다.\n")
    L.append("| 줄 | 날짜 | 요일 | 출근예정 | 식수 | 식수/출근 | 비고 | 정할 것 |\n|---:|---|---|---:|---:|---:|---|---|")
    for _, r in impossible.iterrows():
        ratio = r["_meals"] / r["_att"]
        if r["비고"].strip() == "수기 집계":
            need = "R6 결정 필요: `뺀다` 또는 `×10 보정`(×10이면 " + str(int(r["_meals"]) * 10) + ")"
        elif r["_meals"] > r["_att"]:
            need = "출근예정보다 많음 — R6로 빼는 것이 기본"
        else:
            need = "20% 미만 — R6로 빼는 것이 기본"
        L.append(f"| {r['_line']} | {r['날짜']} | {r['요일']} | {r['출근예정']} | {r['식수']} "
                 f"| {ratio:.1%} | {r['비고'] or '(빈칸)'} | {need} |")
    L.append("")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L), encoding="utf-8")

    # 콘솔 요약
    print(f"줄 수 {n_rows} · 날짜 범위 {dmin} – {dmax} · 날짜 못 읽은 줄 {len(unparsed)}")
    for kind, n, _ in rows:
        print(f"  {kind}: {n}")
    print(f"  (참고) 요일 틀림: {len(wd_wrong)}")
    print("비고:", dict(memo))
    print("사람이 정할 줄:")
    for _, r in impossible.iterrows():
        print(f"  {r['날짜']} 출근예정 {r['출근예정']} 식수 {r['식수']} 비고 {r['비고'] or '(빈칸)'}")
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
