"""1일차 A-2: Halden(가상) 연차보고서 재무비율 계산.

원천: data/day1/reports/halden_fictional_annual_report.md  [H2][H6][H7][H8]
단위: £'000 (재무표 그대로). 숫자는 보고서에서 손으로 옮겼다.
실행: uv run python scripts/d1_halden_ratios.py
"""

# --- [H6] 손익계산서 ---
rev = {"2026": 86_420, "2025": 92_950}
cogs = {"2026": 68_790, "2025": 71_570}
gp = {"2026": 17_630, "2025": 21_380}
op = {"2026": -920, "2025": 3_500}
fin_cost = {"2026": 1_240, "2025": 980}
net = {"2026": -1_770, "2025": 1_890}

# --- [H7] 재무상태표 ---
inv = {"2026": 19_450, "2025": 19_860}
tr = {"2026": 18_700, "2025": 14_940}
cash = {"2026": 1_140, "2025": 2_860}
ca = {"2026": 40_500, "2025": 39_000}
tp = {"2026": 16_580, "2025": 12_160}
cl = {"2026": 28_920, "2025": 16_450}
tl = {"2026": 34_070, "2025": 31_770}
eq = {"2026": 21_110, "2025": 22_880}
share_cap = 2_000
bank = {"2026": 8_370, "2025": 9_000}
intang = 3_960

# --- [H2] KPI / [H8] 주석 ---
ebitda = {"2026": 1_100, "2025": 5_500}  # £m → £'000
min_ebitda_cov = 2_500  # 주석 15 (iii)
facility_limit = 11_000  # 주석 15 (i), 15,000 → 11,000
scf_used = 7_600  # 주석 16
scf_limit_new = 3_000  # 주석 16, 2026-08-01부터
overdue_60 = {"2026": 2_600, "2025": 900}  # 주석 13
equity_injection = 4_000  # 주석 24


def pct(a, b):
    return a / b * 100


rows = []
for y in ("2026", "2025"):
    nd = bank[y] - cash[y]
    rows.append((y, {
        "매출 증감률 %": pct(rev["2026"] - rev["2025"], rev["2025"]) if y == "2026" else None,
        "매출총이익률 %": pct(gp[y], rev[y]),
        "영업이익률 %": pct(op[y], rev[y]),
        "순이익률 %": pct(net[y], rev[y]),
        "유동비율 x": ca[y] / cl[y],
        "당좌비율 x": (ca[y] - inv[y]) / cl[y],
        "현금/유동부채 %": pct(cash[y], cl[y]),
        "부채비율(총부채/자본) x": tl[y] / eq[y],
        "순차입금(리스 제외) £k": nd,
        "순차입금/EBITDA x": nd / ebitda[y],
        "EBITDA/금융비용 x": ebitda[y] / fin_cost[y],
        "매출채권회전일수": tr[y] / rev[y] * 365,
        "매입채무회전일수": tp[y] / cogs[y] * 365,
        "60일 초과 연체/매출채권 %": pct(overdue_60[y], tr[y]),
        "자본/자본금 x": eq[y] / share_cap,
    }))

for y, r in rows:
    print(f"== FY{y} ==")
    for k, v in r.items():
        if v is not None:
            print(f"  {k:<24} {v:,.2f}")

print("== 추가 계산 (FY2026) ==")
print(f"  매입채무 증가율 %            {pct(tp['2026'] - tp['2025'], tp['2025']):.1f}")
print(f"  자본총계 감소율 %            {pct(eq['2026'] - eq['2025'], eq['2025']):.1f}")
print(f"  한도 잔여(11,000-8,370) £k   {facility_limit - bank['2026']:,}")
print(f"  EBITDA 약정 부족분 £k        {min_ebitda_cov - ebitda['2026']:,}")
print(f"  EBITDA 필요 증가율 %         {pct(min_ebitda_cov - ebitda['2026'], ebitda['2026']):.0f}")
print(f"  SCF 사용액/매입채무 %        {pct(scf_used, tp['2026']):.1f}")
print(f"  SCF 한도 초과분(7.6-3.0) £k  {scf_used - scf_limit_new:,}")
print(f"  유형순자산(자본-무형) £k     {eq['2026'] - intang:,}")
print(f"  운전자본 제외 영업CF £m      {1.9 - 4.4:.1f}")
