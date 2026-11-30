"""1일차: 바이어 원본(d1_buyers_raw.xlsx) 품질 진단 — 읽기 전용, 값을 고치지 않는다.

실행: uv run python scripts/d1_quality_diag.py
결과 숫자는 workbench/day1/outputs/d1_quality_report.md 작성 근거로 쓴다.
"""
import re
import sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
SRC = "data/day1/d1_buyers_raw.xlsx"
DICT = "data/data_dictionary.xlsx"

df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
print(f"행 {len(df)} · 열 {df.shape[1]} · buyer_id 고유 {df['buyer_id'].nunique()}")

# ---------- 1) 열별 프로파일 ----------
print("\n## 열별 프로파일")
for c in df.columns:
    s = df[c]
    types = s.map(lambda v: "NaN" if pd.isna(v) else type(v).__name__).value_counts().to_dict()
    blank = s.map(lambda v: isinstance(v, str) and v.strip() == "").sum()
    ws = s.map(lambda v: isinstance(v, str) and v != v.strip()).sum()
    print(f"{c}: 결측(NaN) {s.isna().sum()} · 빈문자 {blank} · 앞뒤공백 {ws} · 고유 {s.nunique()} · 파이썬형 {types}")

# ---------- 2) 중복 ----------
print("\n## 중복")
full_dup = df[df.duplicated(keep=False)]
print("완전 중복 행(엑셀 행번호=인덱스+2):")
print(full_dup.assign(excel_row=full_dup.index + 2)[["excel_row", "buyer_id", "buyer_name", "ar_balance"]].to_string())
id_dup = df[df.duplicated("buyer_id", keep=False)].sort_values("buyer_id")
print("buyer_id 중복:")
print(id_dup.assign(excel_row=id_dup.index + 2)[["excel_row", "buyer_id", "buyer_name", "since_date", "ar_balance"]].to_string())
# 중복 id 쌍에서 값이 다른 열
for bid, g in id_dup.groupby("buyer_id"):
    diff = [c for c in df.columns if g[c].astype(str).nunique() > 1]
    print(f"  {bid}: 값이 다른 열 {diff}")
name_dup = df.drop_duplicates()
name_dup = name_dup[name_dup.duplicated("buyer_name", keep=False)]
print("같은 이름·다른 ID:")
print(name_dup[["buyer_id", "buyer_name", "country", "since_date"]].to_string())

# ---------- 3) 숫자 열에 들어간 글자 ----------
NUM_COLS = ["ar_balance", "max_dpd_days", "overdue_amount", "pay_score", "oecd_crc",
            "revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025",
            "dso_fy2025", "op_margin_fy2025"]
print("\n## 숫자 열의 문자열 값")
for c in NUM_COLS:
    st = df[c][df[c].map(lambda v: isinstance(v, str))]
    if len(st):
        print(f"{c}: {len(st)}건")
        for i, v in st.items():
            print(f"   행{i + 2} {df.at[i, 'buyer_id']} {v!r} (통화 {df.at[i, 'ar_currency']})")
    flt = df[c][df[c].map(lambda v: isinstance(v, float) and not pd.isna(v) and v != int(v))]
    if c in ("ar_balance", "overdue_amount", "max_dpd_days", "pay_score") and len(flt):
        print(f"   {c} 소수점 값: {[(df.at[i,'buyer_id'], v) for i, v in flt.items()]}")

# ---------- 4) 날짜 형식 ----------
print("\n## since_date 형식")
PATS = [
    ("YYYY-MM-DD", r"^\d{4}-\d{2}-\d{2}$"),
    ("YYYY.M.D", r"^\d{4}\.\d{1,2}\.\d{1,2}$"),
    ("DD/MM/YYYY 또는 MM/DD/YYYY", r"^\d{2}/\d{2}/\d{4}$"),
    ("Mon D YYYY", r"^[A-Z][a-z]{2} \d{1,2} \d{4}$"),
]
def fmt(v):
    if not isinstance(v, str):
        return f"비문자({type(v).__name__})"
    for name, p in PATS:
        if re.match(p, v.strip()):
            return name
    return "기타"
f = df["since_date"].map(fmt)
for name, g in df.groupby(f):
    print(f"{name}: {len(g)}건 예 {g['since_date'].head(3).tolist()}")
sl = df["since_date"][f == "DD/MM/YYYY 또는 MM/DD/YYYY"]
a, b = sl.str[:2].astype(int), sl.str[3:5].astype(int)
print(f"  슬래시형: 앞자리>12 {int((a > 12).sum())}건 · 뒷자리>12 {int((b > 12).sum())}건 · 둘 다 ≤12(모호) {int(((a <= 12) & (b <= 12)).sum())}건")
print(f"  모호 예: {sl[(a <= 12) & (b <= 12)].head(5).tolist()}")
# 시험 파싱(진단용, 저장 안 함)
def try_parse(v):
    k = fmt(v)
    if k == "YYYY-MM-DD": return pd.to_datetime(v, format="%Y-%m-%d")
    if k == "YYYY.M.D": return pd.to_datetime(v, format="%Y.%m.%d")
    if k.startswith("DD/MM"): return pd.to_datetime(v, format="%d/%m/%Y")
    if k == "Mon D YYYY": return pd.to_datetime(v, format="%b %d %Y")
    return pd.NaT
d = df["since_date"].map(try_parse)
print(f"  시험 파싱(슬래시=DD/MM 가정) 범위 {d.min().date()} ~ {d.max().date()} · 기준일(2026-09-30) 이후 {(d > '2026-09-30').sum()}건")

# ---------- 5) 범주 열 표기 ----------
print("\n## 범주 열")
for c in ["country", "ar_currency", "payment_terms_raw", "oecd_crc", "ksure_insured", "buyer_type", "segment", "industry"]:
    print(c, df[c].astype(str).value_counts().to_dict())

pm = pd.read_excel(DICT, sheet_name="payment_terms_map", header=2)
known = set(pm["raw_upper"].dropna().astype(str))
up = df["payment_terms_raw"].astype(str).str.strip().str.upper()
unk = df.loc[~up.isin(known), "payment_terms_raw"]
print(f"\npayment_terms_raw 원천 표기 {df['payment_terms_raw'].nunique()}종 · TRIM+UPPER 후 {up.nunique()}종")
print(f"코드표(payment_terms_map)에 없는 표기 {len(unk)}건: {unk.value_counts().to_dict()}")
ws = df["payment_terms_raw"][df["payment_terms_raw"].map(lambda v: v != v.strip())]
print(f"앞뒤 공백 {len(ws)}건: {ws.map(repr).tolist()}")
amb = df["payment_terms_raw"][up.isin(["TT", "T/T"])]
print(f"'TT'·'T/T' 단독 표기 {len(amb)}건(코드표는 TT_ADV로 매핑 — 사후송금일 가능성 확인 필요)")

# ---------- 6) 열 간 일관성 ----------
print("\n## 열 간 일관성")
cmap = df.groupby("country_code")["country"].unique()
for k, v in cmap.items():
    if len(v) > 1:
        print(f"  {k}: {list(v)}")
print("country_code별 oecd_crc:", df.groupby("country_code")["oecd_crc"].unique().map(list).to_dict())
print("segment × buyer_type:", pd.crosstab(df["segment"], df["buyer_type"]).to_dict())
print("industry 결측 행:", df.loc[df["industry"].isna(), ["buyer_id", "segment", "buyer_type", "buyer_name"]].values.tolist())
print("public_agency인데 segment≠public:", df.loc[(df["industry"] == "public_agency") & (df["segment"] != "public"), "buyer_id"].tolist())

num = lambda s: pd.to_numeric(s, errors="coerce")
ar, od, dpd = num(df["ar_balance"]), num(df["overdue_amount"]), num(df["max_dpd_days"])
print("overdue > ar_balance:", df.loc[od > ar, ["buyer_id", "ar_balance", "overdue_amount"]].values.tolist())
print("dpd>0인데 overdue=0:", df.loc[(dpd > 0) & (od == 0), ["buyer_id", "max_dpd_days", "overdue_amount"]].values.tolist())
print("dpd=0인데 overdue>0:", df.loc[(dpd == 0) & (od > 0), ["buyer_id", "max_dpd_days", "overdue_amount"]].values.tolist())
print("ar_balance=0인데 overdue>0:", df.loc[(ar == 0) & (od > 0), ["buyer_id"]].values.ravel().tolist())
print("ar_balance 상위 5:", df.assign(a=ar).nlargest(5, "a")[["buyer_id", "ar_balance", "ar_currency", "revenue_usd_fy2025"]].values.tolist())
print("ar_balance 결측 행:", df.loc[df["ar_balance"].isna(), ["buyer_id", "overdue_amount", "max_dpd_days"]].values.tolist())
cur_by_cc = df.groupby("country_code")["ar_currency"].unique().map(list)
print("국가별 통화:", cur_by_cc.to_dict())

print("\n## 재무 수치 범위")
for c in ["revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025", "pay_score"]:
    x = num(df[c])
    print(f"{c}: min {x.min()} · max {x.max()} · 음수 {(x < 0).sum()} · NaN {x.isna().sum()}")
print("D/E 음수:", df.loc[num(df["debt_to_equity_fy2025"]) < 0, ["buyer_id", "debt_to_equity_fy2025"]].values.tolist())
print("dso 정수형:", df.loc[df["dso_fy2025"].map(lambda v: isinstance(v, int)), ["buyer_id", "dso_fy2025"]].values.tolist())
nr = df["fin_summary_text"].str.contains("not received", na=False)
print(f"재무제표 미수령 문장 {nr.sum()}건 · 이 중 revenue NaN {df.loc[nr, 'revenue_usd_fy2025'].isna().sum()}건")
print("revenue NaN인데 미수령 문장 아님:", df.loc[df["revenue_usd_fy2025"].isna() & ~nr, ["buyer_id", "fin_summary_text"]].values.tolist())
# 요약문 매출 vs 수치
m = df["fin_summary_text"].str.extract(r"USD ([\d.]+)M")[0].astype(float) * 1e6
rv = num(df["revenue_usd_fy2025"])
gap = ((m - rv).abs() / rv) > 0.01
print("요약문 매출과 revenue 1% 넘게 차이:", df.loc[gap, ["buyer_id", "revenue_usd_fy2025", "fin_summary_text"]].values.tolist())
neg = df["fin_summary_text"].str.contains("equity is negative", na=False)
print("자본 음수 문장인데 D/E≥0:", df.loc[neg & (num(df["debt_to_equity_fy2025"]) >= 0), "buyer_id"].tolist())
