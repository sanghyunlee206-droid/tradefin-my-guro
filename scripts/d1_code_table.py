"""1일차: payment_terms_raw 원천 표기 → 표준 결제방식 코드 7종 매핑표 작성.

실행: uv run python scripts/d1_code_table.py
출력: workbench/day1/outputs/d1_code_table.csv (utf-8-sig)
원본은 읽기만 한다. 표기는 공백 · 대소문자까지 원문 그대로 한 행씩 남긴다.
판단 규칙은 위에서부터 먼저 맞는 것 하나만 적용하고, 어느 규칙에도 확실히 맞지 않으면 '검토 필요'로 둔다.
"""
import re
import sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
SRC = "data/day1/d1_buyers_raw.xlsx"
DICT = "data/data_dictionary.xlsx"
OUT = "workbench/day1/outputs/d1_code_table.csv"

REVIEW = "검토 필요"


def classify(raw: str) -> tuple[str, str, str]:
    """원천 표기 하나 → (표준 코드, 판단 근거, 확신)."""
    u = raw.strip().upper()

    # 1) 퍼센트 · 비율 표기 = 분할 결제
    ratio = re.search(r"\b30\s*[/:]\s*70\b", u)
    pcts = re.findall(r"(\d+)\s*%", u)
    if ratio or (pcts and pcts != ["100"]):  # 100% 하나뿐이면 분할이 아님 → 아래 선수금 규칙으로
        if ratio:
            return "TT_SPLIT_30_70", f"'{ratio.group(0)}' — 선수 30 : 잔금 70 분할 송금", "높음"
        if re.search(r"30%\s*T/T ADVANCE", u) and re.search(r"70%.*30 DAYS", u):
            return "TT_SPLIT_30_70", "'30% T/T advance' + '70% within 30 days' — 선수 30% + 잔금 70% 30일", "높음"
        return REVIEW, "선수 + 잔금 분할이지만 비율·기간이 30/70 · 30일과 다름 — 7종 중 맞는 코드 없음", "낮음"

    # 2) 선수금
    if "IN ADVANCE" in u or "BEFORE SHIPMENT" in u or "ADVANCE" in u:
        word = "BEFORE SHIPMENT" if "BEFORE SHIPMENT" in u else "IN ADVANCE" if "IN ADVANCE" in u else "ADVANCE"
        word = f"100% + {word}" if pcts == ["100"] else word
        return "TT_ADV", f"'{word}' — 선적 전 전액 송금", "높음"

    # 3) 신용장
    if re.search(r"\bL/?C\b", u) or "신용장" in raw:
        lc = "신용장" if "신용장" in raw else ("L/C" if "L/C" in u else "LC")
        if "SIGHT" in u or "일람불" in raw:
            w = "일람불" if "일람불" in raw else "AT SIGHT" if "AT SIGHT" in u else "SIGHT"
            return "LC_SIGHT", f"'{lc}' + '{w}' — 일람불 신용장", "높음"
        if "USANCE" in u:
            return "LC_USANCE", f"'{lc}' + 'USANCE' — 기한부 신용장", "높음"
        m = re.search(r"\d+\s*DAYS?", u)
        if m:
            return "LC_USANCE", f"'{lc}' + '{m.group(0)}' — 기한이 붙은 신용장 = 기한부", "높음"
        return REVIEW, f"'{lc}'만 있고 일람불/기한부 구분어 없음", "낮음"

    # 4) 추심 D/P
    if re.search(r"\bD/?P\b", u) or "DOCUMENTS AGAINST PAYMENT" in u:
        w = "D/P" if "D/P" in u else "DP" if re.search(r"\bDP\b", u) else "Documents against payment"
        return "DP", f"'{w}' — 지급인도조건 추심", "높음"

    # 5) 추심 D/A
    if re.search(r"\bD/A\b|\bDA(?=\d|\b)", u) or "DOCUMENTS AGAINST ACCEPTANCE" in u:
        w = ("Documents against acceptance" if "ACCEPTANCE" in u
             else "D/A" if "D/A" in u else re.search(r"\bDA\d*", u).group(0))
        return "DA", f"'{w}' — 인수인도조건 추심", "높음"

    # 6) 사후송금(오픈어카운트)
    if re.search(r"\bO/A|\bOA(?=\d|\b)", u) or re.search(r"\bOPEN\s+ACC", u) or re.search(r"\bNET\b", u):
        if re.search(r"\bOPEN\s+ACC", u):
            w = re.search(r"OPEN\s+ACC\w*", raw, re.I).group(0)
        elif re.search(r"\bNET\b", u):
            w = "Net"
        else:
            w = re.search(r"O/A|OA", raw, re.I).group(0)
        return "OA", f"'{w}' — 사후송금(오픈어카운트)", "높음"

    # 7) T/T + 일수 = 선적 후 송금
    if re.search(r"\bT/?T\b", u):
        m = re.search(r"\d+\s*DAYS?", u)
        if m:
            tail = " AFTER B/L" if "AFTER B/L" in u else ""
            return "OA", (f"'T/T' + '{m.group(0)}{tail}' — 선적 후 N일 송금 = 사후송금"
                          " (codes 시트: T/T + 일수 표기는 O/A)"), "높음"
        return REVIEW, "'TT'만 있고 시점(선적 전/후) · 일수 없음 — 선수금인지 사후송금인지 판단 불가", "낮음"

    return REVIEW, "알려진 결제방식 단어 없음", "낮음"


raw = pd.read_excel(SRC, sheet_name="buyers", dtype=object)["payment_terms_raw"]
variants = raw.drop_duplicates().tolist()  # 원문 그대로(공백 · 대소문자 포함)
rows = [(v, *classify(v)) for v in variants]
table = pd.DataFrame(rows, columns=["원래 표기", "표준 코드", "판단 근거(어느 단어로)", "확신(높음/낮음)"])
table["_n"] = table["원래 표기"].map(raw.value_counts())
table = table.sort_values(["표준 코드", "원래 표기"], key=lambda s: s.str.strip().str.upper() if s.name == "원래 표기" else s)

table.drop(columns="_n").to_csv(OUT, index=False, encoding="utf-8-sig")
print(f"표기 {len(table)}종 → {OUT}")

# ----- 점검: 코드별 건수, 과정 코드표(payment_terms_map)와 대조 -----
print("\n코드별 표기 수 / 행 수")
print(table.groupby("표준 코드")["_n"].agg(["count", "sum"]).to_string())

pm = pd.read_excel(DICT, sheet_name="payment_terms_map", header=2)
ref = dict(zip(pm["raw_upper"].astype(str), pm["payment_method"]))
table["_ref"] = table["원래 표기"].str.strip().str.upper().map(ref)
diff = table[table["_ref"].notna() & (table["_ref"] != table["표준 코드"])]
print(f"\n과정 코드표와 다른 판단 {len(diff)}건")
print(diff[["원래 표기", "표준 코드", "_ref", "_n"]].to_string())
print(f"과정 코드표에 없는 표기 {table['_ref'].isna().sum()}종")
print(table[table["_ref"].isna()][["원래 표기", "표준 코드", "_n"]].to_string())
