# VM-Hub

국내 · 미국 시장과 매크로, 뉴스를 매일 정리해 **아침 08:00 · 마감 16:30에 텔레그램 리포트 한 편**으로 보내는 도구.
네 역할이 자료를 정리하면 1 코어가 검증된 규칙으로 판단해 리포트를 만든다. 자동 주문은 없고 매매 결정은 사람이 한다.

```
2 국내 시장 ─┐
3 해외 시장 ─┤   exchange/{역할}/{날짜}/summary.json · summary.md
4 매크로   ─┤ ──────────────────────────────────────────────▶  1 코어: 판단(검증된 규칙만) → 리포트(페이지 + 텔레그램)
5 뉴스     ─┘                                                    새 지표 · 아이디어 → VM-SPC_Core 세션에 검증 요청 → 등급
```

문서 읽는 순서: 이 파일(구조 · 데이터 지도) → `CLAUDE.md`(공통 작업 지침 · 예약) → `exchange\README.md`(주고받는 형식) → 각 역할 `README.md`(파일 지도) · `CLAUDE.md`(그 역할의 규칙 · 결정).

## 폴더 한눈에

```
VM-Hub/
  README.md · CLAUDE.md        설명 · 공통 지침
  1_core/                      판단 · 리포트 · 텔레그램 전송        README · CLAUDE
  2_kr_market/                 국내 시장 정리본(Core 결과 읽기 + KIS 일부)
  3_us_market/                 미국 정리본(VM-SPC_Global 결과 읽기)
  4_macro/                     매크로 수집 · 체크리스트 · 모니터(원자료는 여기에만)
  5_news/                      텔레그램 수집(유일) · 뉴스 요약
  common/                      역할 공용 코드: KIS 접속 · 비밀 읽기 · 위치(비밀 파일은 역할마다)
  exchange/                    역할 간 정리본(형식 문서만 커밋)
  docs/                        코드지도.html(구조도) · 검증기록.md · 코드점검 기록
  tests/                       시험(규칙 · 연결 · 짝 코드) — code-check run이 돌림
  scripts/                     예약 스크립트: hub_am · hub_pm · hub_month(.ps1 + 숨김 .vbs) · register_tasks.ps1
  logs/                        예약 실행 로그(git 제외)
```

각 역할 폴더는 같은 모양이다: 맨 위에 그 역할 코드(`export_exchange.py`가 정리본을 내는 본체), `reports\` · `dart_events\` = VM-SPC_Core에서 옮겨 온 코드, KIS 접속 · 비밀 읽기는 역할 공용 `common\` 한 벌(비밀 파일은 역할 폴더마다 따로), `data\` · `results\` · `state\` = 자동 생성물(git 제외), `.streamlit\secrets.toml` · `.env` = 그 역할에 필요한 키만(비밀).

**파일을 옮기지 않는다.** 예약 스크립트 · 역할끼리 · VM-SPC_Core 검증 스크립트가 경로를 직접 적어 읽는다. 무엇이 어디서 읽히는지는 각 역할 `README.md` "옮기지 말 것" 표.

## 역할

| 역할 | 하는 일 | 내보내는 것 | 출발점(복사 원본) |
|---|---|---|---|
| **1 코어** | 판단 · 최종 리포트 · 텔레그램(검증은 VM-SPC_Core 세션) | 아침 · 마감 리포트(HTML + 텔레그램), 참고 신호 · 9.332 실전 기록 | `VM-SPC_Core`의 vm_spc/notify_telegram.py · 화면은 `board.py`(배치 "차단기 보드", 그림체 "만화 잉크") |
| **2 국내 시장** | 장세 · 대량 복귀일 · 규칙 충족 · 보유 상태 · 테마 흐름 · 수급 표시, 휴장일 · VKOSPI · 개인 쏠림 ETF | regime · candidates · holdings · themes · flow_flags · flows | `VM-SPC_Core` 결과 읽기 + common/(KIS) |
| **3 해외 시장** | 미국 지수 · 섹터 ETF 흐름 · 큰 움직임 | us_close · us_sectors · us_movers · etf_forecast | `VM-SPC_Global` |
| **4 매크로** | 금리 · 환율 · 유가 · 신용 · 메모리 + 체크리스트 · 유동성 모니터 · 외국인 시선 | rates · fx · oil · credit · memory · quarter · checklist · liquidity · foreign_view | `macro_sources.py`(KIS_auto에서) |
| **5 뉴스** | 텔레그램 리서치 채널 수집 · 이슈 순위 · 주요 뉴스 10줄 · 테마 언급 | us_brief · kr_close · issues · reports · holdings_news · theme_news | `VM-SPC_Core/reports/` |

판단 원칙: 2 – 5는 방향을 판단하지 않는다(데이터 + 서술). 1 코어만 판단하며, 검증 등급이 붙은 규칙만 판단에 쓰고 나머지는 "참고"로 리포트 아래쪽에 둔다.

## 데이터 지도 (백테스트 요청 때 이 표를 같이 넘긴다)

**원칙: 원자료는 한 벌만 있다.** 허브는 언제 · 어떤 순서로 받을지만 정하고, 받은 데이터는 원래 자리에 저장된다.
국내 시장 원자료는 전부 `..\VM-SPC_Core\data`, 텔레그램은 `5_news\data\_reports` 한 벌(Core 옛 경로는 정션), 미국은 `..\VM-SPC_Global\data`, 매크로 · VKOSPI · 개인 쏠림 ETF는 허브에만 있다.

| 데이터 | 실제 저장 위치(한 벌) | 받는 곳 · 시각 | 백테스트가 읽는 경로 |
|---|---|---|---|
| 790종목 일봉(2016 – ) | `..\VM-SPC_Core\data\_long_history\` | 검증용 이력(필요할 때 Core에서 확장) | 같은 곳 |
| 테마 묶음(바스켓) 일봉 · ETF NAV | `..\VM-SPC_Core\data\{바스켓}\` (39개) | hub_pm 평일 16:00 (`vm_predict\v2_data_collector.py`) | 같은 곳 |
| 묶음 밖 종목 · 지수 ETF 일봉 | `..\VM-SPC_Core\data\_scenario\` · `_benchmarks\` | hub_pm 16:00 (`scenario\screen.py` · `render_risk.py`) | 같은 곳 |
| 투자자 일별 · 프로그램 · 신용 · 공매도 | `..\VM-SPC_Core\data\_investor_detail\` · `_program\` · `_credit\` · `_short\` | 프로그램(후보 모집단) · 보유 · 관심 투자자별은 hub_pm 16:00, 전 종목 투자자별 · 공매도 증분(`--update`)은 hub_month 월말(9.355 기록용), 나머지는 Core 주간 | 같은 곳 |
| 시장 투자자 · 프로그램 · 환율 | `..\VM-SPC_Core\data\_market\` | 코스피 투자자별은 hub_pm 매일(2026-10-15 – ), 나머지 Core 주간 | 같은 곳 |
| DART 재무 · 공시 · 상장주식수 | `..\VM-SPC_Core\data\_dart\` | Core 16:30 | 같은 곳 |
| 텔레그램 원문 · 리포트 · 뉴스 · 시장조치 표 | **`5_news\data\_reports\`** (raw/ · reports.csv · news.csv · market_actions.csv) | 5_news 07:15 · 16:00 (`reports\run.py`) | `..\VM-SPC_Core\data\_reports\` (정션 — 같은 파일) |
| 미국 일봉(섹터 ETF 31 + 구성 대형주 266종목) · 글로벌 비교 CSV | `..\VM-SPC_Global\data\` (for_core/ 포함) — 2015-10부터(상장 늦은 BOTZ · PAVE · HERO 등은 상장일부터) | Global 07:00(증분) | 같은 곳 |
| **매크로 일별 표(허브에만 있음)** | `4_macro\data\macro_daily.csv` · `memory_daily.csv` — 2015-01 – (HY · BBB는 2023-10 – , 일본 10년은 월 단위) | 4_macro 07:15 | **이 경로를 따로 알려 줘야 함** |
| **매크로 확장 시리즈(허브에만 있음)** | `4_macro\data\macro_ext.csv`(2000 – , FRED · yfinance · ECOS · 관세청 · 금투협 FreeSIS 예탁금 · 신용 · 반대매매 일별 1998 – ) · `etf_shares.csv`(2026-10-15 – 스냅샷) | 4_macro 07:15 | 같은 곳 |
| **외국인 보유 비중 · 외국인 채권 순매수(허브에만 있음)** | `4_macro\data\macro_ext.csv` s_kospi_fpct 등(1998 – ) · `4_macro\data\bond_foreign.csv`(2010 – , 억 원) | 4_macro 07:15 (FreeSIS) | 같은 곳 |
| **VKOSPI(허브에만 있음)** | `exchange\2_kr_market\vkospi.csv` (2003 – ) | 2_kr hub_pm 16:00 (KIS) | 같은 곳 |
| **개인 쏠림 ETF · 테마 보조(허브에만 있음)** | `2_kr_market\data\retail_etf\`(2010 – , 좌수는 매일 스냅샷) · `theme_extra\` · `theme_shares.csv` | 2_kr hub_pm 16:00 (KIS) | 같은 곳 |
| **코스피200 선물 투자자별(허브에만 있음)** | `2_kr_market\data\futures_investor.csv` (2015 – : KRX [15007] 시장구분 전체를 사용자가 받아 합침, 빠진 거래일 없음 · 2026-10-21 – : KIS 매일) | 2_kr hub_pm 16:00 (KIS) | 같은 곳 |
| 테마 상위군 소속표 | `2_kr_market\theme_map.json` | hub_month 분기 말 | 같은 곳 |
| 국내 휴장일 달력 | `exchange\2_kr_market\kr_calendar.json` | 2_kr hub_am 07:20 (KIS) | — |
| 정리본(허브에만 있음) | `exchange\{역할}\{날짜}\` | 각 역할 | 백테스트 원자료로 쓰지 않음(요약본) |
| 날짜별 원문 Markdown(허브에만 있음) | `5_news\results\research_md\` | 5_news | 원자료는 `_reports\raw` 쪽을 쓴다 |
| 섹터 리포트 흐름 · 시황 한 줄 | `..\VM-SPC_Core\results\reports\` | hub_pm 16:00 (Core `reports\render.py` · `market_brief.py`) | 요약이라 쓰지 않음 |
| 보유 · 관심 종목 | `..\VM-SPC_Core\scenario_targets.json` (비밀 — 커밋 금지) | 사용자 | — |

- **수집 담당은 데이터마다 한 곳.** 같은 데이터를 두 곳이 따로 받지 않는다 — 평일 국내 일봉 · 프로그램 · 섹터 ETF · 코스피 투자자별은 hub_pm만 받고, Core 16:30은 읽기만(`--no-fetch`).
- **수집 시각:** 2026-10-10부터 국내 일봉 · 프로그램은 16:30 대신 16:00에 받는다. 다음 실행 때 마지막 날짜를 다시 받아 덮어쓰므로(프로그램은 코드로 확인) 쌓인 기록은 확정값이 된다. 당일 리포트의 수급만 잠정치일 수 있다.
- **정션 주의:** `5_news` 폴더를 옮기거나 `..\VM-SPC_Core\data\_reports` 정션을 지우면 Core 화면과 검증 스크립트에서 텔레그램 자료가 사라진다.
- 텔레그램 로그인 세션 파일은 `5_news\state\telegram_reports.session` 하나뿐이다(2026-10-10 Core에서 옮김). 두 곳이 동시에 쓰면 충돌하므로 수집은 `5_news\reports\run.py`만 한다.

## 예약 시각

실제로 도는 시간표는 `CLAUDE.md` "매일 예약" 표가 기준이다. 요약: Global 07:00(계산만) → 아침 리포트 월 – 토 07:15 시작 · 08:00 전송(미국 거래일만, 월요일 주말 정리판) → 마감 리포트 평일 16:00 시작 · 16:30 전송(국내 거래일만) → Core 16:30(계산만) → 월말 실전 추적 평일 18:30(텔레그램 없음).

## 고친 뒤 확인

```powershell
python -X utf8 "$HOME\.claude\skills\code-check\scripts\check.py" run   # 연결 점검 + tests\
python -X utf8 1_core\board_check.py        # 보내는 화면(휴대폰 폭 셋)
python -X utf8 docs\build_signal_rules.py   # 신호 규칙 설명 화면 다시 만들기
python -X utf8 docs\build_code_map.py       # 코드 지도 다시 만들기
```

## 다른 문서

| 문서 | 내용 |
|---|---|
| `docs\검증기록.md` | 허브와 관련된 검증 결과 한 줄 요약(9.277 – ), 다음 번호 |
| `docs\신호규칙.md` | 신호 규칙을 넘겨받는 사람이 먼저 읽는 글(상태 · 받아들이는 기준 · 고치는 차례) |
| `docs\신호_아키텍처.html` | 신호 아키텍처 화면(쉽게 보기 · 흐름도 · 절차 · 신호 하나씩 · 성적 · 원칙) — `signal_rules_data.py` · `signal_hub_data.py`에서 만듦. 목록은 `신호규칙_목록.md` |
| `docs\코드지도.html` | 저장소 전체 구조도 — 한눈에 · 관계도 · 매일 도는 순서 · 꼬인 곳 |
| `docs\코드점검_2026-12-23.md` | 코드 점검과 정리 기록 |
| `exchange\README.md` | 역할끼리 주고받는 파일 형식 |
