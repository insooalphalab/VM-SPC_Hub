"""4등분(코스피 · 미국 주식 · 미국 국채 · 금 25%씩, 해마다 다시 맞춤)과 코스피 보유 비교 → ../exchange/4_macro/asset_mix.json

  python asset_mix.py

- 2026-12-25 사용자: "4등분 방법 리포트에도 넣어줘". 마감 리포트 맨 아래 참고 칸이 읽는다. 판단이 아니라 지금 성과 비교만.
- 정의는 docs/투자방법찾기_2026-12-25.md A1과 같다: 원화 환산(환헤지 없음), 미국 종가 · 환율은 하루 늦게 안다고 본다.
- 코스피 = KODEX 200(Core가 받은 일봉, 배당 빠짐), 나머지는 그때마다 배당 포함 종가로 새로 받는다(이어 붙이면 배당이 빠짐).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "exchange" / "4_macro" / "asset_mix.json"
KR = ROOT.parent.parent / "VM-SPC_Core" / "data" / "_scenario" / "069500.csv"
US = {"us": "SPY", "bond": "IEF", "gold": "GLD"}
PEAK_DAYS = 250


def table(kr: pd.Series, us: pd.DataFrame, krw: pd.Series) -> pd.DataFrame:
    """국내 거래일마다 네 자산의 원화 값. 미국 값은 전날까지 나온 것만."""
    full = pd.date_range(min(us.index[0], krw.index[0]), kr.index[-1])
    won = us.reindex(full).ffill().mul(krw.reindex(full).ffill(), axis=0).shift(1)
    return pd.concat([kr.rename("kr"), won.reindex(kr.index)], axis=1).dropna()


def mix(p: pd.DataFrame) -> pd.Series:
    """해마다 마지막 거래일 종가에 25%씩 다시 맞춘 값(첫날 = 1)."""
    out, v, base = [], 1.0, p.iloc[0]
    for _, g in p.groupby(p.index.year):
        s = (g / base).mean(axis=1) * v
        out.append(s)
        v, base = s.iloc[-1], g.iloc[-1]
    return pd.concat(out)


def summary(p: pd.DataFrame) -> dict:
    m, last = mix(p), p.index[-1]
    before = p.index[p.index.year < last.year]
    if len(before) == 0 or len(p) < PEAK_DAYS:
        raise ValueError(f"일봉이 모자람({len(p)}일)")
    pct = lambda s, b: round((s.iloc[-1] / b - 1) * 100, 1)
    of = lambda s: {"ytd": pct(s, s[before[-1]]), "peak": pct(s, s.iloc[-PEAK_DAYS:].max())}
    return {"date": last.strftime("%Y-%m-%d"), "mix": of(m), "kospi": of(p["kr"]),
            "parts": {c: pct(p[c], p[c][before[-1]]) for c in p.columns}}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        import yfinance as yf
        k = pd.read_csv(KR)
        kr = pd.Series(k["close"].to_numpy(float), pd.to_datetime(k["date"].astype(str))).sort_index()
        start = f"{kr.index[-1].year - 2}-12-01"
        c = yf.download([*US.values(), "KRW=X"], start=start, progress=False, auto_adjust=True)["Close"]
        c.index = pd.to_datetime(c.index).tz_localize(None)
        late = [t for t in c if c[t].dropna().empty or (kr.index[-1] - c[t].dropna().index[-1]).days > 7]
        if late:
            raise ValueError(f"오래된 값: {' · '.join(late)}")
        us = pd.DataFrame({n: c[t] for n, t in US.items()}).dropna()
        r = summary(table(kr.loc[start:], us, c["KRW=X"].dropna()))
    except Exception as e:  # noqa: BLE001 — 실패하면 예전 파일을 두고 리포트 ⚠ 줄에 알린다
        print(f"[asset_mix] 실패: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[asset_mix] {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
