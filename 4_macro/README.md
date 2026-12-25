# 4_macro — 매크로

금리 · 환율 · 유가 · 신용 · 원자재 · 메모리 가격 일별 표와 그 위의 참고 칸(매크로 부담 점수 · 유동성 · 신용 모니터 · 외국인 시선 · 분기 국면)을 `..\exchange\4_macro\{날짜}\`에 낸다. 방향 판단 문구는 쓰지 않는다.
매크로 원자료는 허브에만 있다 — 검증 요청 때 이 폴더 `data\` 경로를 따로 알려 준다. 작업 규칙 · 결정은 `CLAUDE.md`.

## 폴더

```
4_macro/
  export_exchange.py         정리본 내보내기(본체 — 아래를 차례로 부름)
  macro_sources.py           기본 수집 함수(collect_l1 · l2 · l3) — KIS_auto에서 쓰는 부분만
  kis_config.py              KIS_auto 복사본: .env 로더
  collect_ext.py             확장 수집(FRED · yfinance · ECOS · 관세청 약 120 시리즈)
  checklist.py               매크로 체크리스트 · 부담 점수 계산(항목표 checklist_items.py · 풀이 말 checklist_words.py)
  liquidity_monitor.py       유동성 · 신용 모니터 · 국내 상태 줄
  foreign_view.py            외국인 시선 숫자(해설 단계 foreign_story.py)
  asset_mix.py               4등분 · 코스피 보유 비교(hub_pm이 부름, 마감 리포트 참고 칸)
  bond_foreign.py            외국인 원화 채권 순매수
  data/                      원자료(git 제외 — 아래 표)
  .env                       FRED · ECOS · 관세청 키(비밀 — 커밋 금지)
```

## 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `export_exchange.py` | 기본 수집 → `data\macro_daily.csv` · `memory_daily.csv`, 확장 · 체크리스트 · 모니터 · 외국인 시선을 돌려 `summary_am.json · .md` · `checklist.json` · `liquidity_monitor.json` · `foreign_view.json` + `latest.json` (key: rates · fx · oil · credit · memory · quarter · checklist · liquidity · foreign_view) | hub_am 07:15 (약 2분) |
| `macro_sources.py` | `collect_l1_data` · `collect_l2_data` · `collect_l3_dram` | export · collect_ext가 import |
| `collect_ext.py` | `data\macro_ext.csv`(2000 – 누적, 평소엔 최근 400일) · `data\etf_shares.csv`(매일 한 줄) | export가 부름 (`--full`은 손으로) |
| `checklist.py` | `CARDS` · `SPEC`으로 카드별 체크 · 부담 점수, `REF_CARDS`(AI 참고 카드, 점수 밖) · 직전 대비 · 괴리 · 같은 줄기, 이력 `data\checklist_hist.json` | export가 부름 |
| `liquidity_monitor.py` | 12개 지표 · 경보 · 등급별 신용 · `kr_state` · 텔레그램 문안 | export가 부름 |
| `bond_foreign.py` | 외국인 원화 채권 순매수(FreeSIS 장외, 일별 2010 – ) → `data\bond_foreign.csv` | export가 부름 (`--full`은 손으로) |
| `foreign_view.py` | 달러 코스피 · 원화 분해 · 외국인 순매수 달러 · 국가 ETF, 해설은 `foreign_story.story()` | export가 부름 |

## data\

| 파일 | 내용 |
|---|---|
| `macro_daily.csv` | 기본 매크로 일별(2015-01 – , HY · BBB는 2023-10 – ) |
| `bond_foreign.csv` | 외국인 채권 순매수 일별(억 원) |
| `memory_daily.csv` | DRAM · NAND 현물 |
| `macro_ext.csv` | 확장 시리즈(2000 – , FreeSIS 증시 주변 자금 `s_*`는 1998 – 일별) |
| `checklist_hist.json` | 체크리스트 날마다 기록(직전 대비 · 바뀐 날 표시용, 2026-10-15 – , 최근 400개) — 지우면 비교가 처음부터 |
| `etf_shares.csv` | 국가 · 지수 ETF 12개 주식 수 스냅샷(2026-10-15 – , 과거 이력 없음 — 지우면 복구 불가) |
| `checklist.json` · `liquidity_monitor.json` · `foreign_view.json` | 각 파일을 손으로 돌릴 때만 생김 — 리포트는 정리본 폴더(`..\exchange\4_macro\`) 것을 읽는다 |

## 옮기지 말 것 (다른 곳이 경로로 읽음)

| 경로 | 읽는 곳 |
|---|---|
| `data\macro_daily.csv` · `data\macro_ext.csv` | VM-SPC_Core `research\validate_hub_*.py` · `validate_macro_*.py` · `validate_burden_dynamics.py` 등 |
| `checklist_items.py`의 `CARDS` 5칸 형식(`checklist.CARDS`로도 읽힘, AI 카드는 `REF_CARDS`로 따로) | Core `research\validate_macro_checklist.py` 등이 import — 형식을 바꾸지 않는다 |
