"""2일차: buyers 시트 정제 — workbench/day2/rules/정제규칙.md 1–7칸을 코드로 옮김.

원본(data/checkpoints/)은 읽기만 한다.
출력: workbench/day2/outputs/d2_buyers_clean.csv, workbench/day2/outputs/dq_report.md
실행: uv run python scripts/clean_buyers.py
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path("data/checkpoints/d2_start.xlsx")
FX_DAILY = Path("data/checkpoints/fx_krw_daily.csv")
OUT = Path("workbench/day2/outputs")
REF = pd.Timestamp("2026-08-31")

AR = ["ar_balance", "ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
BUCKETS = AR[1:]
FIN = ["current_assets", "current_liabilities", "total_liabilities", "equity",
       "accounts_receivable", "revenue", "operating_income"]
FIN_MISSING_COLS = ["current_assets", "current_liabilities", "total_liabilities", "equity", "revenue"]
RATIOS = ["current_ratio", "debt_to_equity", "dso_buyer", "op_margin"]

# 1. 통화 — map_ccy 시트가 비어 있어 규칙 문서의 매핑을 그대로 옮김
CCY_MAP = {"USD": "USD", "usd": "USD", "US$": "USD", "EUR": "EUR", "euro": "EUR",
           "JPY": "JPY", "yen": "JPY", "CNY": "CNY", "RMB": "CNY"}
FX_DAILY_COL = {"USD": "usd_krw", "EUR": "eur_krw", "CNY": "cny_krw", "JPY": "jpy100_krw"}
FX_REF_CCY = {"USD": "USD", "EUR": "EUR", "CNY": "CNY", "JPY": "JPY100"}

OUT_COLS = ["buyer_id", "payment_method", "ccy_clean", "amt_num", "ar_balance_usd",
            "pct_current", "pct_ar_31p", "pct_91plus", "max_dpd", "avg_days_late",
            "late_ratio", "dpd_trend", "dispute_ratio", "current_ratio", "debt_to_equity",
            "dso_buyer", "op_margin", "fin_missing", "neg_equity", "country_risk",
            "crc_unclassified", "unit_flag", "fx_chg_30d", "fx_chg_30d_lag30", "late_30d"]


def to_num(v):
    """2. 숫자 변환 — 공백·콤마·통화문자 제거, 끝의 k는 ×1,000."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    if isinstance(v, str):
        s = v.strip()
        mult = 1000 if s.lower().endswith("k") else 1
        s = re.sub(r"(?i)k$", "", s)
        s = re.sub(r"[A-Za-z$,\s]", "", s)
        return float(s) * mult
    return float(v)


def safe_div(a, b):
    """분모가 0 또는 결측이면 NaN."""
    b = b.astype(float)
    return a.astype(float) / b.where(b != 0)


def rate_on(daily, col, when):
    """when 시점 환율. 휴일이면 직전 관측일."""
    return daily.loc[:when, col].iloc[-1]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    raw = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
    fx_ref = pd.read_excel(SRC, sheet_name="fx_at_ref")
    fx_ref = fx_ref[pd.to_datetime(fx_ref.ref_date) == REF].set_index("ccy")
    daily = pd.read_csv(FX_DAILY, parse_dates=["date"]).set_index("date").sort_index()
    df = raw.copy()

    # 1. 통화
    df["ccy_clean"] = df.currency.map(CCY_MAP)
    assert df.ccy_clean.notna().all(), f"매핑 안 된 통화: {df.loc[df.ccy_clean.isna(), 'currency'].unique()}"

    # 2. 숫자 변환
    for c in AR:
        df[c] = df[c].map(to_num)
    bucket_sum = df[BUCKETS].sum(axis=1)
    recon_bad = df.loc[(df.ar_balance - bucket_sum).abs() > 0.01, ["buyer_id", "ar_balance"]].assign(
        bucket_sum=bucket_sum)
    df["amt_num"] = df.ar_balance

    # 7. 환율 — 기준일 krw_close로 USD 환산 (JPY100은 ÷100)
    usd_krw = fx_ref.loc["USD", "krw_close"]
    per_unit_krw = {c: fx_ref.loc[FX_REF_CCY[c], "krw_close"] / (100 if c == "JPY" else 1) for c in CCY_MAP.values()}
    to_usd = df.ccy_clean.map(lambda c: per_unit_krw[c] / usd_krw)
    df["ar_balance_usd"] = df.amt_num * to_usd

    # 4. 단위 의심 — USD 환산 후 한도 × 10 초과 → unit_flag=1, ÷1,000
    limit = df.credit_limit_usd.astype(float)
    df["unit_flag"] = (df.ar_balance_usd > limit * 10).astype(int)
    unit_rows = df.loc[df.unit_flag == 1, ["buyer_id", "ccy_clean", "amt_num", "ar_balance_usd", "credit_limit_usd"]].copy()
    df.loc[df.unit_flag == 1, "amt_num"] = df.amt_num / 1000
    df["ar_balance_usd"] = (df.amt_num * to_usd).round(2)

    # 7. 환율 변화
    df["fx_chg_30d"] = df.ccy_clean.map(lambda c: fx_ref.loc[FX_REF_CCY[c], "chg_30d"])
    t30, t60 = REF - pd.Timedelta(days=30), REF - pd.Timedelta(days=60)
    lag = {c: round(rate_on(daily, col, t30) / rate_on(daily, col, t60) - 1, 4) for c, col in FX_DAILY_COL.items()}
    df["fx_chg_30d_lag30"] = df.ccy_clean.map(lag)

    # 채권 구성비 — 분모는 구간 잔액 합계(B141 'k' 반올림으로 잔액과 30 차이), 잔액 0이면 NaN
    df["pct_current"] = safe_div(df.ar_current, bucket_sum)
    df["pct_ar_31p"] = safe_div(df.ar_31_60 + df.ar_61_90 + df.ar_91p, bucket_sum)
    df["pct_91plus"] = safe_div(df.ar_91p, bucket_sum)

    # 결제 행태 — 인보이스 0건이면 NaN
    inv = df.invoices_12m.astype(float)
    df["avg_days_late"] = df.avg_days_late_12m.astype(float)
    df["late_ratio"] = safe_div(df.late_invoices_12m, inv)
    df["dispute_ratio"] = safe_div(df.dispute_cnt_12m, inv)
    df["dpd_trend"] = df.avg_dpd_last3m.astype(float) - df.avg_dpd_prev3m.astype(float)

    # 재무비율 (원값은 채우지 않음)
    fin = df[FIN].astype(float)
    df["neg_equity"] = (fin.equity <= 0).astype(int)  # 5. 자본잠식
    df["current_ratio"] = safe_div(fin.current_assets, fin.current_liabilities)
    df["debt_to_equity"] = safe_div(fin.total_liabilities, fin.equity).where(df.neg_equity == 0)
    df["dso_buyer"] = safe_div(fin.accounts_receivable, fin.revenue) * 365
    df["op_margin"] = safe_div(fin.operating_income, fin.revenue)
    df["fin_missing"] = fin[FIN_MISSING_COLS].isna().any(axis=1).astype(int)

    # 3. 결측 — 대체 전 150행 기준 중위수로 채움, 자본잠식 D/E는 그대로
    before_null = {c: int(df[c].isna().sum()) for c in RATIOS}
    medians = {c: float(df[c].median()) for c in RATIOS}
    silent_fill = {}
    for c in RATIOS:
        fill_mask = df[c].isna() & ~((c == "debt_to_equity") & (df.neg_equity == 1))
        silent_fill[c] = df.loc[fill_mask & (df.fin_missing == 0), "buyer_id"].tolist()
        df.loc[fill_mask, c] = medians[c]
    after_null = {c: int(df[c].isna().sum()) for c in RATIOS}

    # 6. 국가위험
    crc = df.oecd_crc.astype(str).str.strip()
    df["crc_unclassified"] = (crc == "-").astype(int)
    df["country_risk"] = pd.to_numeric(crc.replace("-", "0")).astype(int)

    df["max_dpd"] = df.max_dpd.astype(int)
    df["late_30d"] = df.late_30d.astype(int)
    for c in ["pct_current", "pct_ar_31p", "pct_91plus", "late_ratio", "dispute_ratio", "op_margin"]:
        df[c] = df[c].round(4)
    for c in ["dpd_trend", "current_ratio", "debt_to_equity", "dso_buyer"]:
        df[c] = df[c].round(2)

    out = df[OUT_COLS]
    assert len(out) == 150 and out.columns[0] == "buyer_id" and out.columns[-1] == "late_30d"
    assert out.buyer_id.is_unique
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "d2_buyers_clean.csv", index=False, encoding="utf-8-sig")

    write_report(raw, out, recon_bad, unit_rows, medians, before_null, after_null, silent_fill,
                 per_unit_krw, usd_krw, lag)
    print(f"저장: {OUT / 'd2_buyers_clean.csv'} {out.shape}, {OUT / 'dq_report.md'}")


def md_table(frame):
    cols = list(frame.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in frame.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(lines)


def write_report(raw, out, recon_bad, unit_rows, medians, before_null, after_null, silent_fill,
                 per_unit_krw, usd_krw, lag):
    str_amt = {c: int(raw[c].map(lambda v: isinstance(v, str)).sum()) for c in AR}
    L = ["# 데이터 품질 보고서 — buyers 정제 전·후", "",
         "- 입력: `data/checkpoints/d2_start.xlsx` (시트 buyers, 읽기 전용) · `data/checkpoints/fx_krw_daily.csv`",
         "- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py`",
         f"- 출력: `workbench/day2/outputs/d2_buyers_clean.csv` — {out.shape[0]}행 × {out.shape[1]}열", "",
         "## 1. 전·후 요약", "",
         "| 항목 | 정제 전 | 정제 후 |", "|---|---|---|",
         f"| 행 수 | {len(raw)} | {len(out)} |",
         f"| 통화 표기 종류 | {raw.currency.nunique()} ({', '.join(raw.currency.value_counts().index)}) | "
         f"{out.ccy_clean.nunique()} ({', '.join(f'{k} {v}' for k, v in out.ccy_clean.value_counts().items())}) |",
         f"| 금액 열의 문자열 값 | {sum(str_amt.values())} ({', '.join(f'{k} {v}' for k, v in str_amt.items() if v)}) | 0 |",
         f"| oecd_crc `\"-\"` | {int((raw.oecd_crc.astype(str) == '-').sum())} | 0 (`crc_unclassified=1` {int(out.crc_unclassified.sum())}건) |",
         f"| 단위 오류 의심 | 판정 불가(통화 혼재) | `unit_flag=1` {int(out.unit_flag.sum())}건 |",
         f"| 재무 결측 플래그 | 없음 | `fin_missing=1` {int(out.fin_missing.sum())}건 |",
         f"| 자본잠식 | 표시 없음 | `neg_equity=1` {int(out.neg_equity.sum())}건 |", "",
         "## 2. 잔액과 구간 합계 대조 (숫자 변환 직후)", "",
         md_table(recon_bad), "",
         "## 3. 단위 의심 처리 (USD 환산 후 잔액 > 한도 × 10)", "",
         md_table(unit_rows.assign(ar_balance_usd=unit_rows.ar_balance_usd.round(0))), "",
         "→ `amt_num` ÷ 1,000 후 USD 재환산.", "",
         "## 4. 결측 대체 (비율 열, 대체 전 150행 중위수)", "",
         "| 열 | 중위수 | 대체 전 빈칸 | 대체 후 빈칸 | 채웠는데 fin_missing=0 |", "|---|---|---|---|---|"]
    for c in RATIOS:
        L.append(f"| {c} | {medians[c]:.4f} | {before_null[c]} | {after_null[c]} | {len(silent_fill[c])} |")
    L += ["", "`debt_to_equity` 대체 후 빈칸 = 자본잠식 행(채우지 않음).", ""]
    for c in RATIOS:
        if silent_fill[c]:
            L.append(f"- **확인 필요** `{c}`: 중위수로 채웠지만 `fin_missing=0` → {', '.join(silent_fill[c])}")
    L += ["",
          "## 5. 환율 (기준일 2026-08-31)", "",
          "| 통화 | KRW/단위 | USD 환산 계수 | fx_chg_30d | fx_chg_30d_lag30 |", "|---|---|---|---|---|"]
    fx_chg = out.groupby("ccy_clean").fx_chg_30d.first()
    for c in ["USD", "EUR", "CNY", "JPY"]:
        L.append(f"| {c} | {per_unit_krw[c]:.4f} | {per_unit_krw[c] / usd_krw:.6f} | {fx_chg[c]} | {lag[c]} |")
    L += ["", "lag30 = (기준일−30일 환율 ÷ 기준일−60일 환율) − 1, 휴일이면 직전 관측일.", "",
          "## 6. 정제 후 남은 빈칸 (의도된 것)", "",
          "| 열 | 빈칸 | 이유 |", "|---|---|---|"]
    reasons = {"pct_current": "매출채권 잔액 0 (분모 0)", "pct_ar_31p": "매출채권 잔액 0", "pct_91plus": "매출채권 잔액 0",
               "avg_days_late": "12개월 인보이스 0건", "late_ratio": "12개월 인보이스 0건",
               "dispute_ratio": "12개월 인보이스 0건", "dpd_trend": "최근·직전 3개월 중 결제기일 도래 건 없음",
               "debt_to_equity": "자본잠식 (규칙 5)"}
    for c in OUT_COLS:
        n = int(out[c].isna().sum())
        if n:
            L.append(f"| {c} | {n} | {reasons.get(c, '확인 필요')} |")
    (OUT / "dq_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
