"""투자 방법 찾기(자산 나누기 · 비중 조절) — docs/투자방법찾기_2026-12-25.md 에 미리 적은 규칙 그대로.

python -X utf8 docs/검증스크립트/asset_mix.py <px.csv · fx.csv 폴더>
px.csv = yfinance 배당 포함 종가(069500.KS SPY IEF GLD ^KS11), fx.csv = FRED DEXKOUS
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HUB = Path(__file__).resolve().parents[2]
START, MID, CUT = "2003-09-01", "2015-01-01", "2025-01-01"
A = ["kr", "us", "bond", "gold"]


def load(folder):
    px = pd.read_csv(Path(folder) / "px.csv", index_col=0, parse_dates=True)
    fx = pd.read_csv(Path(folder) / "fx.csv", index_col=0, parse_dates=True).iloc[:, 0]
    m = pd.read_csv(HUB / "4_macro/data/macro_ext.csv", index_col=0, parse_dates=True,
                    usecols=["date", "k_cd91", "y_gold", "y_krw"], low_memory=False)
    ks = px["^KS11"].dropna()
    days = ks.index
    r = ks.pct_change() + 0.017 / 252
    etf = px["069500.KS"].reindex(days).ffill().pct_change()
    r = r.where(days < "2009-07-01", etf)
    fx = pd.concat([fx, m["y_krw"].dropna().loc[fx.index[-1] + pd.Timedelta(days=1):]])
    gold = m["y_gold"].dropna().pct_change()
    gld = px["GLD"].dropna().pct_change()
    gold = pd.concat([gold[gold.index <= gld.index[0]], gld.iloc[1:]])
    gold = (1 + gold.fillna(0)).cumprod()
    full = pd.date_range("2000-01-01", days[-1])
    p = pd.DataFrame({"kr": (1 + r.fillna(0)).cumprod()})
    for k, s in {"us": px["SPY"].dropna(), "bond": px["IEF"].dropna(), "gold": gold}.items():
        won = (s.reindex(full).ffill() * fx.reindex(full).ffill()).shift(1)  # 미국 값은 하루 늦게 안다
        p[k] = won.reindex(days)
    gap = pd.Series(days, days).diff().dt.days.fillna(1)
    cd = m["k_cd91"].reindex(full).ffill().reindex(days).shift(1)
    p["cash"] = (1 + (cd / 100 * gap / 365).fillna(0)).cumprod()
    return p.loc["2000-02-01":].copy()


def signals(p, L_ma=10, L_mom=12, vol=60, ivol=120, target=.15, month=12):
    """월말 목표 비중. 연 1회짜리는 month 말에만 줄이 있다."""
    me = p.groupby(p.index.to_period("M")).tail(1)
    me = me.iloc[:-1] if me.index[-1] == p.index[-1] and p.index[-1].day < 28 else me
    d = p.pct_change()
    C = A + ["cash"]
    fix = lambda **w: pd.DataFrame([w] * len(me), index=me.index).reindex(columns=C).fillna(0.)
    yr = lambda f: f[(f.index.month == month) | (f.index == f.index[f.index < START][-1])]
    up = (me[A] > me[A].rolling(L_ma).mean()).astype(float)
    mom = me / me.shift(L_mom) - 1
    out = {"보유": fix(kr=1), "미국": fix(us=1),
           "A1": yr(fix(kr=.25, us=.25, bond=.25, gold=.25)), "A2": yr(fix(kr=.5, us=.5)),
           "A3": yr(fix(kr=.6, bond=.4)), "A5": yr(fix(kr=.5, us=1/6, bond=1/6, gold=1/6))}
    iv = 1 / d[A].rolling(ivol).std().reindex(me.index)
    out["A4"] = iv.div(iv.sum(axis=1), axis=0).reindex(columns=C).fillna(0.)

    def trend(w):
        f = pd.DataFrame({a: up[a] * w.get(a, 0) for a in A})
        f["cash"] = 1 - f.sum(axis=1)
        return f
    out["B1"], out["B2"], out["B3"] = trend({"kr": 1}), trend({a: .25 for a in A}), trend({"kr": .5, "us": .5})
    c1, c2 = fix(), fix()
    for t in me.index:
        x = mom.loc[t]
        if x[A].isna().any():
            continue
        b = x[["kr", "us"]].idxmax()
        c1.loc[t, b if x[b] > x["cash"] else "bond"] = 1
        for a in x[A].nlargest(2).index:
            c2.loc[t, a if x[a] > x["cash"] else "cash"] += .5
    out["C1"], out["C2"] = c1, c2
    w = (target / (d["kr"].rolling(vol).std() * 252 ** .5)).clip(upper=1).reindex(me.index)
    out["D1"] = pd.DataFrame({"kr": w, "cash": 1 - w}).reindex(columns=C).fillna(0.)
    return out


def run(p, w, cost=.002):
    """월말 신호 → 다음 거래일 종가에 바꿈. 그 사이 비중은 값 따라 흘러간다."""
    w = w.loc[w.index[w.index < START][-1]:]
    P = p[w.columns].to_numpy()
    pos = p.index.get_indexer(w.index) + 1
    ok = (w.sum(axis=1) > .99).to_numpy() & (pos < len(p))
    W, pos = w.to_numpy()[ok], pos[ok]
    nav, cur, V, turn = np.full(len(p), np.nan), None, 1., 0.
    for i, s in enumerate(pos):
        e = pos[i + 1] if i + 1 < len(pos) else len(p) - 1
        if cur is not None:
            t = np.abs(W[i] - cur).sum() / 2
            V *= 1 - 2 * t * cost
            turn += t
        h = W[i] * P[s:e + 1] / P[s]
        nav[s:e + 1] = V * h.sum(axis=1)
        V = nav[e]
        cur = h[-1] / h[-1].sum()
    s = pd.Series(nav, p.index).dropna().loc[START:]
    return s, turn / (len(s) / 246)


def stat(s, cash, a=None, b=None):
    s = s.loc[a:b]
    c = cash.reindex(s.index)
    n = (s.index[-1] - s.index[0]).days / 365.25
    m, mc = s.resample("ME").last().pct_change().dropna(), c.resample("ME").last().pct_change().dropna()
    x = m - mc
    return dict(cagr=(s.iloc[-1] / s.iloc[0]) ** (1 / n) - 1, cash=(c.iloc[-1] / c.iloc[0]) ** (1 / n) - 1,
                sh=x.mean() / x.std() * 12 ** .5, mdd=(s / s.cummax() - 1).min(), worst=(s / s.shift(246) - 1).min())


SPANS = {"앞": (None, "2014-12-31"), "최근": (MID, None), "최근(25–뺌)": (MID, "2024-12-31")}


def gate(st, base, k):
    return st[k]["sh"] > base[k]["sh"] and st[k]["mdd"] >= base[k]["mdd"] * 2 / 3


def boot(x, y, n=5000, L=12, seed=7):
    """12개월 블록(원형) 부트스트랩 — 위험 대비 수익 차이가 0 이하일 확률."""
    rng, T = np.random.default_rng(seed), len(x)
    i = ((rng.integers(0, T, (n, T // L + 1))[:, :, None] + np.arange(L)) % T).reshape(n, -1)[:, :T]
    f = lambda v: v.mean(axis=-1) / v.std(axis=-1) * 12 ** .5
    return float((f(x[i]) - f(y[i]) <= 0).mean())


def main(folder):
    p = load(folder)
    cash = p["cash"]
    print("기간", p.loc[START:].index[0].date(), p.index[-1].date(), "빈칸", int(p.loc[START:].isna().sum().sum()))
    navs, turns = {}, {}
    for k, w in signals(p).items():
        navs[k], turns[k] = run(p, w)
    S = {k: {n: stat(s, cash, *ab) for n, ab in {**SPANS, "전체": (None, None)}.items()} for k, s in navs.items()}
    for k in S:
        print(f"{k:3}", " | ".join(f"{n} 연{v['cagr']*100:5.1f} 비{v['sh']:.2f} 낙{v['mdd']*100:4.0f}" for n, v in S[k].items()),
              f"| 최악1년 {S[k]['전체']['worst']*100:.0f} 회전 {turns[k]:.1f}")
    print("현금 연", [round(S["보유"][n]["cash"] * 100, 1) for n in SPANS])
    cands = [k for k in S if k not in ("보유", "미국")]
    mon = {k: (navs[k].resample("ME").last().pct_change() - cash.loc[START:].resample("ME").last().pct_change()).dropna() for k in S}
    mon = pd.DataFrame(mon).dropna()
    pv = pd.Series({k: boot(mon[k].to_numpy(), mon["보유"].to_numpy()) for k in cands}).sort_values()
    q = (pv * len(pv) / np.arange(1, len(pv) + 1))[::-1].cummin()[::-1]
    alts = {"짧게": dict(L_ma=8, L_mom=9, vol=40, ivol=60), "길게": dict(L_ma=12, L_mom=15, vol=90, ivol=250),
            "3월": dict(month=3), "6월": dict(month=6), "9월": dict(month=9), "목표12": dict(target=.12), "목표18": dict(target=.18)}
    near = {k: [] for k in cands}
    for n, kw in {**alts, "비용2배": {}}.items():
        for k, w in signals(p, **kw).items():
            if k in near:
                s = run(p, w, .004 if n == "비용2배" else .002)[0]
                if not all(gate({z: stat(s, cash, *SPANS[z])}, S["보유"], z) for z in ("앞", "최근")):
                    near[k].append(n)
    print("\n번호 | 1 앞 최근 | 2 | p q | 4 깨진 것 | 5 25–뺌 | 합격")
    for k in cands:
        g1 = [gate(S[k], S["보유"], z) for z in ("앞", "최근")]
        g2 = all(S[k][z]["cagr"] - S[k][z]["cash"] >= .02 for z in ("앞", "최근"))
        g5 = gate(S[k], S["보유"], "최근(25–뺌)")
        print(k, g1, g2, f"p{pv[k]:.3f} q{q[k]:.3f}", near[k] or "없음", g5, "합격" if all(g1) and g2 and q[k] <= .1 and not near[k] and g5 else "-")
    print("\n나눠 든 것과 비교(위험 대비 수익 차이 0 이하 확률)", {f"{a}-{b}": round(boot(mon[a].to_numpy(), mon[b].to_numpy()), 3)
          for a, b in [("B2", "A1"), ("C2", "A1"), ("A4", "A1"), ("B3", "A2"), ("C1", "A2")]})
    y = pd.DataFrame({k: s.resample("YE").last().pct_change() for k, s in navs.items()})
    print((y * 100).round(0).to_string())
    print("월 수익 상관\n", pd.DataFrame({a: p[a].loc[START:].resample("ME").last().pct_change() for a in A}).corr().round(2))
    pd.DataFrame(navs).to_csv(Path(folder) / "navs.csv")


if __name__ == "__main__":
    main(sys.argv[1])
