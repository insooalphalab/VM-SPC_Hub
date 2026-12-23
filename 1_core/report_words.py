"""리포트 문장 — 값 묶음 r에서 짧은 문장 · 참고 신호 · 텔레그램 글을 만든다. HTML은 만들지 않는다."""
from __future__ import annotations

import json
import re
import sys
from datetime import date as _date

from report_data import EXCHANGE, TITLE, _flow_kind, _holding_split, _josa, _md, _names, _next_day, absorb_note, data_warning


def _kr_brief(r: dict) -> tuple[str, str]:
    """아침 리포트용 어제 국내 두 줄(장세 · 전략 / 보유 판단)."""
    g = r.get("regime")
    kr = r["srcs"].get("2_kr_market")
    if g is None or kr is None:
        return "국내 시장 정리본 없음 — 장세 판단 못 함", ""
    late = " ※기준일 뒤 자료" if kr["_late"] else ""
    l1 = f"코스피 {g['state']} {g['days']}일째 — {g['strategy']} ({_md(kr['date'])} 마감{late})"
    acts, rest = _holding_split(r)
    parts = [f"{n} {b}" + (f" [{v}]" if v else "") for n, b, v in acts]
    if rest:
        parts.append(f"그 밖의 {len(rest)}종목 판단 없음")
    return l1, "보유: " + " · ".join(parts) if parts else "보유 종목 없음"


THEME_ROWS, THEME_NEWS_EXTRA, THEME_NEWS_MIN = 6, 2, 2   # 표: 평균 등락 상위 6 + 뉴스 많은 테마(채널 2 이상) 최대 2 더


def _theme_pick(r: dict) -> tuple[list, list]:
    """(표에 넣을 테마, 약한 테마 2) — 가격 상위 + 뉴스 언급이 많은데 상위에 없는 테마."""
    gs = (r.get("themes") or {}).get("groups") or []
    if not gs:
        return [], []
    rows = gs[:THEME_ROWS]
    seen = {g["theme"] for g in rows}
    news = sorted((x for x in r.get("theme_news", {}).values() if x["channels"] >= THEME_NEWS_MIN and x["theme"] not in seen),
                  key=lambda x: (-x["channels"], -x["msgs"]))[:THEME_NEWS_EXTRA]
    by = {g["theme"]: g for g in gs}
    rows += [by[x["theme"]] for x in news if x["theme"] in by]
    weak = [g for g in gs[::-1][:2] if g["theme"] not in {x["theme"] for x in rows}]
    return rows, weak


# ── 핵심 요약 문장(2026-10-10 사용자: "첫 요약은 간단한 문장으로, 숫자 나열은 아래로") ─────────────────
# 숫자는 괄호 안에 한두 개만. 기준값은 화면 문구용 — 판단 규칙 아님.
MKT_FLAT, SEMI_GAP = 0.3, 1.0                       # 지수 ±0.3% 안 = 보합, 반도체가 시장과 1%p 이상 벌어지면 따로 언급
MACRO_MOVE = {"US_10Y": 5.0, "USDKRW": 0.5, "WTI": 2.0, "VIX": 10.0}   # 이만큼 움직이면 문장에 넣음(bp · % · % · %)


def _core_us(r: dict) -> list[str]:
    S = []
    uv = r.get("us_close") or {}
    spy, qqq, soxx = uv.get("S&P500(SPY)"), uv.get("나스닥100(QQQ)"), uv.get("반도체(SOXX)")
    if spy is not None and qqq is not None:
        m = (spy + qqq) / 2
        d = 1 if m >= MKT_FLAT else -1 if m <= -MKT_FLAT else 0
        idx = f"(S&P500 {spy:+.1f}% · 나스닥100 {qqq:+.1f}%)"
        if soxx is not None and abs(soxx - m) >= SEMI_GAP:
            semi_up = soxx > m
            stem = {1: "올랐", -1: "내렸", 0: "보합이었"}[d]
            joint = "지만" if (d == 1 and not semi_up) or (d == -1 and semi_up) else "고"
            semi = ("강했습니다" if semi_up else "약했습니다") if d == 0 else (
                "더 강했습니다" if semi_up and d > 0 else "강했습니다" if semi_up else "더 약했습니다" if d < 0 else "약했습니다")
            S.append(f"미국 증시는 {stem}{joint}{idx} 반도체는 {semi}(SOXX {soxx:+.1f}%).")
        else:
            S.append(f"미국 증시는 {({1: '올랐습니다', -1: '내렸습니다', 0: '보합이었습니다'})[d]}{idx}.")
    ss = (r.get("us_themes") or {}).get("sectors") or []
    if ss:
        weak = ss[::-1][:2]
        sw, ww = _names(ss), _names(weak, n=2)
        S.append(f"{sw}{_josa(sw, '이', '가')} 강했고, {ww}{_josa(ww, '은', '는')} 약했습니다.")   # 국내 연관은 아래 신호 줄(us_signal_lines)이 맡음
    return S
CK_SHORT = {"1": "물가", "2": "정책 · 장기금리", "3": "신용", "4": "금융여건", "5": "유동성", "6": "해외국채",
            "7": "에너지", "8": "환율", "9": "위험 온도", "10": "반도체 · AI", "11": "한국 금리 · 신용", "12": "경기 · 불확실성", "15": "AI 투자 · 인프라", "16": "AI · 저신용 신용"}


def _ck_high(ck: dict) -> list[str]:
    return [CK_SHORT.get(k["no"], k["title"]) for k in ck["cards"] if k["grade"] == "R"]


def _ck_level(ck: dict) -> str:
    lv = ck.get("level")
    return {"높음": "부담 높음", "낮음": "부담 낮음", "중간": "부담 중간"}.get(lv, "")


# 2026-10-15 사용자: "매크로 부담 점수를 중심으로" — 점수(0 – 100, 50 중립, 낮을수록 좋음) · 구간 · 6개월 흐름(9.336) · 카드별 기여(점)
def _ck_contrib(ck: dict) -> list[tuple[str, float]]:
    """카드별 기여 = 50 ÷ (점수 체크 수) × 그 카드 신호 합 × 척도(scale_k) — 모두 더하면 점수 − 중립(0 · 100에 붙은 날은 조금 어긋남)."""
    sc = [(k["no"], c["signal"]) for k in ck["cards"] for c in k["checks"] if c.get("role") == "score" and "signal" in c]
    if not sc:
        return []
    w = 50 / len(sc) * ck.get("scale_k", 1)
    out = {}
    for no, s in sc:
        out[no] = out.get(no, 0) + w * s
    return sorted(((CK_SHORT.get(no, no), round(v, 1)) for no, v in out.items()), key=lambda x: -x[1])


def _ck_move(ck: dict) -> str:
    p3 = ck.get("burden_6m_ago")
    if p3 is None:
        return ""
    d = ck["burden"] - p3
    return "올라가는 중" if d >= 7 else ("내려가는 중" if d <= -7 else "제자리")


def _core_checklist(r: dict) -> str:
    ck = r.get("checklist")
    if not ck or ck.get("burden") is None:
        return ""
    cb = _ck_contrib(ck)
    up = [f"{n} {v:+.0f}" for n, v in cb if v >= 1][:3]
    dn = [f"{n} {v:+.0f}" for n, v in cb[::-1] if v <= -1][:2]
    p3 = ck.get("burden_6m_ago")
    ch = ck.get("change") or {}
    db = ch.get("d_burden")
    ai = next((k for k in ck.get("ref_cards", []) if k["grade"] in "GAR"), None)
    return (f"매크로 부담 점수 {ck['burden']:.0f}/100 — {_ck_level(ck)} 구간"
            + (f"(6개월 전 {p3:.0f}, {_ck_move(ck)}" + (f" · 직전 대비 {db:+.0f}" if db is not None else "") + ")" if p3 is not None else "")
            + ", 낮을수록 좋음."
            + (f" 올린 쪽: {' · '.join(up)}" if up else "") + (f" / 내린 쪽: {' · '.join(dn)}" if dn else "") + "."
            + (f" AI 투자 · 인프라(참고) {ai['word']}." if ai else "")
            + (f" {(ck.get('credit_alert') or {}).get('text')}." if (ck.get("credit_alert") or {}).get("on") else "")
            + (f" {ck['divergence'].split(' — ')[0]}: 상태와 1주 가격 반응 비교." if ck.get("divergence", "").startswith("괴리") else ""))


def _tg_checklist(r: dict) -> str:
    """텔레그램 — 단어만(숫자 없음): 구간 · 흐름 · 가장 올린 카드."""
    ck = r.get("checklist")
    if not ck or not ck.get("level"):
        return ""
    up = [n for n, v in _ck_contrib(ck) if v >= 1][:3]
    mv = _ck_move(ck)
    worse = [CK_SHORT.get(c["no"], c["title"]) for c in (ck.get("change") or {}).get("cards", []) if c["arrow"] == "▲"][:2]
    ai = next((k for k in ck.get("ref_cards", []) if k["grade"] in "GAR"), None)
    return (f"· 매크로 부담 점수 {ck['level']}" + (f"({mv})" if mv else "") + (f" — {', '.join(up)}" if up else "")
            + (f" · 직전보다 나빠짐: {', '.join(worse)}" if worse else "")
            + (f" · AI 투자 · 인프라(참고) {ai['word']}" if ai else "")
            + (" · AI · 저신용 쪽 신용 압박(참고)" if (ck.get("credit_alert") or {}).get("on") else ""))


# ── 유동성 · 신용 모니터(4_macro liquidity_monitor.json, 2026-10-15 사용자) — 12개 지표 · 경보 · 미국 신용 등급별 · 한 줄 요약 · 주요 이슈. 참고 ──
def _core_liquidity(r: dict) -> str:
    lq = r.get("liquidity")
    if not lq:
        return ""
    n = sum(i.get("alert", False) for i in lq["items"])
    return f"유동성 · 신용 모니터: 경보 {n}개 — {lq['headline']}."


def _tg_liquidity(r: dict) -> list[str]:
    """예시 형태 그대로 숫자 포함(사용자 요청 — 텔레그램 숫자 없음 원칙의 예외)."""
    lq = r.get("liquidity")
    return ["", *lq["telegram"].split("\n")] if lq and lq.get("telegram") else []


def _core_foreign(r: dict) -> str:
    fv = r.get("foreign_view")
    st = (fv or {}).get("story")
    if not st:
        return ""
    return "외국인 시선: " + st.get("chain_words", st["chain"]) + "."


def _tg_foreign(r: dict) -> str:
    """텔레그램 — 단어로 흐름만(숫자 없음): 단계별 판정을 화살표로."""
    st = ((r.get("foreign_view") or {}).get("story")) or {}
    return ("· 외국인 시선: " + st.get("chain_words", st["chain"])) if st.get("chain") else ""


def _core_macro(r: dict) -> str:
    mv = r.get("macro") or {}
    big = []
    for k, cut in MACRO_MOVE.items():
        x = mv.get(k)
        if x and x.get("chg") is not None and abs(x["chg"]) >= cut:
            unit = "bp" if x.get("chg_unit") == "bp" else "%"
            big.append(f"{x['name']} {x['value']:,.2f}{x.get('unit', '') if x.get('unit') == '%' else ''}({x['chg']:+.1f}{unit})")
    if big:
        return "크게 움직인 지표: " + " · ".join(big) + "."
    t10, fx = mv.get("US_10Y"), mv.get("USDKRW")
    tail = " · ".join(s for s in (f"미국 10년 {t10['value']:.2f}%" if t10 else "", f"원/달러 {fx['value']:,.0f}원" if fx else "") if s)
    return "금리 · 환율 · 유가는 큰 변화가 없었습니다" + (f"({tail})." if tail else ".")


def _core_news(r: dict) -> str:
    nw = next((x for x in r["ref"] if x["k"] == "뉴스"), None)
    if not nw or not nw.get("issues"):
        return ""
    top = nw["issues"][0]
    return f"가장 많이 다뤄진 뉴스는 \"{top['title'][:45]}\"({top['channels']}채널)입니다." if top.get("title") else ""


def _core_kr_theme(r: dict) -> str:
    rows, weak = _theme_pick(r)
    if not rows:
        return ""
    gs = (r.get("themes") or {}).get("groups") or []
    when = "어제 국내는" if r["slot"] == "am" else "오늘 국내는"
    return f"{when} {_names(gs[:2])} 테마가 강했고, {_names(gs[::-1][:2])} 테마는 약했습니다."


# ── 검증된 참고 신호(VM-SPC Core 9.277 · 9.282 · 9.283 · 9.286 · 9.294 · 9.296, 2026-10-10) ──────────────────────
# 보이는 곳 = 해당하는 날에만 짧은 한 줄(빈 "신호 없음" 줄은 쓰지 않음), 근거(계산값 · 정의 · 과거 성과 · 검증 번호) = 접힌 칸 "참고 신호 근거".
SIG_MAX = 3                                     # 미국 신호 줄 최대 개수(|σ| 큰 순)
HOT_SHARE = 1 / 3                               # 9.283: 종목 1/3 이상이 +5%인 테마도 1위 테마와 같은 주의


def _kr_rank(r: dict) -> tuple[dict, int]:
    gs = (r.get("themes") or {}).get("groups") or []
    return {g["theme"]: i + 1 for i, g in enumerate(gs)}, len(gs)


def _sig_size(s: dict) -> float:
    return abs(s["z"]) if s.get("z") is not None else abs(s["chg"]) / 2


def us_signals(r: dict) -> list[dict]:
    """미국 섹터 ±1.5σ(또는 ±2%) → 국내 연관 테마. 같은 국내 테마는 한 번(가장 크게 움직인 섹터), 방향이 엇갈리면 뺌,
    직전 국내 거래일에 이미 같은 방향 상위 5(급락이면 하위 5)였으면 '이미 반영'(9.286 D1)."""
    by: dict[str, list] = {}
    for s in (r.get("us_themes") or {}).get("sectors") or []:
        if s.get("signal") and s.get("kr"):
            by.setdefault(s["kr"], []).append(s)
    rank, n = _kr_rank(r)
    out = []
    for kr, xs in by.items():
        if len({x["chg"] > 0 for x in xs}) > 1:
            continue
        s = max(xs, key=_sig_size)
        up, rk = s["chg"] > 0, rank.get(kr)
        out.append({**s, "up": up, "kr_rank": rk, "kr_n": n,
                    "already": rk is not None and ((up and rk <= 5) or (not up and rk > n - 5))})
    return sorted(out, key=lambda x: -_sig_size(x))[:SIG_MAX]


def _soxx(r: dict) -> dict | None:
    sx = next((s for s in (r.get("us_themes") or {}).get("sectors") or [] if s.get("etf") == "SOXX"), None)
    return sx if sx and sx.get("signal") else None


def kr_day(r: dict) -> str:
    """미국 신호가 적용되는 국내 날 — 발송일이 토 · 일이면 "다음 거래일"(2026-10-12 VM-core: 9.286 날짜 규칙 = 미국 D → 다음 국내 거래일).
    평일 국내 휴장(연휴)은 2_kr kr_calendar.json(KIS 휴장일조회 캐시)으로 — 달력에 없는 날은 토 · 일 규칙만."""
    send = r.get("send") or _next_day(r["date"])
    if _date.fromisoformat(send).weekday() >= 5:
        return "다음 거래일"
    try:
        days = json.loads((EXCHANGE / "2_kr_market" / "kr_calendar.json").read_text(encoding="utf-8")).get("days", {})
    except (OSError, ValueError):
        days = {}
    return "다음 거래일" if days.get(send) is False else "오늘"


def us_signal_lines(r: dict) -> list[str]:
    L = [f"{s['theme']} · 미국 {s['chg']:+.1f}% → " + (f"국내 {s['kr']} 이미 반영" if s["already"]
         else f"{kr_day(r)} 국내 {s['kr']} 다른 테마보다 {'조금 강한' if s['up'] else '조금 약한'} 경향") for s in us_signals(r)]   # +0.18%p · 54%(평소 50%) — 9.286
    sx = _soxx(r)
    if sx:
        L.append(f"SOXX {sx['chg']:+.1f}% — 코스피 · 코스닥은 시가에 대부분 반영")
    return L


def _hot_share(g: dict) -> float:
    return g["hot"] / g["n"] if g.get("n") else 0.0


def chase_warning(r: dict) -> str:
    """9.283: 오늘 1위 테마와 +5% 종목이 1/3 이상인 테마 — 한 줄로."""
    gs = (r.get("themes") or {}).get("groups") or []
    if not gs:
        return ""
    top = gs[0]
    names = [f"{top['theme']}(1위" + (f" · +5% 종목 {_hot_share(top):.0%}" if _hot_share(top) >= HOT_SHARE else "") + ")"]
    names += [f"{g['theme']}(+5% 종목 {_hot_share(g):.0%})" for g in gs[1:] if _hot_share(g) >= HOT_SHARE]
    return "내일 시가 추격은 다른 테마보다 조금 불리한 경향 — " + " · ".join(names)   # −0.2%p — 9.283


def quarter_line(r: dict) -> str:
    """분기 국면(9.294 · 9.296) — 해당하는 것만 한 줄, 기준일 붙임. 둘 다 없으면 빈 문자열."""
    q = r.get("quarter") or {}
    parts = []
    if (q.get("wti_q_pct") or 0) > 0:
        parts.append("유가↑ → 다음 분기 에너지화학 · 운송 강한 경향")
    if (q.get("curve_q_pp") or 0) > 0:
        parts.append("금리차 가팔라짐 → 다음 분기 코스피 강한 경향")
    return f"분기 국면: {' · '.join(parts)} ({_md(q.get('asof', ''))} 기준)" if parts else ""


def _live_stats() -> list[dict]:
    try:
        import signal_log
        return signal_log.stats()
    except Exception as ex:  # noqa: BLE001 — 기록이 깨져도 리포트는 나가게
        print(f"[build_report] 실전 기록 읽기 실패: {ex}", file=sys.stderr)
        return []


def core_summary(r: dict) -> list[str]:
    """맨 위 핵심 — 짧은 문장 몇 개. 검증 전 자료라 방향 판단 문장은 쓰지 않는다."""
    if r.get("weekend"):
        S = _core_us(r)[:1] + [_core_news(r).replace("가장 많이 다뤄진", "주말에 가장 많이 다뤄진"), _core_foreign(r), _core_checklist(r), _core_liquidity(r), _core_macro(r)]
    elif r["slot"] == "am":
        S = _core_us(r) + [_core_news(r), _core_kr_theme(r), _core_foreign(r), _core_checklist(r), _core_liquidity(r), _core_macro(r)]
    else:
        S = [_core_kr_theme(r), _core_news(r)]
    return [s for s in S if s]


def ref_signals(r: dict) -> list[str]:
    """검증된 참고 신호 줄(해당하는 날만) — 아침: 미국 섹터 · SOXX, 마감: 추격, 둘 다: 분기 국면. 없으면 빈 목록(블록을 만들지 않음)."""
    S = us_signal_lines(r) if r["slot"] == "am" else [chase_warning(r)]
    return [x for x in S + [quarter_line(r)] if x]


# ── 텔레그램 문안 — 가장 압축(2026-10-11 사용자: "숫자 빼고 중요사항 위주, 텔레그램 → 파일 맨 위 → 아래로 갈수록 자세히") ──
# 단계: ① 텔레그램 = 단어 위주 · 숫자 없음 ② 파일 윗부분 = 문장 + 숫자 한두 개(core_summary · 할 일) ③ 아래 = 표 · 목록 ④ 접힌 칸 = 근거 · 원문.
MACRO_WORD = {"US_10Y": "미국 금리", "USDKRW": "환율", "WTI": "유가", "VIX": "VIX"}


def _hold_word(body: str) -> str:
    return body.split(" · ", 1)[0].strip()          # "이익 실현 고려 · PBR 상단" → "이익 실현 고려"


def _tg_holdings(r: dict) -> list[str]:
    """판단이 있는 보유 종목만(판단 없음은 뺌)."""
    acts, _ = _holding_split(r)
    return [f"· {n} {_hold_word(b)}" for n, b, _ in acts]


def _tg_regime(r: dict) -> str:
    g = r.get("regime")
    if g is None:
        return "국내 정리본 없음 — 장세 판단 못 함"
    when = "첫날" if g.get("days") == 1 else ""
    return f"코스피 {g['state']}{' ' + when if when else ''} — {g['strategy']}" + (" · 🟢 대량 복귀일" if g["mass_today"] else "")


def _tg_warn(r: dict) -> list[str]:
    return ["⚠ 일부 수집 실패 · 전날 자료 섞였을 수 있음(파일 맨 위)"] if data_warning(r) else []


def _tg_kr_themes(r: dict) -> str:
    gs = (r.get("themes") or {}).get("groups") or []
    return f"· 강세 {_names(gs[:2])} / 약세 {_names(gs[::-1][:2])}" if gs else ""


def _tg_money_map(r: dict) -> str:
    """텔레그램 — 단어만: 대금이 평소보다 붙은 시장 · 규모와 묶음(숫자 없음)."""
    m = r.get("money_map") or {}
    segs = [s["seg"] for s in sorted(m.get("segments") or [], key=lambda s: -s["x5"]) if s["x5"] >= 1.1][:2]
    gs = [g["name"] for g in (m.get("groups") or []) if g["l1"] + g["l2"] >= 2][:3]
    if not segs and not gs:
        return ""
    return "· 대금 몰림: " + " / ".join(x for x in (" · ".join(segs), " · ".join(gs)) if x)


def _tg_news(r: dict) -> str:
    nw = next((x for x in r["ref"] if x["k"] == "뉴스"), None)
    iss = [i["issue"] for i in (nw or {}).get("issues", [])[:2] if i.get("issue")]
    return "· 뉴스 " + " / ".join(iss) if iss else ""


def _tg_us(r: dict) -> list[str]:
    L = []
    uv = r.get("us_close") or {}
    spy, qqq, soxx = uv.get("S&P500(SPY)"), uv.get("나스닥100(QQQ)"), uv.get("반도체(SOXX)")
    if spy is not None and qqq is not None:
        m = (spy + qqq) / 2
        s = "미국 " + ("상승" if m >= MKT_FLAT else "하락" if m <= -MKT_FLAT else "보합")
        if soxx is not None and abs(soxx - m) >= SEMI_GAP:
            s += " · 반도체 " + ("강세" if soxx > m else "약세")
        L.append("· " + s)
    ss = (r.get("us_themes") or {}).get("sectors") or []
    if ss:
        L.append(f"· 강세 {_names(ss)} / 약세 {_names(ss[::-1][:2], n=2)}")
    mv = r.get("macro") or {}
    big = [MACRO_WORD[k] + ("↑" if mv[k]["chg"] > 0 else "↓") for k, cut in MACRO_MOVE.items()
           if mv.get(k) and mv[k].get("chg") is not None and abs(mv[k]["chg"]) >= cut]
    L.append("· " + (" · ".join(big) if big else "금리 · 환율 · 유가 잠잠"))
    return L


def _tg_signals(r: dict) -> list[str]:
    """참고 신호를 단어로 — 같은 방향 테마는 한 줄로 묶음."""
    L = []
    if r["slot"] == "am":
        us = us_signals(r)
        for up in (True, False):
            xs = [s["kr"] for s in us if s["up"] == up and not s["already"]]
            if xs:
                L.append(f"· 국내 {' · '.join(xs)} {'조금 강한' if up else '조금 약한'} 경향")   # 효과 크기에 맞춤(+0.18%p · 54%) — 9.286
        done = [s["kr"] for s in us if s["already"]]
        if done:
            L.append(f"· {' · '.join(done)}{_josa(done[-1], '은', '는')} 이미 반영")
        if _soxx(r):
            L.append("· 반도체 큰 움직임 — 지수는 시가에 반영")
    else:
        gs = (r.get("themes") or {}).get("groups") or []
        if gs:
            names = [gs[0]["theme"]] + [g["theme"] for g in gs[1:] if _hot_share(g) >= HOT_SHARE]
            L.append(f"· 내일 {' · '.join(names)} 시가 추격 불리")
    q = r.get("quarter") or {}
    qs = (["유가↑ → 에너지 · 운송"] if (q.get("wti_q_pct") or 0) > 0 else []) + (["금리차↑ → 코스피"] if (q.get("curve_q_pp") or 0) > 0 else [])
    if qs:
        L.append("· 분기: " + " · ".join(qs) + " 우호")
    return L


def _weekly_themes(r: dict, k: int = 3) -> tuple[list, list]:
    """지난주(5거래일 r5) 테마 상위 · 하위 k."""
    gs = [g for g in (r.get("themes") or {}).get("groups") or [] if g.get("r5") is not None]
    gs.sort(key=lambda g: -g["r5"])
    return gs[:k], gs[::-1][:k] if len(gs) > k else []


def telegram_weekend(r: dict) -> str:
    L = [f"🗞 주말 정리 — 미국 {_md(r['date'])} 마감 · 주말 뉴스"] + _tg_warn(r)
    L += ["", "■ 금요일 미국"] + _tg_us(r)
    iss = [i["issue"] for i in r.get("issues_all", [])[:5] if i.get("issue")]
    if iss:
        L += ["", "■ 주말 뉴스", "· " + " / ".join(iss)]
        hn = list(dict.fromkeys(x["names"] for x in r.get("holdings_news", [])))
        if hn:
            L.append("· 종목 기사 " + " · ".join(hn[:4]))
        rv = r.get("reports", {}).get("value") or {}
        up, dn = [x["name"] for x in rv.get("상향", [])[:2]], [x["name"] for x in rv.get("하향", [])[:2]]
        if up or dn:
            L.append("· 목표가 " + " / ".join(x for x in (f"상향 {' · '.join(up)}" if up else "", f"하향 {' · '.join(dn)}" if dn else "") if x))
    sig = _tg_signals(r)
    if sig:
        L += ["", "■ 오늘 신호" if kr_day(r) == "오늘" else "■ 다음 거래일 신호"] + sig
    L += ["", "■ 지난주 국내", "· " + _tg_regime(r)] + _tg_holdings(r)
    top, bot = _weekly_themes(r, 2)
    if top:
        L.append(f"· 주간 강세 {_names(top)}" + (f" / 약세 {_names(bot)}" if bot else ""))
    return "\n".join(L)


def telegram_text(r: dict) -> str:
    if r.get("weekend"):
        return telegram_weekend(r)
    if r["slot"] == "am":
        L = [f"🌐 {TITLE['am']} — 미국 {_md(r['date'])} 마감"] + _tg_warn(r)
        L += ["", "■ 밤사이"] + _tg_us(r) + [x for x in (_tg_news(r), _tg_checklist(r), _tg_foreign(r)) if x]
        sig = _tg_signals(r)
        if sig:
            L += ["", "■ 오늘 신호" if kr_day(r) == "오늘" else "■ 다음 거래일 신호"] + sig
        L += ["", "■ 어제 국내", "· " + _tg_regime(r)] + _tg_holdings(r)
        L += _tg_liquidity(r)
        return "\n".join(L)
    L = [f"📊 {TITLE['pm']} {_md(r['date'])}"] + _tg_warn(r) + [_tg_regime(r)]
    if r.get("regime") is None:
        return "\n".join(L)
    L += ["", "■ 할 일"]
    L.append("· 신규 " + (" · ".join(c.get("name", "") for c in r["candidates"]) if r["candidates"] else "없음"))
    L += _tg_holdings(r)
    fl = [f"{h['name']}({k})" for h in r.get("holdings", []) + r.get("watch", [])
          if (k := " · ".join(x for x in (_flow_kind(h, r["date"]), "이탈일 외인·기관 매도" if absorb_note(h)[1] else "") if x))]
    if fl:
        L.append("· 수급 주의 " + " · ".join(fl))
    L += ["", "■ 흐름"] + [x for x in (_tg_kr_themes(r), _tg_money_map(r), _tg_news(r)) if x]
    sig = _tg_signals(r)
    if sig:
        L += ["", "■ 신호"] + sig
    return "\n".join(L)


# 검증 번호(9.xxx) — 값(+9.8 · 9.11% · 0.9배)과 구분: 앞에 숫자 · 부호 · 점 없음, 뒤에 숫자 · % · σ · 배 없음
_REF = r"(?<![\d+\-−.,])9\.\d{1,3}(?:\s*[A-Z]\d|\s*[①-⑩])?(?![\d%.σ배])"
_TRIM = [re.compile(p) for p in (r"\s*\([^()<>]*" + _REF + r"[^()<>]*\)", r"\s*[—–]\s*" + _REF + r"(?:\s*·\s*" + _REF + r")*",
                                  r"(?:\s*·)?\s*대량 복귀일 근거 " + _REF + r"(?:\s*·\s*" + _REF + r")*",
                                  r"\s*\(전환 기간\)", r"\.?\s*기계 규칙 · 검증 전\(참고\)", r"\s*→ 동시 지표 · 기록")]


def _trim(t: str) -> str:
    """자료에서 온 설명문에서 검증 번호 · 이력 꼬리를 뺌 — 화면엔 지금 기준만."""
    for p in _TRIM:
        t = p.sub("", t or "")
    return t.strip(" ·,;")


def _trim_html(h: str) -> str:
    """태그 밖 글자에만 _trim 규칙 적용(텔레그램 문안 <pre>는 그대로)."""
    out = []
    for part in re.split(r"(<pre[\s\S]*?</pre>|<[^>]+>)", h):
        if part and not part.startswith("<"):
            for p in _TRIM:
                part = p.sub("", part)
        out.append(part)
    return "".join(out)


US_TOP, US_LOW = 5, 3   # 미국 섹터: 강한 5 + 약한 3
