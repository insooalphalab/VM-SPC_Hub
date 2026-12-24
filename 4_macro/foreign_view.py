"""외국인 시선 — 달러로 셈하는 외국인이 보는 한국 주식(2026-10-15 사용자: "ETF 흐름과 원화 · 달러지수를 연관해 외인 시선 · 자금 유입 · 유출을 매크로 인사이트로").
지금 상태를 보여 주는 동시 지표 칸이다(예측 아님). VM-SPC Core 9.338(2026-10-15): 달러 기준 코스피 · 달러 몫은 동시, 원화 고유 몫은 무관,
외국인 순매수 달러 누적은 지수를 4 – 8개월 뒤따름(역인과), EWY ÷ SPY 3개월만 약한 모멘텀 단서(서술) — 부담 점수에 넣지 않음.

  python foreign_view.py      → data/foreign_view.json (export_exchange.py가 정리본 item `foreign_view`로 싣는다)

1. 달러 기준 코스피 = 코스피 ÷ 원/달러. 1 · 3 · 6개월 달러 수익 = 주가 몫(코스피 원화 수익) + 환율 몫(원화 강약)으로 나눔(로그 분해).
2. 원화 강약 분해(+ = 원화 강세): 전체 = 달러 전체 몫(달러인덱스 주간 변화에 2년 회귀한 기울기 β) + 원화 고유 몫(나머지). 기간은 달력 1 · 3 · 6개월.
3. 외국인 순매수(달러): 코스피 외국인 순매수(백만 원, Core data/_market/investor_kospi.csv — 금요일 갱신) ÷ 그날 원/달러 → 5 · 20 · 60일 누적.
4. 국가 ETF 달러 누적 수익: 한국 EWY · 대만 EWT · 나스닥 QQQ · 브라질 EWZ · 인도 INDA · 일본 EWJ · 신흥국 EEM — 6개월 전 첫 거래일 = 0.
5. ETF 자금 유출입: yfinance가 지금 주식 수만 주므로 etf_shares.csv에 매일 쌓아(collect_ext.py) 주식 수 변화 × 기준가로 자금 유출입을 만든다 — 쌓인 날만큼만.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from foreign_story import _r, story

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
INVESTOR = HERE.parent.parent / "VM-SPC_Core" / "data" / "_market" / "investor_kospi.csv"
KST = timezone(timedelta(hours=9))
ETFS = {"y_ewy": "한국 EWY", "y_ewt": "대만 EWT", "y_qqq": "나스닥 QQQ", "y_ewz": "브라질 EWZ", "y_inda": "인도 INDA",
        "y_ewj": "일본 EWJ", "y_eem": "신흥국 EEM"}
WIN = {"1개월": 1, "3개월": 3, "6개월": 6}          # 달력 개월(두 칸이 같은 기간을 보게)


def build() -> dict:
    df = pd.read_csv(DATA / "macro_ext.csv", index_col=0, parse_dates=True)
    krw, dxy = df["y_krw"].dropna(), df["y_dxy"].dropna()
    inv = pd.read_csv(INVESTOR, usecols=["date", "kospi_close", "foreign_amt", "indiv_amt", "inst_amt", "pension_amt", "fin_inv_amt", "etc_corp_amt"], dtype={"date": str})
    inv.index = pd.to_datetime(inv["date"])
    ks = df["y_ks11"].dropna() if "y_ks11" in df else pd.Series(dtype=float)     # 코스피 일별(yfinance, 매일) — 없으면 투자자 표의 종가
    kospi = ks if len(ks) > 200 else inv["kospi_close"].astype(float)
    out = {"made_at": datetime.now(KST).isoformat(timespec="seconds"), "kospi_date": str(kospi.index[-1].date()),
           "fx_date": str(krw.index[-1].date())}

    # 1. 달러 기준 코스피와 분해(코스피 날짜 기준, 그날 원/달러)
    k = pd.DataFrame({"kospi": kospi, "krw": krw.reindex(kospi.index, method="ffill")}).dropna()
    k["usd"] = k.kospi / k.krw
    dec = {}
    for nm, n in WIN.items():
        a = k[k.index <= k.index[-1] - pd.DateOffset(months=n)]
        if len(a):
            a, b = a.iloc[-1], k.iloc[-1]
            loc, fx = np.log(b.kospi / a.kospi), -np.log(b.krw / a.krw)
            dec[nm] = {"usd": _r((np.exp(loc + fx) - 1) * 100), "local": _r((np.exp(loc) - 1) * 100), "fx": _r((np.exp(fx) - 1) * 100)}
    out["usd_kospi"] = {"value": _r(k.usd.iloc[-1], 4), "decomp": dec}

    # 2. 원/달러 변화 = 달러 전체 몫 + 원화 고유 몫 — 두 시세가 찍히는 시각(아시아 · 미국)이 달라 일별이 아닌 주간(금요일) 로그 변화로
    #    최근 2년 회귀한 기울기를 쓰고, 그 기울기로 기간 변화를 나눈다
    wk = pd.DataFrame({"krw": np.log(krw), "dxy": np.log(dxy)}).dropna().resample("W-FRI").last().diff().dropna()
    yr = wk.iloc[-104:]
    beta = float(np.polyfit(yr.dxy, yr.krw, 1)[0]) if len(yr) > 52 else 1.0
    lv = pd.DataFrame({"krw": np.log(krw), "dxy": np.log(dxy.reindex(krw.index, method="ffill"))}).dropna()
    fxs = {}
    for nm, n in WIN.items():          # 원화 기준(+ = 원화 강세): 전체 = −Δlog(원/달러), 달러 몫 = −β·Δlog(달러인덱스), 원화 고유 = 나머지
        a = lv[lv.index <= lv.index[-1] - pd.DateOffset(months=n)]
        if not len(a):
            continue
        tot, usd = -(lv.krw.iloc[-1] - a.krw.iloc[-1]), -beta * (lv.dxy.iloc[-1] - a.dxy.iloc[-1])
        fxs[nm] = {"won": _r((np.exp(tot) - 1) * 100), "dollar": _r((np.exp(usd) - 1) * 100), "won_own": _r((np.exp(tot - usd) - 1) * 100)}
    out["fx_split"] = {"beta": _r(beta, 2), "split": fxs, "krw": _r(krw.iloc[-1]), "dxy": _r(dxy.iloc[-1], 3)}

    # 3. 외국인 순매수(달러)
    f = pd.DataFrame({"amt": inv["foreign_amt"].astype(float) * 1e6, "krw": krw.reindex(inv.index, method="ffill")}).dropna()
    f["usd"] = f.amt / f.krw
    flows = {}
    for n in (5, 20, 60):
        s = f.usd.iloc[-n:].sum()
        hist = f.usd.rolling(n).sum().dropna().iloc[-756:]           # 최근 3년 안 순위
        flows[f"{n}일"] = {"usd_m": _r(s / 1e6, 0), "rank3y": _r(float((hist <= s).mean()), 2)}
    sg = np.sign(f.usd)
    streak = 0
    for v in sg[::-1]:
        if v != sg.iloc[-1] or v == 0:
            break
        streak += 1
    out["foreign"] = {"flows": flows, "streak": int(streak * sg.iloc[-1]), "date": str(f.index[-1].date())}
    grp = {}
    for col, nm in (("foreign_amt", "외국인"), ("indiv_amt", "개인"), ("inst_amt", "기관"), ("pension_amt", "연기금"), ("fin_inv_amt", "금융투자"), ("etc_corp_amt", "기타법인")):
        x = (inv[col].astype(float) * 1e6 / krw.reindex(inv.index, method="ffill")).dropna()
        h = x.rolling(20).sum().dropna().iloc[-756:]
        grp[nm] = {"usd_m": _r(float(x.iloc[-20:].sum()) / 1e6, 0), "rank3y": _r(float((h <= x.iloc[-20:].sum()).mean()), 2)}
    out["groups"] = grp

    # 4. 국가 ETF 달러 누적 수익(6개월, 첫 날 = 0) — 그림용 주 단위 점 + 지금 값
    start = df.index.max() - pd.DateOffset(months=6)
    series, now = {}, {}
    for col, nm in ETFS.items():
        s = df[col].dropna()
        s = s[s.index >= start]
        if len(s) < 20:
            continue
        cum = (s / s.iloc[0] - 1) * 100
        wk = cum.resample("W-FRI").last().dropna()
        series[nm] = {str(d.date()): _r(v, 1) for d, v in wk.items()}
        now[nm] = {"6개월": _r(cum.iloc[-1], 1), "1개월": _r((s.iloc[-1] / s.iloc[-22] - 1) * 100, 1) if len(s) > 22 else None}
    out["etf"] = {"start": str(start.date()), "series": series, "now": now}

    # 5. ETF 자금 유출입(쌓인 만큼)
    sh_path = DATA / "etf_shares.csv"
    fl = {}
    if sh_path.exists():
        sh = pd.read_csv(sh_path, parse_dates=["date"]).sort_values("date")
        for t, g in sh.groupby("ticker"):
            g = g.dropna(subset=["shares"]).drop_duplicates("date", keep="last")
            if len(g) >= 2:
                d = g.shares.diff() * g.nav.fillna(g.price)
                fl[t] = {"days": int(len(g)), "first": str(g.date.iloc[0].date()), "flow_usd_m": _r(d.sum() / 1e6, 0),
                         "flow_20d_usd_m": _r(d.iloc[-20:].sum() / 1e6, 0), "shares": int(g.shares.iloc[-1])}
            elif len(g) == 1:
                fl[t] = {"days": 1, "first": str(g.date.iloc[0].date()), "shares": int(g.shares.iloc[-1])}
    out["etf_flows"] = fl
    out["story"] = story(df, out, lv, beta)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    r = build()
    (DATA / "foreign_view.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: r[k] for k in ("usd_kospi", "fx_split", "foreign")}, ensure_ascii=False, indent=1))
    print("ETF 6개월:", {k: v["6개월"] for k, v in r["etf"]["now"].items()}, "· 자금 유출입:", r["etf_flows"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
