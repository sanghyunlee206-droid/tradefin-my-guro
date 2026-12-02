"""2일차: d2_start.xlsx buyers 시트 진단 (읽기 전용).

원본은 읽기만 하고 아무것도 쓰지 않는다. 결과는 표준 출력으로만 낸다.
실행: uv run python scripts/diagnose_d2_buyers.py
"""

import re
import sys

import pandas as pd

SRC = "data/checkpoints/d2_start.xlsx"
AR = ["ar_balance", "ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN = ["current_assets", "current_liabilities", "total_liabilities", "equity",
       "accounts_receivable", "revenue", "operating_income"]


def to_num(v):
    """진단용 느슨한 숫자 변환. 'k'는 ×1000으로 본다. 정제 규칙이 아니다."""
    if isinstance(v, str):
        s = v.strip()
        mult = 1000 if s.lower().endswith("k") else 1
        return float(re.sub(r"[^\d.\-]", "", s)) * mult
    return float(v)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
    print(f"shape: {df.shape}, buyer_id 중복: {df.buyer_id.duplicated().sum()}")

    print("\n## 열별 타입·결측·고유값")
    for c in df.columns:
        types = df[c].map(lambda v: type(v).__name__).value_counts().to_dict()
        print(f"{c:22s} types={types} null={int(df[c].isna().sum())} nunique={df[c].nunique()}")

    print("\n## 표기 종류")
    for c in ["region", "payment_method", "oecd_crc", "currency"]:
        print(c, df[c].astype(str).value_counts().to_dict())
    print("oecd_crc '-' 국가:", sorted(df.loc[df.oecd_crc.astype(str) == "-", "country_code"].unique()))
    print("국가당 권역 수 최대:", df.groupby("country_code").region.nunique().max())

    print("\n## 금액 열의 문자열·소수 값")
    for c in AR:
        s = df.loc[df[c].map(lambda v: isinstance(v, str)), ["buyer_id", c]].values.tolist()
        f = df.loc[df[c].map(lambda v: isinstance(v, float)), ["buyer_id", c]].values.tolist()
        if s: print(c, "str:", s)
        if f: print(c, "float:", f)

    n = df[AR].map(to_num)
    diff = n.ar_balance - n[AR[1:]].sum(axis=1)
    bad = diff.abs() > 0.01
    print("\n## 에이징 합계 불일치 (ar_balance - 구간 합)")
    print(pd.DataFrame({"buyer_id": df.buyer_id[bad], "ar_balance": df.ar_balance[bad],
                        "구간합": n[AR[1:]].sum(axis=1)[bad], "차이": diff[bad]}).to_string(index=False))

    print("\n## 결측 패턴")
    print("avg_days_late_12m 결측 중 invoices_12m=0:",
          int((df.avg_days_late_12m.isna() & (df.invoices_12m == 0)).sum()), "/", int(df.avg_days_late_12m.isna().sum()))
    fin = df[FIN].astype(float)
    print("재무 7항목 전부 결측:", df.loc[fin.isna().all(axis=1), "buyer_id"].tolist())
    print("자본잠식(equity<0):", df.loc[fin.equity < 0, "buyer_id"].tolist())
    print("영업손실 수:", int((fin.operating_income < 0).sum()))

    print("\n## 정합성")
    print("late_inv > invoices:", df.loc[df.late_invoices_12m > df.invoices_12m, "buyer_id"].tolist())
    print("max_dpd>=91 vs ar_91p>0 일치:", bool(((df.max_dpd >= 91) == (n.ar_91p > 0)).all()))
    print("max_dpd>180:", df.loc[df.max_dpd > 180, ["buyer_id", "max_dpd"]].values.tolist())
    print("late_30d 분포:", df.late_30d.value_counts().to_dict())
    print("잔액>한도 (원통화 그대로 비교, USD 환산 전):", int((n.ar_balance > df.credit_limit_usd.astype(float)).sum()))


if __name__ == "__main__":
    main()
