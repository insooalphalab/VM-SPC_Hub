"""장세별 신호 세 가지(2026-12-25, VM-SPC_Core 9.361 나 · 다, 9.362 바) — 데이터만, 문구는 1_core.

  python regime_flags.py 2026-12-24 005930 000660 …   → 종목별 값 출력(확인용, 하락장 신호와 상승장 신호 모두)

- low(바, 상승장 피하기 60일): 20일 평균 거래대금 상위 1/3 ∧ 1년 최저가 뒤 지난 날 수 하위 1/3. 가격만 쓴다. 폭락일에 같은 값이 몰리므로 기준선이 아니라 순위로 센다
  (기준선으로 세면 "아님"으로 떨어짐, 순위는 원래 신호와 96% 같고 −2.15 / −2.78%p 검증됨).
- night(다, 하락장 피하기 20일): 밤사이 20일(시가 ÷ 전날 종가 − 1의 합) 상위 1/3 ∧ 개인 20일 순매수 ÷ 거래대금 하위 1/3.
- deep(나, 하락장, 60일 덜 빠짐): 1년 고가 대비 하위 1/3 ∧ 기관 20일 순매수 ÷ 거래대금 하위 1/3.
전 종목 투자자별은 월말에만 새로 받으므로 수급의 1/3 기준선은 **마지막으로 대부분 받은 날** 값을 쓰고, 종목 자신의 값과 가격 기준선은 그날 값이다.
이렇게 해도 원래 신호와 같은 종목이 다 91% · 나 87%, 값도 둘 다 검증됨(2016 – 2026-09 주별, 지금 종목: 다 −1.94 / −1.26 · 나 +1.76 / +1.71%p).
기준선이 45일보다 오래되면 내지 않는다. 자료: VM-SPC_Core data(읽기만).
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from flow_flags import INV
from themes import price_file

ADV_MIN, MIN_N, MAX_AGE = 5e8, 300, 45      # 20일 평균 거래대금(원) · 기준선을 낼 최소 종목 수 · 수급 기준선 유효일(달력)


def _px(code: str) -> pd.DataFrame | None:
    f = price_file(code)
    if f is None:
        return None
    d = pd.read_csv(f, encoding="utf-8-sig", dtype={"date": str}, usecols=["date", "open", "high", "low", "close", "volume"])
    return d.drop_duplicates("date", keep="last").set_index("date").sort_index().tail(330)


def _flow(code: str) -> pd.DataFrame | None:
    f = INV / f"{code}.csv"
    return pd.read_csv(f, dtype={"date": str}, usecols=["date", "개인", "기관합계"]).drop_duplicates("date").set_index("date").sort_index().tail(60) if f.exists() else None


def price_vals(d: pd.DataFrame | None, day: str) -> dict | None:
    """그날 봉이 있고 거래대금이 충분한 종목만 — 거래대금, 밤사이 20일 합, 1년 고가 대비, 1년 최저가 뒤 지난 거래일."""
    if d is None or day not in d.index:
        return None
    d = d.loc[:day]
    adv = (d["close"] * d["volume"]).tail(20).mean()
    if len(d) < 200 or adv < ADV_MIN:
        return None
    return {"adv": float(adv), "lowdays": int(np.argmin(d["low"].tail(250).to_numpy()[::-1])), "night20": float((d["open"] / d["close"].shift(1) - 1).tail(20).sum()), "far": float(d["close"].iloc[-1] / d["high"].tail(250).max() - 1)}


def flow_vals(d: pd.DataFrame | None, q: pd.DataFrame | None, day: str) -> dict | None:
    """20일 순매수 합 ÷ 하루 평균 거래대금(배) — 개인 · 기관. 순매수는 백만 원 단위."""
    if d is None or q is None or day not in d.index or day not in q.index or len(q.loc[:day]) < 20:
        return None
    adv = (d["close"] * d["volume"]).loc[:day].tail(20).mean()
    if adv < ADV_MIN:
        return None
    s = q.loc[:day].tail(20).sum() * 1e6 / adv
    return {"ind": float(s["개인"]), "inst": float(s["기관합계"])}


def flags(p: dict, f: dict, cut: dict) -> dict:
    return {"night_hit": p["night20"] > cut["night20"] and f["ind"] <= cut["ind"], "deep_hit": p["far"] <= cut["far"] and f["inst"] <= cut["inst"]}


def compute_up(codes: list[str], day: str) -> dict:
    """상승장 — {n, codes: {code: {lowdays, low_hit}}}."""
    d8, uni = day.replace("-", ""), sorted({f.stem for f in INV.glob("*.csv")} | set(codes))
    with ThreadPoolExecutor(8) as ex:
        P = pd.DataFrame({c: v for c, d in zip(uni, ex.map(_px, uni)) if (v := price_vals(d, d8))}).T
    if len(P) < MIN_N:
        return {"n": len(P), "codes": {}, "note": f"순위를 낼 종목 부족({len(P)})"}
    hit = (P["adv"].rank(pct=True) > 2 / 3) & (P["lowdays"].rank(pct=True) <= 1 / 3)
    return {"n": len(P), "codes": {c: {"lowdays": int(P.at[c, "lowdays"]), "low_hit": bool(hit[c])} for c in codes if c in P.index}}


def compute(codes: list[str], day: str) -> dict:
    """{cut_date, n, codes: {code: {night20, far, night_hit, deep_hit}}} — 기준선을 못 내면 note와 빈 codes. 장세는 보지 않는다."""
    d8, uni = day.replace("-", ""), sorted({f.stem for f in INV.glob("*.csv")} | set(codes))
    with ThreadPoolExecutor(8) as ex:
        px, fl = dict(zip(uni, ex.map(_px, uni))), dict(zip(uni, ex.map(_flow, uni)))
    last = sorted((q.index[-1] for q in fl.values() if q is not None and len(q)), reverse=True)
    base = min(last[len(last) * 7 // 10], d8) if last else ""          # 종목 70% 이상이 받은 마지막 날
    P = pd.DataFrame({c: v for c in uni if (v := price_vals(px[c], d8))}).T
    F = pd.DataFrame({c: v for c in uni if (v := flow_vals(px[c], fl[c], base))}).T
    out = {"cut_date": base and f"{base[:4]}-{base[4:6]}-{base[6:]}", "n": [len(P), len(F)], "codes": {}}
    if len(P) < MIN_N or len(F) < MIN_N:
        return out | {"note": f"기준선 종목 부족(가격 {len(P)} · 수급 {len(F)})"}
    if (pd.Timestamp(d8) - pd.Timestamp(base)).days > MAX_AGE:
        return out | {"note": f"수급 기준선이 오래됨({out['cut_date']})"}
    cut = {"night20": P["night20"].quantile(2 / 3), "far": P["far"].quantile(1 / 3), "ind": F["ind"].quantile(1 / 3), "inst": F["inst"].quantile(1 / 3)}
    for c in codes:
        f = flow_vals(px[c], fl[c], d8)
        if c in P.index and f:
            p = P.loc[c].to_dict()
            out["codes"][c] = {"night20": round(p["night20"], 4), "far": round(p["far"], 4)} | {k: bool(v) for k, v in flags(p, f, cut).items()}
    return out | {"cut": {k: round(float(v), 4) for k, v in cut.items()}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import json
    a = sys.argv[2:] or ["005930"], sys.argv[1]
    print(json.dumps({"하락장": compute(*a), "상승장": compute_up(*a)}, ensure_ascii=False, indent=1))
