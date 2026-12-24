"""매크로 체크리스트 결과를 말로 — 직전 대비 변화 · 사건 · 엇갈림 · 줄기 · 쉬운 풀이 · 신용 경보. checklist.build()가 부른다."""
from __future__ import annotations

import numpy as np
import pandas as pd

CREDIT_HOT = 0.8          # 3년(코어위브 1년) 위험 쪽 상위 10% = 신호 0.8 이상
CREDIT_KEYS = ["오라클 ÷ S&P500(AI 부채 투자 대리)", "코어위브 주가(AI 인프라 신용 대리)", "하이일드 스프레드(OAS)",
               "CCC 이하 스프레드", "CCC − BBB(저신용에만 몰림)"]


def credit_alert(ref_cards) -> dict:
    """AI · 저신용 신용 압박 경보(기계 규칙, 참고): 위 다섯 중 둘 이상이 위험 쪽 상위 10%. 넓은 신용(IG)이 같이 오르는지도 적는다."""
    cs = {c["label"]: c for k in ref_cards if k["no"] == "16" for c in k["checks"]}
    hot = [l for l in CREDIT_KEYS if (cs.get(l) or {}).get("signal", -1) >= CREDIT_HOT]
    ig = (cs.get("투자등급 스프레드(IG, 넓은 신용 기준선)") or {}).get("signal")
    broad = None if ig is None else ("넓은 신용(IG)도 위험 쪽" if ig >= 0.5 else "넓은 신용(IG)은 평소 범위")
    on = len(hot) >= 2
    short = lambda l: l.split("(")[0].strip()
    return {"on": on, "hot": hot, "broad": broad,
            "text": (f"AI · 저신용 쪽 신용 압박 — {' · '.join(short(l) for l in hot)} 위험 쪽 상위 10%(3년, 코어위브는 1년)" + (f", {broad}" if broad else "")) if on else ""}

# 같은 줄기 — 2016 – 월말 점수 체크 신호끼리 상관 0.7 이상 묶음(2026-10-20 계산: 점수 체크 45개 ≈ 독립 정보 9개 분량).
# 겹친 줄기를 하나로 묶어 다시 계산해도 점수는 거의 같았음(지금 79.4 → 78.1, 과거 상관 0.97) → 점수는 그대로 두고 보기에서만 묶어 보여 준다.
STRANDS = [
    ("유가 · 물가 · 금리 줄기", ["브렌트", "WTI", "디젤(난방유) 선물", "10년 기대인플레(BEI)", "근원 PCE 전년비", "미 10년",
                           "기대 경로 몫(10년 − 기간 프리미엄)", "M2 전년비", "역레포 잔고", "엔/달러"]),
    ("정책금리 · 곡선", ["연준 목표 상단", "10년 − 2년"]),
    ("신용 · 금융 스트레스", ["하이일드 ÷ 국채 ETF 한 달", "세인트루이스 금융스트레스"]),
    ("경기 민감 원자재", ["브렌트 흐름", "구리 ÷ 금 ×1000"]),
]


def grade(s: float | None, card=False) -> str:
    if s is None:
        return "B"
    hi, mid = (0.35, 0.10) if card else (0.5, 0.15)
    return "R" if s >= hi else ("A" if s >= mid else "G")


def _snap(r) -> dict:
    ks = r["cards"] + r.get("ref_cards", [])
    return {"burden": r["burden"], "level": r["level"], "alert": (r.get("credit_alert") or {}).get("on"),
            "cards": {k["no"]: [k["grade"], k["mean"], k["title"]] for k in ks},
            "checks": {c["label"]: c["signal"] for k in ks for c in k["checks"] if "signal" in c}}


def change_vs(r, hist: dict, today: str) -> dict | None:
    """직전 기록(오늘 전 가장 최근)과 비교 — 부담 점수 · 카드 등급 · 많이 움직인 체크(2026-10-20)."""
    prev_d = max((d for d in hist if d < today), default=None)
    if not prev_d:
        return None
    p, now = hist[prev_d], _snap(r)
    order = {"G": 0, "A": 1, "R": 2}
    cards = []
    for no, (g, m, title) in now["cards"].items():
        pg = p["cards"].get(no)
        if not pg:
            continue
        dm = None if m is None or pg[1] is None else round(m - pg[1], 3)
        if g != pg[0] or (dm is not None and abs(dm) >= 0.10):
            way = ("▲" if order.get(g, -1) > order.get(pg[0], -1) else "▼") if g != pg[0] else ("▲" if dm > 0 else "▼")
            cards.append({"no": no, "title": title, "from": pg[0], "to": g, "d_mean": dm, "arrow": way})
    dl = [(lab, round(s - p["checks"][lab], 3)) for lab, s in now["checks"].items()
          if s is not None and p["checks"].get(lab) is not None]
    dl.sort(key=lambda x: -abs(x[1]))
    b0 = p.get("burden")
    return {"prev_date": prev_d, "burden_prev": b0, "prev_alert": p.get("alert"),
            "d_burden": None if b0 is None or r["burden"] is None else round(r["burden"] - b0, 1),
            "cards": cards, "checks": [{"label": a, "d": b, "arrow": "▲" if b > 0 else "▼"} for a, b in dl[:6] if abs(b) >= 0.15]}


def events(hist: dict, days: int = 60) -> list[dict]:
    """기록끼리 카드 등급 · 부담 구간이 바뀐 날(추이 그림 표시용)."""
    ds = sorted(hist)
    out = []
    for a, b in zip(ds, ds[1:]):
        A, B = hist[a], hist[b]
        txt = []
        if A.get("level") != B.get("level") and B.get("level"):
            txt.append(f"부담 {A.get('level')}→{B.get('level')}")
        for no, (g, _, title) in B["cards"].items():
            if no in A["cards"] and A["cards"][no][0] != g and g in "GAR" and A["cards"][no][0] in "GAR":
                txt.append(f"{title.split('(')[0].strip()} {A['cards'][no][0]}→{g}")
        if txt:
            out.append({"date": b, "burden": B.get("burden"), "text": " · ".join(txt)})
    cut = (pd.Timestamp(ds[-1]) - pd.Timedelta(days=days)).strftime("%Y-%m-%d") if ds else ""
    return [e for e in out if e["date"] >= cut]


def divergence(r) -> str:
    """상태(부담 구간) vs 가격 반응(1주) — 기계 규칙 한 줄, 방향 판단 없음."""
    lv = r["level"]
    bd = {b["name"]: b["summary"] for b in r["board"]}
    m_, a_ = bd.get("매크로"), bd.get("AI")
    price = f"가격 반응 1주: 매크로 {m_} · AI {a_}"
    if lv == "높음" and m_ == "완화 쪽" and a_ != "악화 쪽":
        return f"괴리 — 상태는 부담 높음인데 {price}(가격이 먼저 풀리는 중)"
    if lv == "낮음" and "악화 쪽" in (m_, a_):
        return f"괴리 — 상태는 부담 낮음인데 {price}(가격이 먼저 반응)"
    if lv == "높음" and "악화 쪽" in (m_, a_):
        return f"같은 방향 — 상태 부담 높음 · {price}"
    if lv == "낮음" and m_ == "완화 쪽":
        return f"같은 방향 — 상태 부담 낮음 · {price}"
    return f"상태 부담 {lv} · {price}"


def strands(cards) -> list[dict]:
    sig = {c["label"]: c.get("signal") for k in cards for c in k["checks"]}
    out = []
    for name, labs in STRANDS:
        v = [sig[l] for l in labs if sig.get(l) is not None]
        if v:
            out.append({"name": name, "n": len(labs), "mean": round(float(np.mean(v)), 3), "grade": grade(float(np.mean(v)), card=True), "labels": labs})
    return out


# ── 쉬운 말로 짚기(2026-10-20 사용자 — "뭔가 변했을 때 어떤 지점이 위험한지 쉬운 말로") ──────────────────
# 기계 규칙 문장. 무엇이 바뀌었나 → 지금 위험한 지점 → 아직 번지지 않은 곳 → 다음에 볼 것. 오를지 · 내릴지는 말하지 않는다.
PLAIN = {   # 카드 번호 → (높을 때 쉬운 말, 다음에 볼 것)
    "1": ("물가 기대가 높게 머물러 금리가 내려오기 어려운 상태", "기대인플레(BEI · 5y5y)가 꺾이는지"),
    "2": ("시장 금리가 정책금리보다 높고 장기금리도 올라 돈 빌리는 비용이 쉽게 안 내려오는 상태", "미 2년 · 10년 금리가 내려오는지"),
    "3": ("신용 낮은 회사들의 자금 사정이 나빠지는 중", "하이일드 ETF가 국채보다 계속 약한지"),
    "4": ("은행이 대출을 조이고 금융 스트레스가 높은 편", "금융스트레스 지수 · 지역은행 주가"),
    "5": ("시장에 도는 돈(역레포 · 재무부 계좌 · 통화량)이 줄어드는 쪽", "역레포 · 재무부 계좌 변화"),
    "6": ("유럽 · 일본 금리나 신흥국 채권 쪽이 흔들리는 중", "일본 10년 · 신흥국 달러채"),
    "7": ("유가가 1년 중 높은 곳이라 물가와 금리를 다시 밀어 올릴 수 있는 자리", "브렌트 한 달 흐름이 꺾이는지"),
    "8": ("엔화 약세 · 한국 주식의 상대 약세 쪽", "엔/달러 · 한국 ÷ S&P500"),
    "9": ("변동성이 커지는 쪽 — 하루하루 흔들림이 큰 구간", "VIX · 채권 변동성(MOVE)"),
    "10": ("반도체 가격이 너무 빨리 올랐거나 시장보다 약해지는 중", "반도체 ÷ S&P500 흐름"),
    "11": ("국내 회사채 · 장단기 금리 쪽 부담", "회사채 AA− · BBB− 스프레드"),
    "12": ("미국 침체 확률 · 정책 불확실성이 높은 편", "침체 확률 · 불확실성 지수"),
    "15": ("AI 관련 가격(메모리 · TSMC · 전력 설비)이 약하고 오르는 종목이 적은 좁은 장", "대형 클라우드 4사가 시장보다 약해지는지 · 200일선 위 종목 비율"),
    "16": ("빚으로 AI에 투자한 기업(오라클 · 코어위브)과 신용 낮은 회사 쪽에서 돈 빌리기가 어려워지는 중",
           "우량 회사채(투자등급) 스프레드가 따라 오르는지 — 오르면 신용 전체로 번지는 것"),
}
GRADE_WORD = {"G": "낮음", "A": "높은 편", "R": "높음"}


def plain_points(r) -> dict:
    ks = r["cards"] + r.get("ref_cards", [])
    title = {k["no"]: k["title"].split("(")[0].strip() for k in ks}
    chk = {c["label"]: c for k in ks for c in k["checks"]}
    ca = r.get("credit_alert") or {}
    changed, risk, ok, watch = [], [], [], []
    ch = r.get("change") or {}
    db = ch.get("d_burden")
    if db is not None and abs(db) >= 3:
        changed.append(f"매크로 부담 점수가 직전({ch['prev_date'][5:]})보다 {abs(db):.0f}점 {'올랐습니다' if db > 0 else '내렸습니다'}.")
    for c in ch.get("cards", []):
        if c["from"] != c["to"] and c["to"] in GRADE_WORD and c["from"] in GRADE_WORD:
            changed.append(f"{title.get(c['no'], c['title'])}: {GRADE_WORD[c['from']]} → {GRADE_WORD[c['to']]}"
                           f"({'나빠짐' if c['arrow'] == '▲' else '나아짐'}).")
    prev_alert = ch.get("prev_alert")
    if ca.get("on") and prev_alert is False:
        changed.append("AI · 저신용 신용 경보가 새로 켜졌습니다.")
    elif not ca.get("on") and prev_alert:
        changed.append("AI · 저신용 신용 경보가 꺼졌습니다.")
    if (r.get("divergence") or "").startswith("괴리"):
        changed.append(r["divergence"].split(" — ")[1] + ".")
    if not changed:
        changed.append("직전과 크게 달라진 곳은 없습니다.")
    hot = [k for k in ks if k["grade"] == "R" and k["no"] in PLAIN]
    hot.sort(key=lambda k: (k["no"] != "16" or not ca.get("on"), -(k["mean"] or 0)))
    for k in hot[:4]:
        risk.append(f"{title[k['no']]} — {PLAIN[k['no']][0]}.")
        watch.append(f"{title[k['no']]}: {PLAIN[k['no']][1]}")
    ig = chk.get("투자등급 스프레드(IG, 넓은 신용 기준선)", {}).get("grade")
    if ca.get("on") and ig == "G":
        ok.append("우량 회사채(투자등급)는 평소 범위 — 신용 문제가 아직 약한 고리에 머물러 있습니다.")
    hy = chk.get("하이퍼스케일러 4 ÷ S&P500 한 달", {}).get("grade")
    if hy == "G" and any(k["no"] in ("15", "16") for k in hot):
        ok.append("대형 클라우드 4사(MSFT · META · GOOGL · AMZN)는 시장보다 강함 — 돈이 AI 전체에서 빠지는 건 아닙니다.")
    calm = [title[k["no"]] for k in r["cards"] if k["grade"] == "G" and k["no"] in PLAIN and not (k["no"] == "3" and ca.get("on"))]
    if ca.get("on") and any(k["no"] == "3" and k["grade"] == "G" for k in r["cards"]):
        ok.append("넓은 하이일드 ETF로 보는 '약한 기업 신용' 카드는 낮음 — 압박이 특정 기업 · 최저 신용(CCC)에 몰려 있다는 뜻입니다.")
    if calm:
        ok.append(f"{' · '.join(calm[:4])} 쪽은 부담 낮음입니다.")
    return {"changed": changed[:4], "risk": risk, "ok": ok[:3], "watch": watch[:4]}
