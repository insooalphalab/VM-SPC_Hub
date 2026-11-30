"""거래대금 지도(2026-11-30 사용자 — 외부 "머니맵" 자료의 관점을 우리 데이터로) — 평소보다 거래대금이 크게 붙은 종목을
세 시간대로 거르고 시장 · 규모 → 업종 → 테마 → 종목으로 좁혀 보는 상태 지도. 방향 판단 없음(돈이 붙은 곳만, 오를지는 모름).

  python money_map.py [YYYY-MM-DD]   → 확인용 출력. 평소에는 export_exchange.py가 money_map.json으로 실음

정의(외부 자료의 기준선을 그대로 쓰지 않고 우리 쪽 파라미터로 둠 — `MULT` 등):
- 대상: 매일 갱신되는 일봉이 있는 종목(테마 묶음 바스켓 · Core _scenario · theme_extra, 약 600 – 800, 코스피 상위 400 · 코스닥 상위 200 중심),
  직전 20거래일 평균 거래대금 ≥ MIN_TV(10억), 스팩 · 우선주 제외. 거래대금 = 종가 × 거래량.
- ① 이틀: 어제 · 오늘 모두 그날 대금 ≥ 그날 직전 20일 평균 × MULT(2).   (평소가 날마다 밀림 — "어제까지와 비교해 튀었나")
- ② 한 주: 최근 5거래일 중 3일 이상, 기준 = 5일 창 시작 전 20일 평균(고정 — 며칠째 큰 종목의 평소가 같이 커지는 걸 막음).
- ③ 한 달: 최근 20거래일 중 5일 이상, 기준 = 20일 창 시작 전 20일 평균(고정).
- 칸: 세 층 소속 조합(한 종목 한 칸). 끊김: 어제까지 이틀 이상 연속이었는데 오늘 기준 미달.
- 시장 · 규모: KIS 종목 마스터(Core state) 시가총액 순위 — 코스피 1 – 100 대형 · 101 – 300 중형 · 그 밖 소형, 코스닥 1 – 100 · 101 – 400 · 그 밖.
- 묶음: theme_map.json 상위군, 없으면 Core state/sector_map.json(ETF 기준 종목은 그 ETF 주제 — 휴머노이드로봇 · 우주항공 등, 아니면 거래소 업종).
범위가 코스닥 상위 200 정도라 외부 자료(전 종목 2,500여 개)보다 코스닥 중소형이 덜 잡힌다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "core"))
from themes import DATA, GROUPS  # noqa: E402
from theme_extra import EXTRA, price_file  # noqa: E402

CORE_STATE = ROOT.parent.parent / "VM-SPC_Core" / "state"
MAP = ROOT / "theme_map.json"
MULT, MIN_TV, BASE_N, LOOK = 2.0, 1e9, 20, 70
LAYERS = ("①", "②", "③")
CELL_NAME = {(1, 1, 1): "세 층 모두", (1, 1, 0): "이틀 + 한 주", (1, 0, 0): "이틀만", (1, 0, 1): "이틀 + 한 달",
             (0, 1, 1): "한 주 + 한 달", (0, 1, 0): "한 주만", (0, 0, 1): "한 달만"}
TIER_CUT = {"kospi": (100, 300), "kosdaq": (100, 400)}
MKT_NAME = {"kospi": "코스피", "kosdaq": "코스닥"}


def _master() -> dict[str, dict]:
    """KIS 종목 마스터(Core가 7일마다 받음, 읽기만) → 코드: 이름 · 시장 · 규모. 보통주 · 스팩 제외 규칙은 Core universe_all과 같게."""
    out = {}
    for m, tail in (("kospi", 228), ("kosdaq", 222)):
        f = CORE_STATE / f"{m}_code_master.txt"
        if not f.exists():
            continue
        rows = []
        for ln in f.read_text(encoding="utf-8").splitlines():
            p2, code, name = ln[-tail:], ln[:9].strip(), ln[21:len(ln) - tail].strip()
            if "ST" not in p2[:3] or len(code) != 6 or not code.endswith("0") or "스팩" in name:
                continue
            try:
                cap = int(p2[-15:-6])
            except ValueError:
                cap = 0
            rows.append((cap, code, name))
        rows.sort(reverse=True)
        big, mid = TIER_CUT[m]
        for i, (cap, code, name) in enumerate(rows, 1):
            out[code] = {"name": name, "mkt": m, "tier": "대형" if i <= big else ("중형" if i <= mid else "소형"), "cap_rank": i}
    return out


ETF_HOUSE = ("TIGER", "KODEX", "PLUS", "ACE", "HANARO", "RISE", "SOL", "KoAct", "TIMEFOLIO", "KBSTAR", "ARIRANG", "KOSEF", "WON", "1Q")


def _clean(label: str) -> str:
    """업종 라벨 다듬기 — 시장 이름 · ETF 운용사 이름 빼기(ETF 기준 종목은 그 ETF 주제가 묶음 이름)."""
    s = label.replace("코스피 ", "").replace("코스닥 ", "").strip()
    for h in ETF_HOUSE:
        if s.startswith(h + " "):
            s = s[len(h) + 1:]
    return s.replace("코리아", "").replace("포커스", "").replace("Fn ", "").strip() or "미분류"


def _sector() -> dict[str, str]:
    f = CORE_STATE / "sector_map.json"
    if not f.exists():
        return {}
    m = json.loads(f.read_text(encoding="utf-8"))
    return {c: _clean(v.get("label", "")) for c, v in m.items()}


def _universe() -> list[str]:
    codes = set()
    for _, bs, _ in GROUPS:
        for b in bs:
            codes |= {p.stem for p in (DATA / b).glob("*.csv")}
    for d in (DATA / "_scenario", EXTRA):
        if d.exists():
            codes |= {p.stem for p in d.glob("*.csv")}
    return sorted(c for c in codes if len(c) == 6 and c.isdigit())


def compute(day: str) -> dict:
    master, sector = _master(), _sector()
    tmap = json.loads(MAP.read_text(encoding="utf-8")) if MAP.exists() else {"stocks": {}}
    theme = {c: v["group"] for c, v in tmap.get("stocks", {}).items() if v.get("group") != "기타"}
    t0 = pd.Timestamp(day)
    rows = []
    for c in _universe():
        info = master.get(c)
        f = price_file(c)
        if info is None or f is None:
            continue
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=["date", "close", "volume"]).tail(LOOK)
        d.index = pd.to_datetime(d["date"].astype(str))
        d = d[d.index <= t0]
        if len(d) < 45 or d.index[-1] != t0:
            continue
        tv = (d["close"] * d["volume"]).astype(float)
        prior = tv.shift(1).rolling(BASE_N, min_periods=BASE_N).mean()
        if not prior.iloc[-1] >= MIN_TV:
            continue
        ratio = tv / prior
        b5 = tv.iloc[-5 - BASE_N:-5].mean()                 # 한 주 창 시작 전 20일(고정)
        b20 = tv.iloc[-20 - BASE_N:-20].mean()              # 한 달 창 시작 전 20일(고정)
        l1 = bool(ratio.iloc[-1] >= MULT and ratio.iloc[-2] >= MULT)
        n5 = int((tv.iloc[-5:] >= MULT * b5).sum()) if b5 > 0 else 0
        n20 = int((tv.iloc[-20:] >= MULT * b20).sum()) if b20 > 0 else 0
        run = 0                                              # 오늘까지 연속 일수(그날 기준)
        for x in ratio.iloc[::-1]:
            if x >= MULT:
                run += 1
            else:
                break
        prev_run = 0                                         # 어제까지 연속 일수
        for x in ratio.iloc[-2::-1]:
            if x >= MULT:
                prev_run += 1
            else:
                break
        cl = d["close"].astype(float)
        rows.append({"code": c, "name": info["name"], "mkt": info["mkt"], "tier": info["tier"], "cap_rank": info["cap_rank"],
                     "sector": sector.get(c) or "미분류", "theme": theme.get(c) or sector.get(c) or "미분류",
                     "l1": l1, "l2": n5 >= 3, "l3": n20 >= 5, "n5": n5, "n20": n20, "run": run,
                     "r_y": round(float(ratio.iloc[-2]), 2), "r_t": round(float(ratio.iloc[-1]), 2),
                     "cut": prev_run >= 2 and ratio.iloc[-1] < MULT,
                     "ret5": round(float(cl.iloc[-1] / cl.iloc[-6] - 1) * 100, 1), "ret20": round(float(cl.iloc[-1] / cl.iloc[-21] - 1) * 100, 1),
                     "tv": float(tv.iloc[-1]), "tv5": float(tv.iloc[-5:].mean()), "tv20p": float(tv.iloc[-25:-5].mean())})
    if not rows:
        return {"date": day, "note": f"{day} 봉이 있는 대상 종목 없음"}
    D = pd.DataFrame(rows)
    D["cell"] = [CELL_NAME.get((int(a), int(b), int(c))) for a, b, c in zip(D.l1, D.l2, D.l3)]
    hit = D[D.cell.notna()]

    # 시장 · 규모 6칸 — 5일 평균 대금 ÷ 직전 20일 평균(배), 대금 비중 변화, 층별 개수
    seg = []
    tot5, tot20 = D.tv5.sum(), D.tv20p.sum()
    for m in ("kospi", "kosdaq"):
        for t in ("대형", "중형", "소형"):
            g = D[(D.mkt == m) & (D.tier == t)]
            if len(g) < 10:                                   # 표본이 너무 적은 칸(코스닥 소형 등 — 우리 범위 밖)은 뺌
                continue
            seg.append({"seg": f"{MKT_NAME[m]} {t}", "n": int(len(g)), "x5": round(float(g.tv5.sum() / g.tv20p.sum()), 2),
                        "share20": round(float(g.tv20p.sum() / tot20 * 100), 1), "share5": round(float(g.tv5.sum() / tot5 * 100), 1),
                        "l1": int(g.l1.sum()), "l2": int(g.l2.sum()), "l3": int(g.l3.sum()), "ret5_med": round(float(g.ret5.median()), 1)})

    def by(col: str) -> list[dict]:
        out = []
        for k, g in D.groupby(col):
            h = g[g.cell.notna()]
            if h.empty:
                continue
            out.append({"name": k, "n": int(len(g)), "l1": int(g.l1.sum()), "l2": int(g.l2.sum()), "l3": int(g.l3.sum()),
                        "any": int(len(h)), "pct": round(len(h) / len(g) * 100), "names": h.sort_values("cap_rank").name.tolist()[:6]})
        return sorted(out, key=lambda x: -x["any"])

    cells = []
    for key in ("세 층 모두", "이틀 + 한 주", "이틀만", "이틀 + 한 달", "한 주 + 한 달", "한 주만", "한 달만"):
        g = hit[hit.cell == key].sort_values(["mkt", "cap_rank"])
        if g.empty:
            continue
        cells.append({"cell": key, "n": int(len(g)), "ret5_med": round(float(g.ret5.median()), 1), "ret20_med": round(float(g.ret20.median()), 1),
                      "stocks": g[["code", "name", "mkt", "tier", "sector", "theme", "r_y", "r_t", "run", "n5", "n20", "ret5", "ret20"]]
                      .assign(mkt=lambda z: z.mkt.map(MKT_NAME)).to_dict("records")})
    cut = D[D.cut].sort_values("cap_rank")
    return {"date": day, "rule": {"mult": MULT, "min_tv": MIN_TV, "base_n": BASE_N},
            "n_universe": int(len(D)), "n_hit": int(len(hit)),
            "count": {"①": int(D.l1.sum()), "②": int(D.l2.sum()), "③": int(D.l3.sum())},
            "kosdaq_share": {k: int((D[D[c]].mkt == "kosdaq").sum()) for k, c in (("①", "l1"), ("②", "l2"), ("③", "l3"))},
            "segments": seg, "groups": by("theme")[:14], "cells": cells,
            "cut": [{"code": r.code, "name": r.name, "r_t": r.r_t} for r in cut.itertuples()][:10]}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    day = sys.argv[1] if len(sys.argv) > 1 else pd.Timestamp.today().strftime("%Y-%m-%d")
    r = compute(day)
    if "note" in r:
        print(r["note"])
        return 0
    print(f"{day} 대상 {r['n_universe']} · 걸림 {r['n_hit']} · 층 {r['count']} · 코스닥 {r['kosdaq_share']}")
    for s in r["segments"]:
        print(f"  {s['seg']}: 5일 대금 {s['x5']}배 · 비중 {s['share20']} → {s['share5']}% · ①{s['l1']} ②{s['l2']} ③{s['l3']}")
    for t in r["groups"][:10]:
        print(f"  묶음 {t['name']}: ①{t['l1']} ②{t['l2']} ③{t['l3']} — {' · '.join(t['names'][:4])}")
    for c in r["cells"]:
        print(f"  [{c['cell']}] {c['n']}개 · 5일 중간 {c['ret5_med']}% — " + " · ".join(s["name"] for s in c["stocks"][:6]))
    print("  끊김: " + " · ".join(f"{x['name']}({x['r_t']}배)" for x in r["cut"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
