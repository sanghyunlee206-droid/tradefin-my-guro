# d1 · Halden Industrial Supplies Ltd.(가상) — 대금 지급 위험 신호 점검

- 원천: `data/day1/reports/halden_fictional_annual_report.md` (가상 · 교육용, FY2026 = 2025-07-01 ~ 2026-06-30)
- 관점: 한국 수출기업이 이 바이어에게 **60일 O/A(사후송금)** 로 수출 중. 결정은 사람이 한다.
- 비율 계산 코드: `scripts/d1_halden_ratios.py` (단위 £'000, 실행 `uv run python scripts/d1_halden_ratios.py`)
- 작성 기준일: 2026-11-30 (감사보고서일 2026-09-24 이후의 상황은 보고서에 없으므로 **확인 필요**)

## 1. 체크리스트 8개 유형 점검

| # | 유형 | 판정 | 심각도 |
|---|---|---|---|
| 1 | 계속기업 불확실성 | 해당 — 감사인 '중요한 불확실성' 강조 | **상** |
| 2 | 유동성 부족 | 해당 — 현금 급감, 당좌비율 0.73, 최저 여유 £0.9m | **상** |
| 3 | 차입 약정 위반 | 해당 — 레버리지 약정 위반, 조건부 면제 | **상** |
| 4 | 차입 만기 | 해당 — RCF 2027-03-31 만기, 연장 미합의 | **상** |
| 5 | 매출 감소·영업손실 | 해당 — 매출 -7.0%, 영업손실 £0.9m | **중** |
| 6 | 자본잠식 | **명시되지 않음** (자본총계 £21.1m > 자본금 £2.0m, 잠식 없음. 자본 -7.7% 감소만 있음) | 하 |
| 7 | 결제조건 변경 | 해당 — 공급사 60→90일, L/C→O/A 전환, SCF 한도 축소 | **상** |
| 8 | 구조조정 | **명시되지 않음** ("decisive action on costs"라는 표현만 있고 구조조정 계획·비용 기재 없음. 관리비는 오히려 +3.7%) | 하 |

## 2. 위험 신호 표

| 신호 | 원문 인용 | 위치 | 심각도 |
|---|---|---|---|
| ① 계속기업 중요한 불확실성 (감사인) | "these events or conditions, along with the other matters set out in note 2, indicate that a material uncertainty exists that may cast significant doubt on the Company's ability to continue as a going concern." | [H5] p.14 | 상 |
| ① 계속기업 가정의 전제 3개 | "The forecasts assume that the revolving credit facility, which expires on 31 March 2027, is renewed on similar terms, that the Company meets the minimum EBITDA covenant at 31 December 2026 and that current supplier payment terms are maintained." | [H8] 주석 2, p.21 | 상 |
| ② 유동성 여유 최저점 | "In the base case the Company operates within its facilities, with minimum headroom of £0.9 million in November 2026." | [H8] 주석 2, p.21 | 상 |
| ② 현금 감소 | "Cash and cash equivalents \| 1,140 \| 2,860" | [H7] p.19 | 상 |
| ② 공급망금융(SCF) 한도 축소 | "the bank reduced the programme limit from £10.0 million to £3.0 million with effect from 1 August 2026." | [H8] 주석 16, p.31 | 상 |
| ③ 레버리지 약정 위반 | "At the 31 March 2026 quarterly test date the Company did not meet its leverage covenant." | [H3] p.5 | 상 |
| ③ 면제 조건 (한도 축소·금리 인상·EBITDA 약정) | "(i) the facility limit was reduced from £15.0 million to £11.0 million; (ii) the margin increased from 2.25% to 3.75% over SONIA; (iii) until the facility is refinanced, the leverage covenant is replaced by a minimum EBITDA covenant of £2.5 million for the twelve months to 31 December 2026" | [H8] 주석 15, p.30 | 상 |
| ③ 하방 시나리오 시 재위반 | "In a reasonably possible downside scenario, in which revenue is 5% below the base case, the Company would not meet the minimum EBITDA covenant at 31 December 2026 and would require a further waiver from the bank." | [H8] 주석 2, p.21 | 상 |
| ④ RCF 만기·연장 미합의 | "The facility expires on 31 March 2027. Discussions on a renewal have commenced, but no terms had been agreed at the date of approval of these financial statements." | [H8] 주석 15, p.30 | 상 |
| ④ 담보 — 전 자산 은행 담보 | "secured by a fixed and floating charge over all of the Company's assets." | [H8] 주석 15, p.30 | 상 |
| ⑤ 매출 감소 | "Revenue was £86.4 million (2025: £93.0 million), a decrease of 7.0%" | [H1] p.3 | 중 |
| ⑤ 영업손실 전환 | "we reported an operating loss of £0.9 million (2025: operating profit of £3.5 million)." | [H1] p.3 | 중 |
| ⑤ 매출총이익률 하락 | "Gross margin was 20.4% (2025: 23.0%)" | [H1] p.3 | 중 |
| ⑦ 공급사 결제조건 연장 · L/C→O/A | "extending standard payment terms from 60 to 90 days from the bill of lading date and replacing documentary letters of credit with open account terms for suppliers representing approximately 35% of our purchases." | [H3] p.5 | 상 |
| ⑦ 연장 조건이 SCF 조기지급에 묶임 | "Certain suppliers agreed to extended payment terms on the basis that early payment would be available under the programme." | [H8] 주석 16, p.31 | 상 |
| ⑦ 매입채무회전일수 증가 | "Creditor days increased to 88 (2025: 62)." | [H3] p.5 | 상 |
| ⑦ 최대 고객 90일로 결제 연장 | "mainly reflecting the move of our largest customer to 90-day payment terms from January 2026" | [H3] p.5 | 중 |
| (기타) 고객 집중 | "Our largest customer accounted for 31% of revenue (2025: 24%) and our three largest customers for 52% (2025: 44%)." | [H4] p.7 | 중 |
| (기타) 매출채권 연체 증가 | "Trade receivables more than 60 days past due were £2.6 million (2025: £0.9 million)." | [H8] 주석 13, p.28 | 중 |
| (기타) 배당 금지 | "(iv) no dividends may be paid until the facility is refinanced." | [H8] 주석 15, p.30 | 하 |

## 3. 핵심 비율 (계산식 · 코드 `scripts/d1_halden_ratios.py`)

| 지표 | 계산식 (£'000) | FY2026 | FY2025 |
|---|---|---:|---:|
| 매출 증감률 | (86,420 − 92,950) ÷ 92,950 | −7.0% | — |
| 매출총이익률 | 매출총이익 ÷ 매출 | 20.4% | 23.0% |
| 영업이익률 | 영업손익 ÷ 매출 | −1.1% | 3.8% |
| 유동비율 | 유동자산 ÷ 유동부채 = 40,500 ÷ 28,920 | 1.40x | 2.37x |
| 당좌비율 | (유동자산 − 재고) ÷ 유동부채 = 21,050 ÷ 28,920 | **0.73x** | 1.16x |
| 현금 ÷ 유동부채 | 1,140 ÷ 28,920 | 3.9% | 17.4% |
| 순차입금 ÷ EBITDA | (8,370 − 1,140) ÷ 1,100 | **6.6x** (약정 3.0x) | 1.1x |
| EBITDA ÷ 금융비용 | 1,100 ÷ 1,240 | **0.89x** | 5.61x |
| EBITDA 약정 부족분 | 2,500 − 1,100 | £1.4m (+127% 필요) | — |
| RCF 잔여 한도 | 11,000 − 8,370 | £2.6m | — |
| SCF 사용액 ÷ 매입채무 | 7,600 ÷ 16,580 | 45.8% | — |
| SCF 한도 초과분 | 7,600 − 3,000 | **£4.6m** | — |
| 60일 초과 연체 ÷ 매출채권 | 2,600 ÷ 18,700 | 13.9% | 6.0% |
| 매출채권 / 매입채무 회전일수 | 채권 ÷ 매출 × 365 / 채무 ÷ 매출원가 × 365 | 79일 / 88일 | 59일 / 62일 |
| 운전자본 효과 제외 영업CF | 1.9 − 4.4 (£m) | **−£2.5m** | — |

> EBITDA 약정 기간(2026-01 ~ 2026-12)은 FY2026(2025-07 ~ 2026-06)과 6개월만 겹친다. 실제 진행 실적은 보고서에 없으므로 **확인 필요**.

## 4. 안심 요소 표

| 안심 요소 | 원문 인용 | 위치 | 한계 (반론) |
|---|---|---|---|
| 모회사 £4.0m 증자 | "Altmoor Holdings Ltd, the Company's parent company, subscribed £4.0 million in cash for 4,000,000 new ordinary shares" | [H8] 주석 24, p.34 | 이미 base case에 반영된 상태에서도 최저 여유가 £0.9m. SCF 축소분 £4.6m보다 작다 |
| 감사의견 적정 | "Our opinion is not modified in respect of this matter." | [H5] p.14 | 적정의견은 '회계처리가 맞다'는 뜻이지 '지급능력이 있다'는 뜻이 아니다 |
| 은행이 약정 위반 면제 | "On 12 May 2026 the bank agreed to waive the covenant breach for the March and June 2026 test dates" | [H3] p.5 | 대가로 한도 -£4.0m, 금리 +1.5%p. 은행은 노출을 줄이는 중 |
| 자본잠식 없음 | "Net assets \| 21,110 \| 22,880" | [H7] p.19 | 담보권이 은행에 있어 무담보 채권자인 수출기업 회수에는 직접 도움이 적다 |
| 영업현금흐름 플러스 | "Net cash generated from operating activities was £1.9 million (2025: £4.6 million), of which working capital initiatives contributed £4.4 million." | [H3] p.5 | 공급사 지급을 늦춰 만든 현금. 이를 빼면 −£2.5m |
| 매출채권 91% 신용보험 | "91% of gross trade receivables (2025: 89%) were covered by trade credit insurance with Arcbridge Credit Insurance Ltd." | [H8] 주석 13, p.28 | Halden의 고객 위험을 줄일 뿐, 수출기업이 Halden에 갖는 채권은 보호하지 않는다 |
| 경영진의 연장 기대 | "The directors nevertheless have a reasonable expectation that the facility will be renewed" | [H8] 주석 2, p.21 | 경영진의 기대일 뿐 합의된 조건은 없다 |

## 5. 수출기업 관점의 해석

1. **계속기업 전제가 우리와 같은 공급사에 걸려 있다.** 주석 2는 "current supplier payment terms are maintained"를 전제로 하는데, 주석 16은 공급사들이 90일 연장을 SCF 조기지급을 조건으로 받아들였고 그 SCF 한도가 2026-08-01부터 £10.0m → £3.0m로 줄었다고 쓴다. 감사보고서(09-24)보다 먼저 일어난 일인데도 전제가 유지된다고 가정했다. 공급사가 조건 환원을 요구하면 최대 £4.6m 압박이 생기고, 이는 최저 여유 £0.9m를 크게 넘는다.
2. **일정이 60일 O/A 만기와 겹친다.** 오늘(2026-11-30) 선적분의 만기는 대략 2027-01 말로, EBITDA 약정 시험일(2026-12-31) **이후**다. 2027-01 말 이후 선적분은 RCF 만기(2027-03-31) **이후**에 만기가 온다.
3. **회수 순위가 불리하다.** 전 자산에 은행의 고정·유동 담보가 설정되어 있어, 부도 시 무담보 O/A 채권의 회수율은 낮을 가능성이 크다(구체 회수율은 **확인 필요**).
4. **우리도 90일 연장 요청 대상일 수 있다.** 매입의 약 60%가 한국·일본·대만이고, 35%가 L/C에서 O/A로 바뀌었다. 우리가 그 '주요 공급사'에 속하는지는 **확인 필요**.

### 사람이 판단할 때 검토할 선택지 (결정 아님)

| 선택지 | 내용 |
|---|---|
| 노출 한도 축소 | 미결제 O/A 잔액 상한을 낮추고, RCF 만기(2027-03-31)를 넘는 만기의 선적은 별도 승인 |
| 보험 · 보증 | 단기수출보험 인수 가능 여부·한도 조회 (보험사 판단 **확인 필요**) |
| 결제조건 전환 | 신규 주문은 L/C, 선수금 일부, 또는 모회사(Altmoor) 지급보증 요청 |
| 모니터링 | 2026-12-31 약정 시험 결과, RCF 연장 합의 여부, 실제 지급일 지연 여부를 월 단위 점검 |

## 6. 세 줄 요약

1. 감사인이 **계속기업 중요한 불확실성**을 명시했고, 그 전제(RCF 연장 · 2026-12 EBITDA 약정 충족 · 공급사 조건 유지) 세 개 모두 보고서 시점에 확보되지 않았다.
2. 레버리지 약정을 이미 위반(순차입금/EBITDA 6.6x vs 3.0x)했고, EBITDA를 £1.1m → £2.5m로 두 배 이상 올려야 하며, 공급사 결제를 늘려 버틴 유동성(SCF £7.6m)이 한도 £3.0m로 잘렸다.
3. 증자 £4.0m · 적정의견 · 자본잠식 없음은 안심 요소이나 위 위험을 덮지 못한다. 현 조건(무담보 60일 O/A) 그대로 계속하기에는 근거가 약하며, 노출 축소·보험·조건 전환을 사람이 검토해야 한다.
