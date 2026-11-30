"""1일차: 바이어 원본 → 분석용 표(메모리) 정리 규칙.

근거: workbench/day1/outputs/d1_quality_report.md (진단), d1_code_table.csv (결제방식 코드표)
원본(data/day1/d1_buyers_raw.xlsx)은 읽기만 하고, 정리한 표는 파일로 저장하지 않고 돌려준다.
노트북(workbench/day1/notebooks/d1_eda.ipynb)에서 `build_analysis_table()`을 불러 쓴다.
단독 실행(점검용): uv run python scripts/d1_clean_buyers.py

정리 규칙 (진단 보고서 절 번호)
  R1 중복 (2절)        buyer_id 중복 3쌍은 첫 행만 남긴다 → 153행 → 150행.
                        B094 · B114의 이름은 첫 행 표기(`Co., Ltd.`)가 남는다.
  R2 연체일 (3절)      `90일` · `381 days`는 단위를 떼고 정수로. `-` · `확인중`은 0으로 채우지 않고 결측(NA)
                        + dpd_status='확인 필요'. → 연체 여부(is_overdue)도 NA, 비율 분모에서 뺀다.
  R3 금액 (3절)        `USD 10,070` · `72,360` · `49.2k` · `약 11만9천`을 숫자로. `약 …`은 amount_approx=True,
                        `…k`는 amount_k_rounded=True 표시(B073 · B104는 반올림 탓에 연체액이 잔액보다 30 · 10 큼).
                        빈칸은 0으로 채우지 않는다(B008 잔액 = 확인 필요).
  R4 통화 (1절)        usd · US$ → USD, € → EUR, ¥ → JPY(일본 바이어 2건, 확인 필요 표시). 환산은 하지 않는다.
  R5 결제방식 (4절)    payment_terms_raw 원문 그대로를 d1_code_table.csv '원래 표기'에 맞춰 7종 코드로.
                        코드표 확신='낮음'(TT 단독 4건, B085 10/90 분할)은 pay_code_low_conf=True.
  R6 국가 (1·6절)      country(오탈자 · 별칭)는 쓰지 않고 country_code 기준. 국가명은 코드 → 한글명 표로 새로 만든다.
  R7 거래 시작일 (5절) 형식 4종을 각각 파싱. 슬래시형은 DD/MM 가정, 두 자리 모두 ≤12인 15건은 since_ambiguous=True.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/day1/d1_buyers_raw.xlsx"
CODE_TABLE = ROOT / "workbench/day1/outputs/d1_code_table.csv"

COUNTRY_KO = {
    "ARE": "아랍에미리트", "BRA": "브라질", "CHN": "중국", "DEU": "독일", "EGY": "이집트",
    "GBR": "영국", "IDN": "인도네시아", "IND": "인도", "JPN": "일본", "MEX": "멕시코",
    "MYS": "말레이시아", "NGA": "나이지리아", "NLD": "네덜란드", "POL": "폴란드",
    "SAU": "사우디아라비아", "THA": "태국", "TUR": "튀르키예", "TWN": "대만",
    "USA": "미국", "VNM": "베트남",
}
CURRENCY = {"USD": "USD", "usd": "USD", "US$": "USD", "EUR": "EUR", "€": "EUR",
            "JPY": "JPY", "¥": "JPY", "CNY": "CNY"}


def parse_dpd(v) -> int | None:
    """R2: 연체일. 숫자 또는 '숫자+단위'만 정수로, 나머지는 None(확인 필요)."""
    if pd.isna(v):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    m = re.fullmatch(r"\s*(\d+)\s*(일|days?)?\s*", str(v), re.I)
    return int(m.group(1)) if m else None


def parse_amount(v) -> tuple[float | None, bool]:
    """R3: 금액 → (값, 어림값 여부)."""
    if pd.isna(v):
        return None, False
    if isinstance(v, (int, float)):
        return float(v), False
    s = str(v).strip()
    approx = s.startswith("약")
    s = re.sub(r"^(약|USD|US\$|EUR)\s*", "", s).replace(",", "")
    if m := re.fullmatch(r"([\d.]+)k", s, re.I):
        return float(m.group(1)) * 1_000, approx
    if m := re.fullmatch(r"(?:(\d+)만)?(?:(\d+)천)?", s):
        if m.group(1) or m.group(2):
            return float(int(m.group(1) or 0) * 10_000 + int(m.group(2) or 0) * 1_000), approx
    try:
        return float(s), approx
    except ValueError:
        return None, approx


def parse_since(v) -> tuple[pd.Timestamp, bool]:
    """R7: 거래 시작일 → (날짜, 일/월 모호 여부)."""
    s = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return pd.to_datetime(s, format="%Y-%m-%d"), False
    if re.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}", s):
        return pd.to_datetime(s, format="%Y.%m.%d"), False
    if m := re.fullmatch(r"(\d{2})/(\d{2})/\d{4}", s):
        return pd.to_datetime(s, format="%d/%m/%Y"), int(m.group(1)) <= 12 and int(m.group(2)) <= 12
    if re.fullmatch(r"[A-Z][a-z]{2} \d{1,2} \d{4}", s):
        return pd.to_datetime(s, format="%b %d %Y"), False
    return pd.NaT, False


def load_code_table(path: Path = CODE_TABLE) -> pd.DataFrame:
    # keep_default_na=False · dtype=str: 앞뒤 공백까지 원문 그대로 맞추기 위해
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def build_analysis_table(src: Path = SRC, code_table: Path = CODE_TABLE) -> pd.DataFrame:
    raw = pd.read_excel(src, sheet_name="buyers", dtype=object)
    df = raw.copy()  # 원본 DataFrame도 건드리지 않는다
    df.insert(0, "excel_row", df.index + 2)

    # R1 중복
    df = df.drop_duplicates("buyer_id", keep="first").reset_index(drop=True)

    # R2 연체일
    df["max_dpd_days_raw"] = df["max_dpd_days"]
    df["max_dpd_days"] = df["max_dpd_days_raw"].map(parse_dpd).astype("Int64")
    df["dpd_status"] = df["max_dpd_days"].isna().map({True: "확인 필요", False: "확인됨"})
    df["is_overdue"] = (df["max_dpd_days"] > 0).astype("boolean")  # NA는 NA로 남는다

    # R3 금액
    for c in ["ar_balance", "overdue_amount"]:
        parsed = df[c].map(parse_amount)
        df[f"{c}_raw"] = df[c]
        df[c] = parsed.map(lambda t: t[0]).astype("Float64")
        df[f"{c}_approx"] = parsed.map(lambda t: t[1])
    df["amount_approx"] = df["ar_balance_approx"] | df["overdue_amount_approx"]
    df = df.drop(columns=["ar_balance_approx", "overdue_amount_approx"])
    # `48.3k`처럼 k 약어는 백 단위에서 반올림된 값 → 원장 정밀도 아님(B073 · B104는 이 때문에 연체액 > 잔액으로 읽힘)
    is_k = lambda s: s.map(lambda v: isinstance(v, str) and bool(re.search(r"\dk\s*$", v, re.I)))
    df["amount_k_rounded"] = is_k(df["ar_balance_raw"]) | is_k(df["overdue_amount_raw"])

    # R4 통화
    df["ar_currency_raw"] = df["ar_currency"]
    df["ar_currency"] = df["ar_currency_raw"].map(CURRENCY)
    df["currency_check"] = df["ar_currency_raw"].eq("¥")

    # R5 결제방식
    ct = load_code_table(code_table)
    code = dict(zip(ct["원래 표기"], ct["표준 코드"]))
    conf = dict(zip(ct["원래 표기"], ct["확신(높음/낮음)"]))
    df["pay_code"] = df["payment_terms_raw"].map(code)
    df["pay_code_low_conf"] = df["payment_terms_raw"].map(conf).eq("낮음")

    # R6 국가
    df["country_ko"] = df["country_code"].map(COUNTRY_KO)

    # R7 거래 시작일
    since = df["since_date"].map(parse_since)
    df["since_date_raw"] = df["since_date"]
    df["since_date"] = pd.to_datetime(since.map(lambda t: t[0]))
    df["since_ambiguous"] = since.map(lambda t: t[1])

    # 숫자 열(재무 · 점수)은 이미 숫자 — oecd_crc '-'는 숫자 0이 아니므로 플래그로 분리
    df["oecd_crc_na"] = df["oecd_crc"].eq("-")
    df["oecd_crc"] = pd.to_numeric(df["oecd_crc"], errors="coerce").astype("Int64")
    for c in ["pay_score", "revenue_usd_fy2025", "current_ratio_fy2025",
              "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def check(df: pd.DataFrame) -> list[str]:
    """정리 결과 점검 — 어긋나면 메시지를 돌려준다(빈 리스트 = 통과)."""
    errs = []
    if len(df) != 150 or df["buyer_id"].nunique() != 150:
        errs.append(f"행 {len(df)} · 고유 ID {df['buyer_id'].nunique()} (기대 150)")
    if df["pay_code"].isna().any():
        errs.append(f"코드표에 없는 결제조건: {df.loc[df['pay_code'].isna(), 'payment_terms_raw'].tolist()}")
    if df["ar_currency"].isna().any():
        errs.append("통화 표준화 실패 행 있음")
    if df["since_date"].isna().any():
        errs.append("거래 시작일 파싱 실패 행 있음")
    bad = df["ar_balance"].notna() & df["overdue_amount"].notna() & (df["overdue_amount"] > df["ar_balance"])
    # k 약어 반올림 오차(최대 50) 안이면 오류가 아니라 정밀도 손실로 본다
    within_k = df["amount_k_rounded"] & ((df["overdue_amount"] - df["ar_balance"]) <= 50)
    bad = bad & ~within_k
    if bad.any():
        errs.append(f"연체액 > 잔액: {df.loc[bad, 'buyer_id'].tolist()}")
    return errs


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    t = build_analysis_table()
    print(f"분석용 표 {t.shape[0]}행 × {t.shape[1]}열")
    print("점검:", check(t) or "통과")
    print("연체일 확인 필요:", t.loc[t["dpd_status"] == "확인 필요", ["buyer_id", "max_dpd_days_raw", "overdue_amount"]].values.tolist())
    print("결제방식 코드:", t["pay_code"].value_counts().to_dict())
