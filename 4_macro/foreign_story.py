"""외국인 시선 해설(2026-10-15 사용자 5단계) — 무슨 일 → 누가 → 환율에 영향 줄 수준인가 → 경고 또는 다음에 볼 것.

foreign_view.build()가 숫자를 다 만든 뒤 story()를 부른다. 기계 규칙(사람 판단 없음)이고 판단 신호로 쓰지 않는다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

IDX = {"y_ks11": "코스피", "y_n225": "닛케이", "y_twii": "대만 가권", "y_hsi": "항셍", "y_sse": "상해"}
USD_ETF = {"y_ewy": "한국", "y_ewt": "대만", "y_ewj": "일본", "y_ewz": "브라질", "y_ewh": "홍콩", "y_inda": "인도", "y_mchi": "중국"}
WATCH_SIGMA = 1.5          # 감시 조건: 원화 고유 몫 1주 변화가 평소 1주 변화폭의 1.5배 넘게 약세


def _r(x, n=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), n)


def _chg(s: pd.Series, months=1, weeks=0) -> float | None:
    s = s.dropna()
    if s.empty:
        return None
    d = s.index[-1] - (pd.DateOffset(weeks=weeks) if weeks else pd.DateOffset(months=months))
    a = s[s.index <= d]
    return None if a.empty else float((s.iloc[-1] / a.iloc[-1] - 1) * 100)


def _asia(S) -> dict:
    """지수 1개월(자국 통화) — 코스피가 아시아에서 어디쯤인지."""
    idx = {nm: _chg(S(c)) for c, nm in IDX.items()}
    idx = {k: v for k, v in idx.items() if v is not None}
    others = [v for k, v in idx.items() if k != "코스피"]
    kr = idx.get("코스피")
    weakest = kr is not None and kr <= min(others or [kr])
    gap = None if kr is None or not others else kr - float(np.mean(others))
    text = (f"1개월 코스피 {kr:+.1f}% — " + ("아시아 최약" if weakest else "아시아 중") + f", 다른 지수 평균보다 {gap:+.1f}%p"
            if kr is not None else "지수 자료 없음")
    return {"kr": kr, "text": text, "weakest": weakest and (gap or 0) <= -5, "weak": (gap or 0) < 0}


def _country_etf(S) -> dict:
    """달러 기준 국가 ETF 1개월 — 한국만 과도하게 팔렸는지."""
    usd = {nm: _chg(S(c)) for c, nm in USD_ETF.items()}
    usd = {k: _r(v, 1) for k, v in usd.items() if v is not None}
    if not usd:
        return {"kr": None, "over": False, "text": ""}
    order = sorted(usd.items(), key=lambda x: x[1])
    kr = usd.get("한국")
    over = kr is not None and order[0][0] == "한국" and kr - float(np.mean([v for k, v in usd.items() if k != "한국"])) <= -5
    text = (f"달러 기준 1개월 한국 {kr:+.1f}% vs " + " · ".join(f"{k} {v:+.1f}%" for k, v in order[::-1] if k != "한국")
            + (" — 한국만 과도하게 팔림" if over else ""))
    return {"kr": kr, "over": over, "text": text}


def _won_causes(S, foreign_date: str, sold_usd_m: float, heavy_sell: bool) -> dict:
    """원화 괴리의 원인 후보(국제수지, 월 · 1 – 2개월 늦음): ① 외국인 매도 자금 미환전(ev1) ② 거주자가 해외 달러를 팔아 원화 매수(ev2)."""
    bop = {}
    for c, nm in (("k_bop_fstk", "외국인 국내 주식투자"), ("k_bop_rstk", "내국인 해외 주식투자"), ("k_bop_oia", "거주자 해외 예금 등"), ("k_ca", "경상수지")):
        s = S(c)
        if len(s) >= 3:
            bop[nm] = {"last": _r(float(s.iloc[-1]), 0), "sum3": _r(float(s.iloc[-3:].sum()), 0), "month": str(s.index[-1].date())[:7]}
    ev1, ev2, counter, pending = [], [], [], []
    fs = bop.get("외국인 국내 주식투자")
    sell_from = (pd.Timestamp(foreign_date) - pd.Timedelta(days=28)).strftime("%Y-%m")
    if fs and heavy_sell:
        if fs["month"] < sell_from:      # 국제수지가 아직 대량 매도 기간을 담지 못함
            pending.append(f"국제수지는 {fs['month']}까지 — {sell_from} 이후 매도는 아직 안 잡힘. 다음 발표에서 외국인 주식투자가 매도 규모만큼 크게 음이면 달러로 나간 것, 작으면 ①(미환전) 쪽")
        elif (fs["last"] or 0) > -abs(sold_usd_m) * 0.3:
            ev1.append(f"국제수지 외국인 주식투자 {fs['month']} {fs['last'] / 100:+,.0f}억 달러 — 같은 기간 매도 규모에 비해 작게 잡힘")
    oia = bop.get("거주자 해외 예금 등")
    if oia and (oia["last"] or 0) < 0:
        ev2.append(f"거주자 해외 예금 등(기타투자 자산) {oia['month']} {oia['last'] / 100:+,.0f}억 달러 — 해외에 둔 달러를 들여옴")
    ca = bop.get("경상수지")
    if ca and (ca["sum3"] or 0) > 0:
        ev2.append(f"경상수지 3개월 {ca['sum3'] / 100:+,.0f}억 달러 흑자")
    ex = S("k_exp")
    if len(ex) >= 15:
        e3 = float(ex.iloc[-3:].sum() / ex.iloc[-15:-12].sum() - 1) * 100
        if e3 > 10:
            ev2.append(f"수출 3개월 전년비 {e3:+.0f}% — 수출 기업 달러 매도 여력")
    rs = bop.get("내국인 해외 주식투자")
    if rs and (rs["last"] or 0) > 0:
        counter.append(f"내국인 해외 주식투자 {rs['month']} {rs['last'] / 100:+,.0f}억 달러 — 원화 약세 쪽 압력(어느 후보의 근거도 아님)")
    return {"ev1": ev1, "ev2": ev2, "counter": counter, "pending": pending, "bop_month": fs and fs["month"]}


def _won_week(lv: pd.DataFrame, beta: float) -> tuple[float, float, bool]:
    """(원화 고유 몫 1주 변화 %, 평소 1주 변화폭 %, 급약세 전환 여부) — 9.340에서 "조심" 신호는 아니었음."""
    wk = lv.resample("W-FRI").last().diff().dropna()
    own_w = -(wk.krw - beta * wk.dxy) * 100                       # + = 원화 고유 강세, %
    sd = float(own_w.iloc[-104:].std()) if len(own_w) > 52 else np.nan
    a = lv[lv.index <= lv.index[-1] - pd.Timedelta(days=7)]
    now = float(-((lv.krw.iloc[-1] - a.krw.iloc[-1]) - beta * (lv.dxy.iloc[-1] - a.dxy.iloc[-1])) * 100) if len(a) else np.nan
    return now, sd, bool(np.isfinite(sd) and np.isfinite(now) and now <= -WATCH_SIGMA * sd)


def _what(asia: dict, etf: dict) -> tuple[str, str]:
    kr = asia["kr"]
    if asia["weakest"] or etf["over"]:
        return "한국만 크게 빠졌다", f"코스피 1개월 {kr:+.1f}%로 아시아 최약" + (f", 달러 기준 {etf['kr']:+.1f}%" if etf["kr"] is not None else "")
    return ("한국이 다른 아시아보다 약했다" if asia["weak"] else "한국은 다른 아시아만큼 버텼다"), f"코스피 1개월 {kr:+.1f}%"


def _who(out: dict, heavy_sell: bool, heavy_buy: bool) -> tuple[str, str]:
    """20일 달러 누적으로 가장 많이 판 쪽 · 받은 쪽."""
    m = lambda k: (out.get("groups", {}).get(k) or {}).get("usd_m") or 0
    who = sorted(((k, m(k)) for k in ("외국인", "개인", "기관", "기타법인")), key=lambda x: x[1])
    seller, buyer = who[0], who[-1]
    if heavy_sell:
        verdict = f"외국인이 대량으로 팔고 {buyer[0]}이 받았다" if buyer[1] > 0 else "외국인이 대량으로 팔았다"
    elif heavy_buy:
        verdict = f"외국인이 대량으로 사고 {seller[0]}이 팔았다" if seller[1] < 0 else "외국인이 대량으로 샀다"
    else:
        verdict = f"{seller[0]}이 가장 많이 팔고 {buyer[0]}이 가장 많이 샀다(큰 쏠림은 없음)"
    text = " · ".join(f"{k} {v / 100:+,.0f}억 달러" for k, v in who)
    text += f" (기관 중 연기금 {m('연기금') / 100:+,.0f}억) — 코스피 20일 누적, {out['foreign']['date']}까지"
    streak = out["foreign"].get("streak")
    return verdict, text + (f" · 외국인 {'순매수' if streak > 0 else '순매도'} {abs(streak)}일째" if streak else "")


def _fx_impact(split: dict, usd_m: float, heavy_sell: bool, trig: bool, cause: dict) -> tuple[bool, str, str]:
    """(환율에 영향을 줬나, 판정, 근거) — 외국인 대량 매도가 원화 약세로 번졌는지."""
    fx1, fx3 = split.get("1개월", {}), split.get("3개월", {})
    won1, won3, own1, own3 = (fx1.get("won") or 0), (fx3.get("won") or 0), (fx1.get("won_own") or 0), (fx3.get("won_own") or 0)
    if heavy_sell and (trig or own1 <= -2):
        return True, "원화 약세로 번졌다", f"원화 1개월 {won1:+.1f}%(원화 고유 {own1:+.1f}%)" + (", 1주 급약세" if trig else "")
    if heavy_sell and own3 > 0:
        text = f"원화 3개월 {won3:+.1f}%, 그중 원화 고유 몫 {own3:+.1f}%. " + (
            "받쳐 주는 힘: " + " · ".join(e.split(" — ")[0] for e in cause["ev2"]) if cause["ev2"] else "받쳐 주는 힘은 아직 근거 부족")
        if cause["pending"]:
            text += ". 외국인이 판 돈이 원화로 남아 있는지는 국제수지로 아직 확인 불가"
        return False, "환율로는 번지지 않았다 — 원화가 오히려 강하다", text
    if heavy_sell:
        return False, "환율 영향은 아직 작다", f"원화 1개월 {won1:+.1f}% · 3개월 {won3:+.1f}%"
    return False, "환율에 영향 줄 규모의 매매는 아니다", f"외국인 20일 {usd_m / 100:+,.0f}억 달러 · 원화 3개월 {won3:+.1f}%"


def _next(impact: bool, heavy_sell: bool, week: tuple, cause: dict, over: bool) -> tuple[str, str, str]:
    """(판정, 질문, 볼 것) — 영향을 줬으면 경고, 아니면 다음에 볼 것."""
    if impact:
        return ("원화 약세가 이어지면 외국인 매도 자금이 달러로 빠져나가는 중일 수 있음", "영향을 줬다면 — 경고",
                "볼 것: 원화 약세 지속 · 외국인 매도 지속 · 수입물가. "
                "다만 과거(9.340)엔 원화 급약세와 외국인 대량 매도가 겹친 뒤 13주 코스피가 오히려 반등 쪽이었음(사건 적음) — 판단 신호로 쓰지 않음")
    watch, short = [], []
    if heavy_sell:
        now_w, sd, _ = week
        short.append("원화 급약세 전환")
        watch.append(f"원화가 1주 사이 급하게 약해지는지(문턱 원화 고유 {-WATCH_SIGMA * (sd if np.isfinite(sd) else 0):+.1f}%, 지금 {now_w:+.1f}%)")
    if cause["pending"]:
        nxt = (pd.Timestamp(cause["bop_month"] + "-01") + pd.DateOffset(months=1)).strftime("%Y-%m")
        watch.append(f"{nxt} 국제수지 외국인 주식투자 — 매도 규모만큼 크게 음이면 돈이 실제로 나간 것")
        short.append(f"{nxt[5:].lstrip('0')}월 국제수지 외국인 주식투자")
    if cause["ev2"]:
        watch.append("원화를 받쳐 준 수출 · 해외 달러 회수가 계속되는지(수출 · 기타투자 자산)")
        short.append("수출 달러 유입 지속")
    if over:
        watch.append("달러 기준 한국 ETF가 다른 나라를 다시 따라잡는지")
    return ("다음에 볼 것: " + (" · ".join(short[:3]) if short else "특이 사항 없음"), "영향이 없다면 — 주요로 볼 것",
            " · ".join(watch) if watch else "특이 사항 없음")


def _idx_series(S) -> dict:
    """그림용: 자국 통화 지수 1개월(일별, 첫날 = 0)."""
    ser = {}
    for c, nm in IDX.items():
        s = S(c)
        s = s[s.index >= s.index[-1] - pd.DateOffset(months=1)] if len(s) else s
        if len(s) > 3:
            ser[nm] = {str(d.date()): _r(float((v / s.iloc[0] - 1) * 100), 1) for d, v in s.items()}
    return ser


def story(df: pd.DataFrame, out: dict, lv: pd.DataFrame, beta: float) -> dict:
    """out = foreign_view.build()가 만든 숫자(fx_split · foreign · groups), lv = 원/달러 · 달러인덱스 로그 수준, beta = 그 기울기."""
    S = lambda c: df[c].dropna() if c in df else pd.Series(dtype=float)
    f20 = out["foreign"]["flows"].get("20일") or {}
    usd_m = f20.get("usd_m") or 0
    heavy_sell, heavy_buy = (f20.get("rank3y") or 1) <= 0.2, (f20.get("rank3y") or 0) >= 0.8     # 최근 3년 중 하위 · 상위 20%
    asia, etf = _asia(S), _country_etf(S)
    cause = _won_causes(S, out["foreign"]["date"], usd_m, heavy_sell)
    week = _won_week(lv, beta)

    w1, c1 = _what(asia, etf)
    w2, c2 = _who(out, heavy_sell, heavy_buy)
    impact, w3, c3 = _fx_impact(out["fx_split"]["split"], usd_m, heavy_sell, week[2], cause)
    w4, q4, c4 = _next(impact, heavy_sell, week, cause, etf["over"])
    steps = [
        {"no": 1, "q": "무슨 일이 있었나?", "verdict": w1, "text": f"{asia['text']}. {etf['text']}", "charts": ["idx", "etf"]},
        {"no": 2, "q": "누가 무엇을 팔거나 샀나?", "verdict": w2, "text": c2},
        {"no": 3, "q": "그래서 환율(매크로)에 영향을 줄 수준인가?", "verdict": w3, "text": c3, "impact": impact,
         "ev1": cause["ev1"], "ev2": cause["ev2"], "counter": cause["counter"], "pending": cause["pending"]},
        {"no": 4 if impact else 5, "q": q4, "verdict": w4, "text": c4, "warn": impact},
    ]
    return {"steps": steps, "chain": " → ".join([f"{w1}({c1})", w2, w3, w4]), "chain_words": " → ".join([w1, w2, w3, w4]),
            "paragraph": f"{w1}({c1}). {w2}. {w3}. " + (f"경고: {c4}" if impact else f"주요로 볼 것: {c4}") + ".",
            "idx_series": _idx_series(S),
            "note": "기계 규칙 해설(사람 판단 없음). 1 – 5단계는 지금 상태 설명, 6단계 감시 조건은 9.340에서 \"조심\" 신호가 아니었음(이후 나쁘지 않음)."}
