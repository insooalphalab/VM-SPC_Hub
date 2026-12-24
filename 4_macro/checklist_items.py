"""매크로 체크리스트의 항목표 — 카드 · 체크의 원천 열, 부담 방향, 형태(SPEC)와 값 만드는 함수. 계산 · 등급은 checklist.py, 말 만들기는 checklist_words.py."""
from __future__ import annotations

import os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LABEL_STALE = {"글로벌 경제정책 불확실성": 160, "중국 수입 3개월 전년비": 160, "중국 수출 3개월 전년비": 160,   # 발표가 늦는 체크(일)
               "한국 실업률": 130, "미 신용카드 연체율": 200}


# ── 값 만들기 ─────────────────────────────────────────────────────────────
def S(df, c):
    return df[c].dropna() if c in df else pd.Series(dtype=float)


def lvl(c):
    return lambda df: S(df, c)


def diff(a, b):                                   # a − b (같은 날짜만)
    return lambda df: (S(df, a) - S(df, b)).dropna()


def chg_pct(c, n):                                # n관측 % 변화
    return lambda df: (S(df, c).pct_change(n) * 100).dropna()


def rel_pct(a, b, n):                             # a ÷ b 의 n관측 % 변화(상대 성과)
    return lambda df: ((S(df, a) / S(df, b)).dropna().pct_change(n) * 100).dropna()


def ratio(a, b):
    return lambda df: (S(df, a) / S(df, b)).dropna()


def yoy(c):
    return lambda df: (S(df, c).pct_change(12) * 100).dropna()


def ann3m(c):                                     # 월 지수의 3개월 연율
    return lambda df: (((S(df, c) / S(df, c).shift(3)) ** 4 - 1) * 100).dropna()


def ma(c, n):
    return lambda df: S(df, c).rolling(n).mean().dropna()


def chg_n(c, n):                                  # n관측 차이(수준)
    return lambda df: S(df, c).diff(n).dropna()


def above_min12(c):                               # 지금 − 직전 12관측 최저(샴 규칙식)
    return lambda df: (S(df, c) - S(df, c).rolling(12).min()).dropna()


def copper_gold(df):
    return ratio("y_copper", "y_gold")(df) * 1000


# 체크: (라벨, 값 함수, 주기, 부담 방향 d, 단위) — 9.333 검증 스크립트가 이 5칸 형식을 import해서 쓴다(바꾸지 말 것)
# 형태 · 역할 · 흐름 원천은 아래 SPEC(라벨 → (형태, 역할, 흐름 원천)). 흐름 원천: None = 값 자체, ("p", 열) · ("r", 열, 열) = 원래 가격 · 비율의 % 변화
CARDS = [
    ("1", "물가 · 기대인플레", "물가 기대가 높게 머물면 금리가 내려오기 어렵다.", [
        ("10년 기대인플레(BEI)", lvl("f_bei10"), "d", 1, "%"),
        ("5y5y 선도 기대인플레", lvl("f_5y5y"), "d", 1, "%"),
        ("미시간 1년 기대인플레", lvl("f_mich"), "m", 1, "%"),
        ("근원 CPI 3개월 연율", ann3m("f_core_cpi"), "m", 1, "%"),
        ("근원 PCE 전년비", yoy("f_core_pce"), "m", 1, "%")]),
    ("2", "정책 · 장기금리", "정책금리 기대와 장기금리가 오르는 흐름이면 부담.", [
        ("2년 − 연준 상단", diff("f_dgs2", "f_fedup"), "d", 1, "%p"),
        ("3개월 − 연준 상단", diff("f_dgs3mo", "f_fedup"), "d", 1, "%p"),
        ("2년 한 달 변화", chg_n("f_dgs2", 21), "d", 1, "%p"),
        ("연준 목표 상단", lvl("f_fedup"), "d", 1, "%"),
        ("미 10년", lvl("y_tnx"), "d", 1, "%"),
        ("기대 경로 몫(10년 − 기간 프리미엄)", diff("f_dgs10", "f_tp10"), "d", 1, "%"),
        ("10년 − 2년", lvl("f_t10y2y"), "d", -1, "%p"),
        ("미 30년", lvl("y_tyx"), "d", 0, "%"),
        ("10년 실질금리(TIPS)", lvl("f_real10"), "d", 0, "%"),
        ("10년 기간 프리미엄", lvl("f_tp10"), "d", 0, "%")]),
    ("3", "약한 기업 신용", "신용이 낮은 쪽부터 자금 사정이 나빠지는지.", [
        ("하이일드 ÷ 국채 ETF 한 달", rel_pct("y_hyg", "y_ief", 21), "d", 1, "%"),
        ("BDC ETF 한 달", chg_pct("y_bizd", 21), "d", 1, "%"),
        ("레버리지론 ETF 한 달", chg_pct("y_bkln", 21), "d", 0, "%"),
        ("HY 추가이자(OAS)", lvl("f_hy"), "d", 0, "%p"),
        ("CCC 이하", lvl("f_ccc"), "d", 0, "%p")]),
    ("4", "금융여건 · 대출", "은행 · 지역은행 쪽 흐름.", [
        ("세인트루이스 금융스트레스", lvl("f_stlfsi"), "w", -1, ""),
        ("은행 대기업 대출 긴축 응답", lvl("f_sloos_l"), "q", -1, "%"),
        ("지역은행 ÷ S&P500 한 달", rel_pct("y_kre", "y_spy", 21), "d", 1, "%"),
        ("시카고 연준 금융여건(NFCI)", lvl("f_nfci"), "w", 0, ""),
        ("은행 중소기업 대출 긴축 응답", lvl("f_sloos_s"), "q", 0, "%")]),
    ("5", "유동성", "재무부 계좌 · 통화량 · 역레포 흐름.", [
        ("재무부 TGA 4주 변화", chg_pct("f_tga", 4), "w", -1, "%"),
        ("M2 전년비", yoy("f_m2"), "m", -1, "%"),
        ("역레포 잔고", lvl("f_rrp"), "d", 1, "$bn"),
        ("연준 총자산 13주 변화", chg_pct("f_walcl", 13), "w", 0, "%")]),
    ("6", "해외 국채", "유럽 · 일본 금리 흐름.", [
        ("프랑스 − 독일 10년(월)", diff("f_fr10", "f_de10"), "m", -1, "%p"),
        ("일본 10년(월)", lvl("f_jp10"), "m", -1, "%"),
        ("신흥국 달러채 ETF 한 달", chg_pct("y_emb", 21), "d", -1, "%"),
        ("이탈리아 − 독일 10년(월)", diff("f_it10", "f_de10"), "m", 0, "%p"),
        ("영국 10년(월)", lvl("f_gb10"), "m", 0, "%")]),
    ("7", "에너지", "유가가 높게 머물거나 1년 흐름이 오르면 부담(앞서기 10 – 11개월).", [
        ("브렌트", lvl("y_brent"), "d", 1, "$"),
        ("WTI", lvl("y_wti"), "d", 1, "$"),
        ("디젤(난방유) 선물", lvl("y_ho"), "d", 1, "$"),
        ("천연가스", lvl("y_ng"), "d", 1, "$"),
        ("브렌트 흐름", chg_pct("y_brent", 21), "d", 1, "%")]),
    ("8", "환율 · 국가 흐름", "엔화 약세 · 한국 상대 강세 위치.", [
        ("엔/달러", lvl("y_jpy"), "d", 1, "엔"),
        ("한국 ÷ S&P500 3개월", rel_pct("y_ewy", "y_spy", 63), "d", -1, "%"),
        ("원/달러", lvl("y_krw"), "d", 0, "원"),
        ("달러인덱스", lvl("y_dxy"), "d", 0, ""),
        ("신흥국 ETF 한 달", chg_pct("y_eem", 21), "d", 0, "%"),
        ("한국 ÷ 대만 ETF 3개월", rel_pct("y_ewy", "y_ewt", 63), "d", 0, "%")]),
    ("9", "위험자산 온도", "변동성 · 경기 민감 자산 흐름.", [
        ("VIX", lvl("y_vix"), "d", -1, ""),
        ("MOVE(채권 변동성)", lvl("y_move"), "d", 1, ""),
        ("VVIX", lvl("y_vvix"), "d", -1, ""),
        ("구리 ÷ 금 ×1000", copper_gold, "d", 1, ""),
        ("비트코인 흐름", chg_pct("y_btc", 21), "d", -1, "%"),
        ("동일가중 ÷ 시총가중(상승 폭)", rel_pct("y_rsp", "y_spy", 63), "d", 1, "%")]),
    ("10", "반도체 · AI 가격", "AI 축의 가격 흐름.", [
        ("기술 ÷ 필수소비 흐름", rel_pct("y_xlk", "y_xlp", 21), "d", -1, "%"),
        ("마이크론 흐름", chg_pct("y_mu", 21), "d", 1, "%"),
        ("반도체 ÷ S&P500 국면", rel_pct("y_smh", "y_spy", 63), "d", -1, "%"),
        ("반도체 ETF 한 달", chg_pct("y_soxx", 21), "d", 0, "%"),
        ("엔비디아 한 달", chg_pct("y_nvda", 21), "d", 0, "%")]),
]
AUX = [
    ("14", "고용 · 경기(보조)", "흐름 부담에 넣지 않음.", [
        ("신규 실업수당 4주 평균", ma("f_icsa", 4), "w", -1, "건"),
        ("실업률 − 직전 12개월 최저", above_min12("f_unrate"), "m", -1, "%p"),
        ("비농업 고용 3개월 평균 증가", lambda df: S(df, "f_payems").diff().rolling(3).mean().dropna(), "m", 1, "천 명"),
        ("산업생산 전년비", yoy("f_indpro"), "m", 1, "%"),
        ("미시간 소비심리", lvl("f_umcsent"), "m", 1, "")]),
]
def yoy3(c):                                      # 월 값 3개월 합의 전년비(수출 · 수입처럼 들쭉날쭉한 월 값)
    return lambda df: ((S(df, c).rolling(3).sum() / S(df, c).rolling(3).sum().shift(12) - 1) * 100).dropna()


def ma_d(c, n):                                   # 일별 n일 평균
    return lambda df: S(df, c).rolling(n).mean().dropna()


# 2026-10-15 추가 카드(VM-SPC Core 9.337, 사용자 A안): 앞서거나 같이 가지 않는 확인 체크만 점수(score), 코스피와 같이 가거나 뒤따르는 확인 체크는
# 동시 지표(sync), 참고 · 빼기는 기록만(off). d = 9.337이 고른 원래 값 기준 방향(한국 경기 지표는 "고점일수록 부담", 스프레드 · 불확실성은 "벌어지는 중이면 이후 좋음").
CARDS += [
    ("11", "한국 금리 · 신용", "국내 장단기 차 · 회사채 스프레드 · 기준금리(9.337).", [
        ("국고 10년 − 3년", diff("k_ktb10", "k_ktb3"), "d", -1, "%p"),
        ("회사채 AA− − 국고 3년", diff("k_aa", "k_ktb3"), "d", -1, "%p"),
        ("회사채 BBB− − AA−", diff("k_bbb", "k_aa"), "d", -1, "%p"),
        ("한국 기준금리", lvl("k_base"), "d", 1, "%"),
        ("국고 3년 − 기준금리", diff("k_ktb3", "k_base"), "d", 0, "%p"),
        ("CD 91일 − 기준금리", diff("k_cd91", "k_base"), "d", 0, "%p"),
        ("한국 10년 − 미 10년", diff("k_ktb10", "f_dgs10"), "d", 0, "%p"),
        ("한국 CPI 전년비", yoy("k_cpi"), "m", 0, "%")]),
    ("12", "경기 · 불확실성", "침체 확률 · 글로벌 정책 불확실성(9.337).", [
        ("미 침체 확률", lvl("f_recprob"), "m", 1, "%"),
        ("글로벌 경제정책 불확실성", lvl("f_gepu"), "m", -1, ""),
        ("미 경제정책 불확실성 30일 평균", ma_d("f_epu", 30), "d", 0, ""),
        ("샴 규칙 실시간", lvl("f_sahm"), "m", 0, "%p"),
        ("미 건축허가 전년비", yoy("f_permit"), "m", 0, "%"),
        ("미 신용카드 연체율", lvl("f_cc_delinq"), "q", 0, "%")]),
    ("13", "한국 경기 · 수출", "수출 · 경기지수 — 코스피와 같이 가거나 코스피가 앞섬(9.337) → 동시 지표 · 기록.", [
        ("한국 수출 3개월 전년비", yoy3("k_exp"), "m", 0, "%"),
        ("한국 기업심리(OECD)", lvl("f_kr_bci"), "m", 0, ""),
        ("중국 수입 3개월 전년비", yoy3("f_cn_imp"), "m", 0, "%"),
        ("반도체 수출 3개월 전년비", yoy3("c_semi_exp"), "m", 0, "%"),
        ("한국 수입 3개월 전년비", yoy3("k_imp"), "m", 0, "%"),
        ("선행지수 순환변동치", lvl("k_lead"), "m", 0, ""),
        ("동행지수 순환변동치", lvl("k_coin"), "m", 0, ""),
        ("한국 실업률", lvl("f_kr_unemp"), "m", 0, "%"),
        ("중국 수출 3개월 전년비", yoy3("f_cn_exp"), "m", 0, "%")]),
]
PENDING: list = []       # 9.337로 모두 옮김(9.337 스크립트가 쓰던 원래 PENDING 정의는 Core results/macro_new23.json에 기록)
PENDING_FORM = "F12"
SPEC_ADD = {
    "국고 10년 − 3년": ("Q", "score", None, "9.337 최근경향"), "회사채 AA− − 국고 3년": ("F12", "score", None, "9.337 약함"),
    "회사채 BBB− − AA−": ("F6", "score", None, "9.337 최근경향"), "한국 기준금리": ("L5", "score", None, "9.337 참고 · 8개월 앞섬"),
    "국고 3년 − 기준금리": ("F6", "off", None, "참고(9.337) — 점수 제외"), "CD 91일 − 기준금리": ("F12", "off", None, "빼기(9.337)"),
    "한국 10년 − 미 10년": ("F12", "off", None, "빼기(9.337)"), "한국 CPI 전년비": ("F12", "off", None, "빼기(9.337)"),
    "미 침체 확률": ("L1", "score", None, "9.337 약함"), "글로벌 경제정책 불확실성": ("L3", "score", None, "9.337 최근경향"),
    "미 경제정책 불확실성 30일 평균": ("F12", "sync", None, "동시 · 역인과(9.337)"),
    "샴 규칙 실시간": ("L3", "off", None, "참고(9.337) — 점수 제외"), "미 건축허가 전년비": ("F12", "off", None, "빼기(9.337)"),
    "미 신용카드 연체율": ("F6", "off", None, "참고(9.337) — 점수 제외"),
    "한국 수출 3개월 전년비": ("L10", "sync", None, "동시 — 코스피가 4개월 앞섬(9.337)"),
    "한국 기업심리(OECD)": ("L10", "sync", None, "동시(9.337)"), "중국 수입 3개월 전년비": ("L10", "sync", None, "역인과(9.337)"),
    "반도체 수출 3개월 전년비": ("F12", "off", None, "빼기(9.337)"), "한국 수입 3개월 전년비": ("L10", "off", None, "참고(9.337) — 점수 제외"),
    "선행지수 순환변동치": ("L10", "off", None, "참고(9.337) — 점수 제외"), "동행지수 순환변동치": ("L10", "off", None, "참고(9.337) — 점수 제외"),
    "한국 실업률": ("F6", "off", None, "참고(9.337) — 점수 제외"), "중국 수출 3개월 전년비": ("L10", "off", None, "참고(9.337) — 점수 제외"),
}

SPEC = {   # 라벨 → (형태, 역할, 흐름 원천, 사유)
    "10년 기대인플레(BEI)": ("L10", "score", None, ""), "5y5y 선도 기대인플레": ("Q", "score", None, "9.335 국면"),
    "미시간 1년 기대인플레": ("L3", "score", None, ""), "근원 CPI 3개월 연율": ("F12", "score", None, ""),
    "근원 PCE 전년비": ("L10", "score", None, ""),
    "2년 − 연준 상단": ("L10", "score", None, ""), "3개월 − 연준 상단": ("L5", "score", None, ""),
    "2년 한 달 변화": ("L10", "score", None, ""), "연준 목표 상단": ("Q", "score", None, ""),
    "미 10년": ("F12", "score", None, "9.335 수준 → 12개월 흐름"),
    "기대 경로 몫(10년 − 기간 프리미엄)": ("F12", "score", None, "9.335 새 체크"),
    "10년 − 2년": ("L10", "score", None, ""),
    "미 30년": ("F12", "off", None, "무관(9.335)"), "10년 실질금리(TIPS)": ("F12", "off", None, "무관(9.335)"),
    "10년 기간 프리미엄": ("F12", "off", None, "역인과 — KOSPI가 8개월 앞섬(9.335)"),
    "하이일드 ÷ 국채 ETF 한 달": ("F12", "score", ("r", "y_hyg", "y_ief"), ""), "BDC ETF 한 달": ("L10", "score", None, ""),
    "레버리지론 ETF 한 달": ("F12", "off", ("p", "y_bkln"), "무관(9.335)"),
    "HY 추가이자(OAS)": ("L5", "off", None, "표본 부족(2023-10 – )"), "CCC 이하": ("L5", "off", None, "표본 부족(2023-10 – )"),
    "세인트루이스 금융스트레스": ("L10", "score", None, ""), "은행 대기업 대출 긴축 응답": ("L3", "score", None, ""),
    "지역은행 ÷ S&P500 한 달": ("F12", "score", ("r", "y_kre", "y_spy"), ""),
    "시카고 연준 금융여건(NFCI)": ("L10", "off", None, "무관(9.335)"),
    "은행 중소기업 대출 긴축 응답": ("L3", "off", None, "역인과 — KOSPI가 4개월 앞섬(9.335)"),
    "재무부 TGA 4주 변화": ("F12", "score", ("p", "f_tga"), ""), "M2 전년비": ("F12", "score", None, ""),
    "역레포 잔고": ("L10", "score", None, "9.335"), "연준 총자산 13주 변화": ("F12", "off", ("p", "f_walcl"), "무관(9.335)"),
    "프랑스 − 독일 10년(월)": ("F12", "score", None, ""), "일본 10년(월)": ("F6", "score", None, ""),
    "신흥국 달러채 ETF 한 달": ("L10", "score", None, ""),
    "이탈리아 − 독일 10년(월)": ("F12", "off", None, "역인과 — KOSPI가 1개월 앞섬(9.335)"),
    "영국 10년(월)": ("F12", "off", None, "무관(9.335)"),
    "브렌트": ("L10", "score", None, ""), "WTI": ("L10", "score", None, ""), "디젤(난방유) 선물": ("L10", "score", None, ""),
    "천연가스": ("L10", "score", None, ""), "브렌트 흐름": ("F12", "score", ("p", "y_brent"), "9.334 최근경향"),
    "엔/달러": ("L3", "score", None, ""), "한국 ÷ S&P500 3개월": ("L1", "score", None, ""),
    "원/달러": ("F6", "sync", ("p", "y_krw"), "동시 지표(9.335)"), "달러인덱스": ("F6", "sync", ("p", "y_dxy"), "동시 지표(9.335)"),
    "신흥국 ETF 한 달": ("F6", "sync", ("p", "y_eem"), "동시 지표(9.335)"),
    "한국 ÷ 대만 ETF 3개월": ("F6", "off", ("r", "y_ewy", "y_ewt"), "무관(9.335)"),
    "VIX": ("F12", "score", None, ""), "MOVE(채권 변동성)": ("L1", "score", None, "9.334 최근경향"), "VVIX": ("L3", "score", None, ""),
    "구리 ÷ 금 ×1000": ("L10", "score", None, ""), "비트코인 흐름": ("F3", "score", ("p", "y_btc"), ""),
    "동일가중 ÷ 시총가중(상승 폭)": ("F12", "score", ("r", "y_rsp", "y_spy"), ""),
    "기술 ÷ 필수소비 흐름": ("F6", "score", ("r", "y_xlk", "y_xlp"), ""), "마이크론 흐름": ("F12", "score", ("p", "y_mu"), ""),
    "반도체 ÷ S&P500 국면": ("Q", "score", ("r", "y_smh", "y_spy"), "9.335 국면"),
    "반도체 ETF 한 달": ("F6", "sync", ("p", "y_soxx"), "동시 지표(9.335)"),
    "엔비디아 한 달": ("F6", "off", ("p", "y_nvda"), "역인과 — KOSPI가 2개월 앞섬(9.335)"),
    "신규 실업수당 4주 평균": ("F12", "aux", None, ""), "실업률 − 직전 12개월 최저": ("L5", "aux", None, ""),
    "비농업 고용 3개월 평균 증가": ("F12", "aux", None, ""), "산업생산 전년비": ("L5", "aux", None, ""),
    "미시간 소비심리": ("F12", "aux", None, ""),
}
SPEC.update(SPEC_ADD)
BOARD = [   # 가격 반응 보드 — 1주(5거래일) 변화, 부담 방향 화살표만(2026-10-20 매크로 · AI로 나누고 넓힘)
    ("매크로", [("미 10년", "y_tnx", "d", 1, "bp"), ("미 2년", "f_dgs2", "d", 1, "bp"), ("10년 − 2년", "f_t10y2y", "d", -1, "bp"),
              ("2년 − 연준 상단", ("f_dgs2", "f_fedup"), "d", 1, "bp"), ("하이일드 ÷ 국채", ("y_hyg", "y_ief", "r"), "d", -1, "%"),
              ("브렌트", "y_brent", "d", 1, "%"), ("달러인덱스", "y_dxy", "d", 0, "%"), ("VIX", "y_vix", "d", 1, "%")]),
    ("AI", [("기술 ÷ 필수소비", ("y_xlk", "y_xlp", "r"), "d", -1, "%"), ("반도체 ETF", "y_soxx", "d", -1, "%"),
            ("마이크론", "y_mu", "d", -1, "%"), ("메모리 ETF", "y_dram", "d", -1, "%"), ("코어위브", "y_crwv", "d", -1, "%"),
            ("하이퍼스케일러 4", "x_hyper", "d", -1, "%"), ("전력 · 설비 3", "x_power", "d", -1, "%"),
            ("동일가중 ÷ 시총가중", ("y_rsp", "y_spy", "r"), "d", -1, "%"), ("한국 ÷ 대만", ("y_ewy", "y_ewt", "r"), "d", -1, "%")]),
]

# ── AI 투자 · 인프라 참고 카드(2026-10-20 사용자 — "시장이 급변해 더 많은 걸 고려") ─────────────────────
# 점수(매크로 부담) 밖. 역할 ref = 신호 · 등급은 보이지만 부담 점수 · 문턱에는 안 들어감(검증 전). 쌓인 뒤 VM-core 검증으로만 점수에 넣는다.
# CARDS는 VM-core 검증 스크립트가 import하므로 건드리지 않고 따로 둔다. 남의 체크리스트 문구 · 판정은 가져오지 않음(구성은 우리 자료).
GLOBAL_DATA = os.path.join(HERE, "..", "..", "VM-SPC_Global", "data")
HYPER = ["y_msft", "y_meta", "y_googl", "y_amzn"]
POWER = ["y_vrt", "y_ceg", "y_vst"]


def basket_idx(cols):                              # 같은 비중 묶음 지수(있는 종목의 일 수익 평균을 누적)
    def f(df):
        r = pd.concat([S(df, c).pct_change() for c in cols], axis=1).mean(axis=1, skipna=True).dropna()
        return (1 + r).cumprod() * 100
    return f


def corr_rate(a, n=60):                            # a 일 수익과 미 10년 변화의 n일 상관(− 클수록 금리 오를 때 약함)
    def f(df):
        x = pd.concat([S(df, a).pct_change(), S(df, "y_tnx").diff()], axis=1).dropna()
        return x.iloc[:, 0].rolling(n).corr(x.iloc[:, 1]).dropna()
    return f


def fed_path(df):                                  # 연방기금 선물(가까운 달) 금리 − EFFR = 시장이 보는 가까운 인하(−) · 인상(+)
    return ((100 - S(df, "y_zq")) - S(df, "f_effr")).dropna()


def us_breadth() -> pd.Series:
    """VM-SPC_Global 미국 대형주 · ETF 일봉(약 270종목)으로 200일선 위 비율(%). 종목 100개 이상인 날만."""
    rows = {}
    for root, _, files in os.walk(GLOBAL_DATA):
        if os.path.basename(root) == "for_core":
            continue
        for fn in files:
            if fn.endswith(".csv") and fn[:-4] not in rows:
                try:
                    s = pd.read_csv(os.path.join(root, fn), usecols=["date", "close"], dtype={"date": str}, encoding="utf-8-sig")
                except Exception:  # noqa: BLE001
                    continue
                s = s.set_index(pd.to_datetime(s["date"], format="%Y%m%d"))["close"].astype(float)
                rows[fn[:-4]] = (s > s.rolling(200).mean()).where(s.rolling(200).count() >= 200)
    if not rows:
        return pd.Series(dtype=float)
    a = pd.DataFrame(rows)
    n = a.notna().sum(axis=1)
    return (a.mean(axis=1) * 100)[n >= 100].dropna()


REF_CARDS = [
    ("15", "AI 투자 · 인프라(참고)", "AI 쪽 돈 · 신용 · 전력 · 메모리의 가격 흐름 — 점수 밖, 검증 전(2026-10-20).", [
        ("메모리 ETF 한 달", chg_pct("y_dram", 21), "d", -1, "%"),
        ("하이퍼스케일러 4 ÷ S&P500 한 달", lambda df: (basket_idx(HYPER)(df) / S(df, "y_spy")).dropna().pct_change(21).mul(100).dropna(), "d", -1, "%"),
        ("전력 · 설비 3 ÷ S&P500 한 달", lambda df: (basket_idx(POWER)(df) / S(df, "y_spy")).dropna().pct_change(21).mul(100).dropna(), "d", -1, "%"),
        ("TSMC ADR 한 달", chg_pct("y_tsm", 21), "d", -1, "%"),
        ("반도체 · 미 10년 60일 상관", corr_rate("y_smh"), "d", -1, ""),
        ("미국 대형주 200일선 위 비율", lvl("x_breadth"), "d", -1, "%"),
        ("연준 선물 − EFFR(가까운 인하 −)", fed_path, "d", 1, "%p")]),
    # 2026-10-20 사용자("재무 · 신용 쪽에 문제가 제일 많은 것 같다") — 기업별 CDS는 유료라 받을 수 있는 대리 지표로. 넓은 신용(IG)은 평소인데
    # 빚으로 AI 설비투자를 하는 기업 · 저신용 쪽에만 압박이 몰리는지 본다. 점수 밖 · 가중 없음(지금 움직이는 걸 보고 고르지 않음).
    ("16", "AI · 저신용 신용(참고)", "빚으로 AI 투자하는 기업 주가와 저신용 스프레드 — 넓은 신용과 비교(2026-10-20, 점수 밖).", [
        ("오라클 ÷ S&P500(AI 부채 투자 대리)", ratio("y_orcl", "y_spy"), "d", -1, ""),
        ("코어위브 주가(AI 인프라 신용 대리)", lvl("y_crwv"), "d", -1, "$"),
        ("하이일드 스프레드(OAS)", lvl("f_hy"), "d", 1, "%p"),
        ("하이일드 스프레드 한 달 변화", chg_n("f_hy", 21), "d", 1, "%p"),
        ("CCC 이하 스프레드", lvl("f_ccc"), "d", 1, "%p"),
        ("CCC − BBB(저신용에만 몰림)", diff("f_ccc", "f_bbb"), "d", 1, "%p"),
        ("투자등급 스프레드(IG, 넓은 신용 기준선)", lvl("f_ig"), "d", 1, "%p")]),
]
SPEC_REF = {   # 라벨 → (형태, 역할, 흐름 원천, 사유) — 이력이 짧은 것은 1년 순위
    "메모리 ETF 한 달": ("L1", "ref", None, "참고 · 2026-04 상장(1년 순위가 차면 계산)"),
    "하이퍼스케일러 4 ÷ S&P500 한 달": ("L3", "ref", None, "참고 · MSFT · META · GOOGL · AMZN 같은 비중"),
    "전력 · 설비 3 ÷ S&P500 한 달": ("L3", "ref", None, "참고 · VRT · CEG · VST 같은 비중"),
    "TSMC ADR 한 달": ("L3", "ref", None, "참고"),
    "반도체 · 미 10년 60일 상관": ("L3", "ref", None, "참고 · − 클수록 금리 오를 때 AI가 약함"),
    "미국 대형주 200일선 위 비율": ("L3", "ref", None, "참고 · VM-SPC_Global 약 270종목"),
    "연준 선물 − EFFR(가까운 인하 −)": ("L1", "ref", None, "참고 · 가까운 달 선물만(FedWatch 대용)"),
    "오라클 ÷ S&P500(AI 부채 투자 대리)": ("L3", "ref", None, "참고 · 3년 중 낮을수록 압박"),
    "코어위브 주가(AI 인프라 신용 대리)": ("L1", "ref", None, "참고 · 2025-03 상장"),
    "하이일드 스프레드(OAS)": ("L3", "ref", None, "참고 · FRED가 최근 3년만 줌"),
    "하이일드 스프레드 한 달 변화": ("L3", "ref", None, "참고"),
    "CCC 이하 스프레드": ("L3", "ref", None, "참고 · FRED가 최근 3년만 줌"),
    "CCC − BBB(저신용에만 몰림)": ("L3", "ref", None, "참고"),
    "투자등급 스프레드(IG, 넓은 신용 기준선)": ("L3", "ref", None, "참고 · 넓은 신용이 같이 오르는지"),
}
SPEC.update(SPEC_REF)
