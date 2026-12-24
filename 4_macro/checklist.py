"""매크로 체크리스트 — data/macro_ext.csv(collect_ext.py)로 카드별 체크의 값 · 흐름 · 부담 신호를 기계 규칙으로 낸다.
2026-10-15 사용자 결정("내 체크리스트를 만들 수 있게") → 같은 날 흐름 방식으로 다시 짬(VM-SPC Core 9.334 · 9.335, 약함 개선안).
남의 체크리스트 문구 · 판정은 가져오지 않고, 우리 자료로 처음부터.

  python checklist.py            → data/checklist.json (export_exchange.py가 정리본 item `checklist`로 싣는다)

체크마다 형태(FORM)와 부담 방향(d, 원래 값 기준 +1 = 클수록 부담 · −1 = 작을수록 부담)은 9.334 · 9.335 권고 그대로:
- L{n}: 최근 n년 안 원래 값 순위 p(0 – 1) → 신호 = d × (2p − 1)
- F{k}: k개월 변화(가격 · 비율 체크는 원래 가격의 % 변화, 나머지는 값 변화) ÷ 과거 k개월 변화의 표준편차 = z → 신호 = d × clip(z / 2, −1, 1)
- Q: (5년 순위 ≥ 0.5) + (6개월 변화 > 0) ∈ {0, 1, 2} → 신호 = d × (Q − 1)
- 역할: score = 흐름 부담에 넣음 · sync = 동시 지표(지금 시장 상태, 예측 아님 — 9.335) · off = 기록만(빼기 · 역인과 · 표본 부족)
원점수 = score 체크 신호 평균 × 50 + 50(50 = 중립). 보이는 점수 = 2016 – 월말 원점수의 하위 5% · 상위 5% 값을 0 · 100으로 늘린 것(밖은 0 · 100에 붙임, 2026-10-15 사용자). 그 점수의 1/3 · 2/3 값으로 "높음 · 중간 · 낮음"을 붙인다
(9.334: 하위 1/3 달이 상위 1/3 달보다 이후 3 · 6 · 12개월 KODEX 200이 강했음 — 앞 · 최근 · 2006 – 2015 같은 방향, 통계 판정은 아님).
체크 · 카드 표시 등급(검증 아님, 보기용): 신호 ≥ 0.5 높음 · ≥ 0.15 높은 편 · 그 아래 낮음, 카드는 신호 평균 ≥ 0.35 · ≥ 0.10.
월 · 분기 지표는 지금 값은 그대로 쓰고, 과거 월말 부담(문턱 계산)에는 발표 지연 1개월을 둔다(9.334와 같게).
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from checklist_items import (  # noqa: F401 — VM-SPC_Core research가 checklist.이름으로 씀
    AUX, BOARD, CARDS, GLOBAL_DATA, HERE, HYPER, LABEL_STALE, PENDING, PENDING_FORM, POWER, REF_CARDS, S, SPEC, SPEC_ADD, SPEC_REF,
    above_min12, ann3m, basket_idx, chg_n, chg_pct, copper_gold, corr_rate, diff, fed_path, lvl, ma, ma_d, ratio, rel_pct, us_breadth, yoy,
    yoy3,
)
from checklist_words import (  # noqa: F401 — VM-SPC_Core research가 checklist.이름으로 씀
    CREDIT_HOT, CREDIT_KEYS, GRADE_WORD, PLAIN, STRANDS, _snap, change_vs, credit_alert, divergence, events, grade, plain_points, strands,
)

DATA = os.path.join(HERE, "data")
KST = timezone(timedelta(hours=9))
OBS = {"d": 252, "w": 52, "m": 12, "q": 4}          # 1년 관측 수
STALE = {"d": 10, "w": 21, "m": 100, "q": 140}      # 마지막 값이 이보다 오래되면 자료 부족
HIST0 = "2016-01-01"                                # 흐름 부담 문턱(1/3 · 2/3)을 잡는 월말 표본 시작
HIST_PATH = os.path.join(DATA, "checklist_hist.json")
WORD = {"G": "낮음", "A": "높은 편", "R": "높음", "B": "자료 부족", "N": "점수 제외"}
FORM_WORD = lambda f: {"Q": "국면(5년 수준 × 6개월 흐름)"}.get(f, f"{f[1:]}년 순위" if f[0] == "L" else f"{f[1:]}개월 흐름")


def _fmt(v, unit=""):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    if unit == "$bn":
        return f"{v:,.1f}"
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    return f"{v:.2f}" if abs(v) < 100 else f"{v:.1f}"


# ── 신호 ─────────────────────────────────────────────────────────────────
def _series(df, fn) -> pd.Series:
    s = fn(df).dropna()
    s.index = pd.to_datetime(s.index)
    return s[~s.index.duplicated()].sort_index()


def _flowsrc(df, fn, src) -> tuple[pd.Series, bool]:
    if src is None:
        return _series(df, fn), False
    s = S(df, src[1]) if src[0] == "p" else (S(df, src[1]) / S(df, src[2])).dropna()
    s.index = pd.to_datetime(s.index)
    return s.sort_index(), True


def _asof(s: pd.Series, t: pd.Timestamp, fq: str, days=None):
    j = s.index.searchsorted(t, side="right")
    if j == 0 or (t - s.index[j - 1]).days > (days or STALE[fq]):
        return None
    return float(s.iloc[j - 1])


def _rank(s: pd.Series, t: pd.Timestamp, fq: str, years: int, days=None):
    j = s.index.searchsorted(t, side="right")
    if j == 0 or (t - s.index[j - 1]).days > (days or STALE[fq]):
        return None
    n = OBS[fq] * years
    w = s.to_numpy(float)[max(0, j - n):j]
    return float((w <= w[-1]).mean()) if len(w) >= n * 0.5 else None


def _months(idx_end: pd.Timestamp, start="2000-01-31") -> pd.DatetimeIndex:
    return pd.date_range(start, idx_end, freq="ME")


def _zchg(src: pd.Series, pct: bool, k: int, t: pd.Timestamp, fq: str, days=None):
    """t 기준 k개월 변화 ÷ (t까지 월말 k개월 변화의 표준편차, 36개 이상)."""
    ms = _months(t)
    f_ = "d" if pct else fq
    mv = pd.Series([_asof(src, m, f_, days) for m in ms], index=ms, dtype=float)
    cur, past = _asof(src, t, f_, days), _asof(src, t - pd.DateOffset(months=k), f_, days)
    if cur is None or past is None:
        return None, None
    ch = (mv / mv.shift(k) - 1) * 100 if pct else mv - mv.shift(k)
    sd = ch.dropna().std() if ch.notna().sum() >= 36 else None
    c = (cur / past - 1) * 100 if pct else cur - past
    return c, (c / sd if sd else None)


def signal(df, fn, fq, d, form, src, t, lag=False, days=None):
    """t 시점 (신호 −1 – 1, 설명 dict). lag = 월 · 분기 지표 발표 지연 1개월(과거 월말 계산용)."""
    s = _series(df, fn)
    if lag and fq in ("m", "q"):
        s.index = s.index + pd.DateOffset(months=1)
    if s.empty:
        return None, {}
    if form[0] == "L":
        p = _rank(s, t, fq, int(form[1:]), days)
        return (None, {}) if p is None else (d * (2 * p - 1), {"rank": round(p, 3)})
    fsrc, pct = _flowsrc(df, fn, src)
    if lag and fq in ("m", "q") and src is None:
        fsrc = s
    if form[0] == "F":
        c, z = _zchg(fsrc, pct, int(form[1:]), t, fq, days)
        return (None, {}) if z is None else (d * float(np.clip(z / 2, -1, 1)), {"chg": round(c, 3), "z": round(z, 2), "pct": pct})
    p = _rank(s, t, fq, 5, days)                                   # Q
    c, _ = _zchg(fsrc, pct, 6, t, fq, days)
    if p is None or c is None:
        return None, {}
    q = (p >= 0.5) + (c > 0)
    return d * (q - 1), {"rank5": round(p, 3), "chg6": round(c, 3), "q": int(q)}


def _streak(df, fn, src, fq, t) -> int | None:
    """6개월 변화 부호가 같은 쪽으로 몇 개월째(월말 기준, + = 상승 · − = 하락)."""
    fsrc, pct = _flowsrc(df, fn, src)
    ms = _months(t)[-60:]
    v = pd.Series([_asof(fsrc, m, "d" if pct else fq) for m in ms], index=ms, dtype=float)
    ch = (v / v.shift(6) - 1) if pct else v - v.shift(6)
    sg = np.sign(ch.dropna())
    if sg.empty or sg.iloc[-1] == 0:
        return None
    n = 0
    for x in sg[::-1]:
        if x != sg.iloc[-1]:
            break
        n += 1
    return int(n * sg.iloc[-1])


def check(df, label, fn, fq, d, unit, today):
    form, role, src, why = SPEC.get(label, (PENDING_FORM, "new", None, "검증 대기(9.337)"))
    s = _series(df, fn)
    out = {"label": label, "unit": unit, "dir": d, "freq": fq, "form": form, "form_txt": FORM_WORD(form), "role": role, "why": why}
    if s.empty:
        return {**out, "grade": "B", "why": why or "값 없음"}
    v, dt = float(s.iloc[-1]), s.index[-1]
    out.update({"value": round(v, 4), "value_txt": _fmt(v, unit), "date": str(dt.date())})
    if (today - dt).days > LABEL_STALE.get(label, STALE[fq]):
        return {**out, "grade": "B", "why": f"마지막 값 {dt:%m-%d}(오래됨)"}
    st = _streak(df, fn, src, fq, today)
    if st:
        out["streak"] = st
    if role in ("off", "new"):
        return {**out, "grade": None}
    sig, info = signal(df, fn, fq, d if d else 1, form, src, today, days=LABEL_STALE.get(label))
    out.update(info)
    if role == "sync":                                       # 동시 지표 — 방향 없이 흐름만
        return {**out, "grade": None}
    if sig is None:
        return {**out, "grade": "B"}
    out["signal"] = round(sig, 3)
    out["grade"] = grade(sig)
    return out


def card(df, no, title, desc, checks, today):
    cs = [check(df, *c, today) for c in checks]
    sc = [c["signal"] for c in cs if c["role"] in ("score", "aux") and "signal" in c]
    if not sc and any(c["role"] == "ref" for c in cs):          # 참고 카드(점수 밖) — 참고 체크 평균으로 등급만
        sc = [c["signal"] for c in cs if c["role"] == "ref" and "signal" in c]
    m = sum(sc) / len(sc) if sc else None
    g = grade(m, card=True) if m is not None else ("N" if cs and all(c["role"] in ("sync", "off") for c in cs) else "B")
    return {"no": no, "title": title, "desc": desc, "grade": g, "word": WORD[g], "mean": round(m, 3) if m is not None else None,
            "checks": cs, "n_scored": len(sc)}


def burden_at(df, t, lag) -> float | None:
    sig = []
    for _, _, _, cs in CARDS:
        for label, fn, fq, d, unit in cs:
            form, role, src, _ = SPEC[label]
            if role != "score":
                continue
            s, _ = signal(df, fn, fq, d, form, src, t, lag=lag, days=LABEL_STALE.get(label))
            if s is not None:
                sig.append(s)
    return float(np.mean(sig) * 50 + 50) if len(sig) >= 10 else None


def burden_hist(df, today) -> pd.Series:
    """2016 – 월말 흐름 부담(발표 지연 1개월) — 1/3 · 2/3 문턱용. 하루 한 번이라 느려도 됨."""
    ms = pd.date_range(HIST0, today, freq="ME")
    return pd.Series([burden_at(df, t, lag=True) for t in ms], index=ms, dtype=float).dropna()


def board(df):
    rows_out = []
    for name, rows in BOARD:
        R = []
        for label, src, fq, d, unit in rows:
            if isinstance(src, tuple) and len(src) == 3:
                s = (S(df, src[0]) / S(df, src[1])).dropna()
            elif isinstance(src, tuple):
                s = (S(df, src[0]) - S(df, src[1])).dropna()
            else:
                s = S(df, src)
            if len(s) < 6:
                continue
            s.index = pd.to_datetime(s.index)
            a, b = float(s.iloc[-6]), float(s.iloc[-1])
            ch = (b - a) * 100 if unit == "bp" else (b / a - 1) * 100
            arrow = "→" if d == 0 or abs(ch) < (2 if unit == "bp" else 0.5) else ("▲" if ch * d > 0 else "▼")
            R.append({"label": label, "from": round(a, 4), "to": round(b, 4), "chg": round(ch, 2), "unit": unit,
                      "from_date": str(s.index[-6].date()), "date": str(s.index[-1].date()), "arrow": arrow})
        up, dn = sum(r["arrow"] == "▲" for r in R), sum(r["arrow"] == "▼" for r in R)
        rows_out.append({"name": name, "rows": R, "summary": "악화 쪽" if up > dn else ("완화 쪽" if dn > up else "엇갈림")})
    return rows_out


def _load_hist() -> dict:
    try:
        with open(HIST_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def record(r) -> None:
    """오늘 결과를 data/checklist_hist.json에 한 줄(같은 날 다시 돌면 덮어씀, 최근 400개). export_exchange · main만 부른다."""
    h = _load_hist()
    h[r["made_at"][:10]] = _snap(r)
    h = dict(sorted(h.items())[-400:])
    with open(HIST_PATH, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False)


def build() -> dict:
    df = pd.read_csv(os.path.join(DATA, "macro_ext.csv"), index_col=0, parse_dates=True)
    today = pd.Timestamp(datetime.now(KST).date())
    try:
        df["x_breadth"] = us_breadth()
    except Exception:  # noqa: BLE001 — 없으면 그 체크만 자료 부족
        pass
    df["x_hyper"], df["x_power"] = basket_idx(HYPER)(df), basket_idx(POWER)(df)
    cards = [card(df, *c, today) for c in CARDS]
    ref_cards = [card(df, *c, today) for c in REF_CARDS]
    aux = [card(df, *c, today) for c in AUX]
    pending = [card(df, *c, today) for c in PENDING]
    raw_now = burden_at(df, today, lag=False)
    raw_hist = burden_hist(df, today)
    # 2026-10-15 사용자: 원점수가 사실상 30 – 70 사이라 구분이 약함 → 2016 – 월말 원점수의 하위 5% · 상위 5%를 잘라 그 사이를 0 – 100으로 늘림
    # (순서 · 구간은 그대로, 보기 척도만 바꿈). 원점수(raw)도 함께 남긴다.
    a, b = (float(raw_hist.quantile(0.05)), float(raw_hist.quantile(0.95))) if len(raw_hist) >= 24 else (0.0, 100.0)
    k = 100 / (b - a) if b > a else 1.0
    sc = lambda v: None if v is None else float(np.clip((v - a) * k, 0, 100))
    now, hist = sc(raw_now), raw_hist.map(sc)
    lo, hi = (float(hist.quantile(1 / 3)), float(hist.quantile(2 / 3))) if len(hist) >= 24 else (None, None)
    level = None if now is None or lo is None else ("높음" if now >= hi else ("낮음" if now <= lo else "중간"))
    prev = hist.asof(today - pd.DateOffset(months=6)) if len(hist) >= 7 else None   # 6개월 전 월말(9.336: 방향은 3개월보다 6개월 변화가 정보 있음)
    prev = None if prev is None or pd.isna(prev) else float(prev)
    sync = [c for k_ in cards for c in k_["checks"] if c["role"] == "sync"]
    cnt = {g: sum(k_["grade"] == g for k_ in cards) for g in ("G", "A", "R", "B")}
    r = _assemble(df, today, cards, aux, pending, raw_now, raw_hist, a, b, k, sc, now, hist, lo, hi, level, prev, sync, cnt)
    r["ref_cards"] = ref_cards
    r["credit_alert"] = credit_alert(ref_cards)
    r["strands"] = strands(cards)
    r["divergence"] = divergence(r)
    h = _load_hist()
    r["change"] = change_vs(r, h, r["made_at"][:10])
    h2 = dict(h)
    h2[r["made_at"][:10]] = _snap(r)
    r["events"] = events(h2)
    r["plain"] = plain_points(r)
    return r


def _assemble(df, today, cards, aux, pending, raw_now, raw_hist, a, b, k, sc, now, hist, lo, hi, level, prev, sync, cnt) -> dict:
    return {"made_at": datetime.now(KST).isoformat(timespec="seconds"), "data_to": str(df.index.max().date()),
            "burden": round(now, 1) if now is not None else None, "level": level,
            "cut": [round(lo, 1), round(hi, 1)] if lo is not None else None, "burden_6m_ago": round(prev, 1) if prev is not None else None,
            "neutral": round(sc(50.0), 1), "scale_k": round(k, 4),
            "raw": {"burden": round(raw_now, 1) if raw_now is not None else None, "p5": round(a, 1), "p95": round(b, 1),
                    "range": [round(float(raw_hist.min()), 1), round(float(raw_hist.max()), 1)] if len(raw_hist) else None},
            "hist": {str(d.date()): round(v, 1) for d, v in hist.tail(24).items()},
            "count": cnt, "board": board(df), "cards": cards, "aux": aux, "pending": pending, "sync": sync,
            "rule": ("매크로 부담 점수 = 원점수(점수 체크 신호 평균 × 50 + 50)의 2016 – 월말 하위 5% · 상위 5%를 0 · 100으로 늘린 값, 낮을수록 좋음. 체크 형태 · 방향은 VM-SPC Core 9.334 · 9.335 권고(약함 개선안). "
                     "높음 · 낮음 = 2016 – 월말 흐름 부담의 상위 · 하위 1/3. 카드 · 체크 등급은 보기용(검증 아님). 사람 판단 없음")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    r = build()
    with open(os.path.join(DATA, "checklist.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    record(r)
    print(f"흐름 부담 {r['burden']} ({r['level']}, 문턱 {r['cut']}, 6개월 전 {r['burden_6m_ago']}) · 카드 "
          + " · ".join(f"{k}{v}" for k, v in r["count"].items()))
    for b in r["board"]:
        print(f"  [{b['name']}] {b['summary']}: " + " · ".join(f"{x['label']} {x['arrow']}" for x in b["rows"]))
    print("  " + r["divergence"])
    if r["change"]:
        ch = r["change"]
        print(f"  직전({ch['prev_date']}) 대비 부담 {ch['d_burden']} · 카드 " + " · ".join(f"{c['title']} {c['from']}→{c['to']}{c['arrow']}" for c in ch["cards"]))
    for k in r["cards"] + r["ref_cards"] + r["aux"]:
        print(f"  {k['no']:>2}. {k['title']} — {k['word']} ({k['mean']})  "
              + " | ".join(f"{c['label']}[{c['form']}{'' if c['role'] in ('score', 'aux') else '·' + c['role']}] "
                           f"{c.get('signal', '')}{('(' + c['grade'] + ')') if c.get('grade') else ''}" for c in k["checks"]))
    print("  동시 지표: " + " · ".join(f"{c['label']} {c.get('chg', '')}% (z {c.get('z', '')})" for c in r["sync"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
