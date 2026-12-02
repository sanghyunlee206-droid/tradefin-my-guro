# 데이터 품질 보고서 — buyers 정제 전·후

- 입력: `data/checkpoints/d2_start.xlsx` (시트 buyers, 읽기 전용) · `data/checkpoints/fx_krw_daily.csv`
- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py`
- 출력: `workbench/day2/outputs/d2_buyers_clean.csv` — 150행 × 25열

## 1. 전·후 요약

| 항목 | 정제 전 | 정제 후 |
|---|---|---|
| 행 수 | 150 | 150 |
| 통화 표기 종류 | 9 (USD, EUR, US$, usd, JPY, CNY, euro, RMB, yen) | 4 (USD 110, EUR 23, JPY 10, CNY 7) |
| 금액 열의 문자열 값 | 13 (ar_balance 9, ar_current 2, ar_1_30 2) | 0 |
| oecd_crc `"-"` | 57 | 0 (`crc_unclassified=1` 57건) |
| 단위 오류 의심 | 판정 불가(통화 혼재) | `unit_flag=1` 1건 |
| 재무 결측 플래그 | 없음 | `fin_missing=1` 47건 |
| 자본잠식 | 표시 없음 | `neg_equity=1` 2건 |

## 2. 잔액과 구간 합계 대조 (숫자 변환 직후)

| buyer_id | ar_balance | bucket_sum |
|---|---|---|
| B072 | 8320000.0 | 8320.0 |
| B141 | 47000.0 | 47030.0 |

## 3. 단위 의심 처리 (USD 환산 후 잔액 > 한도 × 10)

| buyer_id | ccy_clean | amt_num | ar_balance_usd | credit_limit_usd |
|---|---|---|---|---|
| B072 | EUR | 8320000.0 | 9665368.0 | 10000 |

→ `amt_num` ÷ 1,000 후 USD 재환산.

## 4. 결측 대체 (비율 열, 대체 전 150행 중위수)

| 열 | 중위수 | 대체 전 빈칸 | 대체 후 빈칸 | 채웠는데 fin_missing=0 |
|---|---|---|---|---|
| current_ratio | 1.4218 | 39 | 0 | 0 |
| debt_to_equity | 1.4579 | 36 | 2 | 0 |
| dso_buyer | 66.4395 | 39 | 0 | 14 |
| op_margin | 0.0654 | 37 | 0 | 14 |

`debt_to_equity` 대체 후 빈칸 = 자본잠식 행(채우지 않음).

- **확인 필요** `dso_buyer`: 중위수로 채웠지만 `fin_missing=0` → B011, B012, B019, B021, B039, B088, B105, B109, B116, B121, B127, B128, B130, B134
- **확인 필요** `op_margin`: 중위수로 채웠지만 `fin_missing=0` → B011, B017, B025, B040, B045, B061, B089, B097, B107, B127, B130, B140, B144, B145

## 5. 환율 (기준일 2026-08-31)

| 통화 | KRW/단위 | USD 환산 계수 | fx_chg_30d | fx_chg_30d_lag30 |
|---|---|---|---|---|
| USD | 1368.2500 | 1.000000 | -0.0477 | -0.0658 |
| EUR | 1589.5000 | 1.161703 | -0.0396 | -0.06 |
| CNY | 203.6200 | 0.148818 | -0.0433 | -0.0606 |
| JPY | 8.5655 | 0.006260 | -0.0512 | -0.0556 |

lag30 = (기준일−30일 환율 ÷ 기준일−60일 환율) − 1, 휴일이면 직전 관측일.

## 6. 정제 후 남은 빈칸 (의도된 것)

| 열 | 빈칸 | 이유 |
|---|---|---|
| pct_current | 51 | 매출채권 잔액 0 (분모 0) |
| pct_ar_31p | 51 | 매출채권 잔액 0 |
| pct_91plus | 51 | 매출채권 잔액 0 |
| avg_days_late | 11 | 12개월 인보이스 0건 |
| late_ratio | 11 | 12개월 인보이스 0건 |
| dpd_trend | 55 | 최근·직전 3개월 중 결제기일 도래 건 없음 |
| dispute_ratio | 11 | 12개월 인보이스 0건 |
| debt_to_equity | 2 | 자본잠식 (규칙 5) |
