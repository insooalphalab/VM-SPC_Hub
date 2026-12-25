"""보유 종목의 흔들림 폭 — 한 달(20거래일) 범위와 묶음의 '실질 종목 수'(2026-12-25). 방향은 말하지 않는다.

  python holding_risk.py          # 채점 다시 하기(전 종목 _long_history, 약 20초) — 분위수를 바꿀 때만

- 한 달 범위 = 지금 종가 × exp(σ × √20 × 분위수). σ = 20 · 60 · 250일 분산 평균의 제곱근(로그 수익률), 분위수 Q20 = 2025년까지 끝난 표본의 10 · 90%.
- 채점(848종목, 식은 앞 2017 – 2021-05에서 고르고 뒤 2021-06 – 2026-09로 판정, 목표 80%): 뒤 기간 79.7%가 범위 안(아래로 벗어남 9.8% · 위로 10.5%).
  보유 5종목만 보면 73 – 79%, 2026년은 76% — 크게 움직인 해에는 조금 좁다.
- 실질 종목 수 = (종목 σ 평균)² ÷ 묶음 분산, 최근 60일 · 같은 금액으로 나눠 가졌다고 봄. 1이면 한 종목과 같고 서로 무관하면 종목 수에 가깝다.
  앞으로 60일의 값과 순위 상관 앞 +0.54 · 뒤 +0.65(20일 간격 132번 모두 양수). 뭉친 묶음은 이후에도 뭉쳐 움직인다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

H, WIN = 20, 60
Q20 = (-1.147, 1.253)
CAP = 0.36                    # 하루 ±30% 제한을 넘는 로그 수익률은 액면분할 등 자료 문제로 보고 뺀다


def sigma(lr: pd.Series | pd.DataFrame):
    """하루 흔들림 σ — 짧은 · 중간 · 긴 창의 분산 평균."""
    return ((lr.rolling(20).var() + lr.rolling(60).var() + lr.rolling(250).var()) / 3) ** .5


def _logret(close):
    r = np.log(close).diff()
    return r.where(r.abs() < CAP)


def month_range(close: pd.Series) -> list[float] | None:
    """20거래일 뒤 종가가 10번 중 8번 머무는 범위."""
    s = float(sigma(_logret(close).dropna()).iloc[-1]) if len(close) > 260 else float("nan")
    return [round(float(close.iloc[-1] * np.exp(s * H ** .5 * q)), 1) for q in Q20] if np.isfinite(s) and s > 0 else None


def basket(rets: pd.DataFrame) -> dict | None:
    """같은 금액으로 나눠 가진 묶음 — n_eff(실질 종목 수) · month(한 달 범위 %, 아래 · 위)."""
    x = rets.tail(WIN).dropna()
    if rets.shape[1] < 2 or len(x) < WIN * .8:
        return None
    b = rets.dropna().mean(axis=1)
    if x.mean(axis=1).std() == 0:
        return None
    s = float(sigma(np.log1p(b)).iloc[-1])
    return {"n": rets.shape[1], "n_eff": round(float((x.std().mean() / x.mean(axis=1).std()) ** 2), 1),
            "month": [round(float(np.expm1(s * H ** .5 * q) * 100), 1) for q in Q20] if np.isfinite(s) else None}


def _score() -> None:
    from themes import DATA
    P = {}
    for f in (DATA / "_long_history").glob("*.csv"):
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=["date", "close"]).drop_duplicates("date")
        if f.stem.isdigit() and len(d) > 520:
            P[f.stem] = d.set_index(pd.to_datetime(d["date"].astype(str)))["close"]
    P = pd.DataFrame(P).sort_index()
    L = np.log(P.where(P > 0))
    s = sigma(_logret(P))
    z = ((L.shift(-H) - L) / (s * H ** .5)).where(s > .002)
    for y in range(2018, z.index[-1].year + 1):
        old = z.iloc[:max(0, np.searchsorted(z.index, pd.Timestamp(f"{y}-01-01")) - H)].to_numpy()
        lo, hi = np.nanquantile(old, (.1, .9))
        v = z[z.index.year == y].to_numpy()
        v = v[np.isfinite(v)]
        print(f"{y}: 분위수 {lo:+.3f} · {hi:+.3f} | 범위 안 {np.mean((v >= lo) & (v <= hi)):.1%} · 아래 {np.mean(v < lo):.1%} · 위 {np.mean(v > hi):.1%}")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    _score()
