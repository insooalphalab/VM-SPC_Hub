"""보내는 리포트(HTML) · 요약 카드 · 짧은 글 — '차단기 보드'(2026-12-24 사용자 승인, 배치 프롬프트스튜디오, 그림체 '만화 잉크' — 사용자 선택).

- 값과 판단은 report_data · report_words가 정한 것만 쓴다. 여기서 새 판단 · 전망 문장을 만들지 않는다.
- 보이는 글을 줄이는 것이 목적: 비교는 그림, 되풀이되는 설명은 맨 아래 '읽는 법' 한 곳. 여기서 뺀 자료는 full_report.py(전체 자료, PC 저장)에 있다.
- 등급 표시: 검증됨(꽉 찬 표) = Core 검증 규칙이 낸 판단 · 경고, 참고(점선) = 그 밖. 청산 사건(손절선 닿음 등)에는 등급을 붙이지 않는다.
- 차단기 그림과 '신규 매수 없음' 문구는 Core 판정 값(regime.mass_today · candidates)에서만 나온다.
"""
from __future__ import annotations

import re
from datetime import date as _date

from board_parts import HERE, alert_line, arrow, badge, candles, esc, heat_row, mix_compare, page, pct, range_bar, sgn, won
from art_img import art, coins, css as art_css, gate_scene, load_scene, sea_scene, theme_icon
from report_data import DEEP_TAIL, FLOW_WARN_TAIL, KIND_WORD, _md, _r, absorb_note, regime_kind, data_warning, flow_warn, holding_state
from report_words import (HOT_SHARE, _ck_contrib, _ck_move, _hold_word, _hot_share, _soxx, _tg_signals, _tg_us, _trim, _trim_html,
                          _weekly_themes, kr_day, us_signals)
from signal_log import live_stats

WEEK = "월화수목금토일"
SHORT = {"화장품 · 필수소비재": "화장품·소비재", "금융(은행 · 보험)": "금융", "대형 반도체 · IT": "대형 반도체", "반도체 중소형 · 소부장": "반도체 소부장",
         "원전 · 건설": "원전·건설"}
MONEY_TOP, THEME_TOP, THEME_LOW, SEC_TOP, SEC_LOW, NEWS_N = 5, 6, 3, 5, 3, 3
US_BOLD = 1.0        # 미국 지수 타일을 진하게 칠하는 문턱(%) — 보기 편하려고 정한 값, 매매 규칙 아님
LQ_SHORT = {"회사채 AA− − 국고채(3년)": "회사채 AA−", "회사채 BBB− − 국고채(3년)": "회사채 BBB−", "CP 91일 − CD 91일": "CP − CD",
            "국고채 10년 − 3년": "국고채 10년−3년", "미국 하이일드 스프레드": "미국 하이일드", "미국 투자등급 스프레드": "미국 투자등급", "미국 10년 − 2년": "미국 10년−2년"}


# ── 값 고르기 ─────────────────────────────────────────────────────────────

def _day(d: str) -> str:
    return f"{_md(d)} {WEEK[_date.fromisoformat(d).weekday()]}"


def _short(t: str) -> str:
    return SHORT.get(t, t)


def _kr_date(r: dict) -> str:
    kr = r["srcs"].get("2_kr_market")
    return kr["date"] if kr else r["date"]


def _mass(r: dict) -> dict:
    """대량 복귀일 값 {sectors, cut, today}. 상승장은 돌파 규칙이라 쓰지 않음 → 빈 값."""
    g = r.get("regime")
    if not g or g["state"] == "상승장":
        return {}
    v = (r["srcs"]["2_kr_market"]["_items"].get("mass_recovery") or {}).get("value") or {}
    return v if v.get("cut") else {}


def gate_text(r: dict) -> str:
    n = len(r.get("candidates") or [])
    return f"신규 매수 후보 {n}" if n else "신규 매수 없음"


def exits(r: dict) -> list[tuple[dict, dict]]:
    """기준일에 새로 닿은 청산 사건 — 그날 리포트(와 다음 날 아침판)에서만 맨 위에 크게."""
    return [(h, s) for h in r.get("holdings", []) if (s := holding_state(h))["exit"]]


def cautions(r: dict) -> list[dict]:
    """판단 · 경고 줄 — 보유 판단(추세) → 이탈일 매도 → 수급 경고(마감판만). ok = 검증됨, flow = 수급 쪽 경고."""
    out = []
    for h in r.get("holdings", []):
        s = holding_state(h)
        if s["verdict"] and not s["exit"]:                                # 청산 사건이 난 날은 그 말만(정리와 추세 판단을 함께 내지 않음)
            head, _, more = s["verdict"].partition(" · ")                # "되돌림 주의 · PBR 상단" → 뒤쪽은 작은 글로
            out.append({"name": h["name"], "who": "보유", "head": head, "ok": s["grade"] == "검증됨", "flow": False,
                        "sub": [x for x in (" · ".join(y for y in (s["rank"], more) if y), s["past"]) if x]})
    for h in r.get("holdings", []) + r.get("watch", []):
        who = "보유" if h.get("hold") else "관심"
        t, warn = absorb_note(h)
        if warn:
            a, b = t.split(" — ", 1)
            out.append({"name": h["name"], "who": who, "head": "이탈일 외인·기관 매도", "ok": True, "flow": True, "sub": [f"{a.split()[0]} · {b}"]})
        if r["slot"] == "pm":
            W, _ = flow_warn(h, r["date"])
            f = h.get("flow") or {}
            if W and (k := regime_kind(h)) in KIND_WORD:
                out.append({"name": h["name"], "who": who, "head": KIND_WORD[k],
                            "ok": True, "flow": True, "sub": [f"밤사이 20일 {pct(f['regime']['night20'] * 100, 0)}", "이후 20일 시장보다 약한 경향"] if k == "night" else
                            [f"1년 최저가 뒤 {f['regime']['lowdays']}거래일 · 거래대금 큰 종목", "이후 60일 시장보다 약한 경향"]})
            if W and f.get("pension_flag"):
                out.append({"name": h["name"], "who": who, "head": "연기금 연속 매수",
                            "ok": True, "flow": True, "sub": [f"연기금 {f['pension_streak']}일 연속", FLOW_WARN_TAIL]})
    return out


def signals(r: dict) -> list[tuple[str, str, str]]:
    """참고 신호 (갈래, 대상, 뜻) — 해당하는 날만."""
    S = []
    if r["slot"] == "am":
        day = kr_day(r)
        for s in us_signals(r):
            S.append((f"미국 {s['theme']} · {pct(s['chg'])}", f"국내 {s['kr']}",
                      "이미 반영" if s["already"] else f"{day} 다른 테마보다 {'조금 강한' if s['up'] else '조금 약한'} 경향"))
        sx = _soxx(r)
        if sx:
            S.append((f"SOXX · {pct(sx['chg'])}", "코스피 · 코스닥", "시가에 대부분 반영"))
    else:
        gs = (r.get("themes") or {}).get("groups") or []
        if gs:
            S.append(("내일 · 시가 추격", " · ".join([gs[0]["theme"]] + [g["theme"] for g in gs[1:] if _hot_share(g) >= HOT_SHARE]), "조금 불리한 경향"))
    q = r.get("quarter") or {}
    if (q.get("wti_q_pct") or 0) > 0:
        S.append(("분기 · 유가↑", "에너지화학 · 운송", "다음 분기 강한 경향"))
    if (q.get("curve_q_pp") or 0) > 0:
        S.append(("분기 · 금리차↑", "코스피", "다음 분기 강한 경향"))
    return S


# ── 칸 ───────────────────────────────────────────────────────────────────

def _fold(title: str, body: str) -> str:
    return f'<details><summary>{esc(title)}<i class="cv"></i></summary>{body}</details>'


def _dl(rows: list[tuple[str, str]]) -> str:
    return "<dl>" + "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in rows if b) + "</dl>"


def _header_text(r: dict) -> str:
    return "주말 정리" if r.get("weekend") else f"아침 {_day(r['send'])}" if r["slot"] == "am" else f"국내 마감 {_day(r['date'])}"


def _header(r: dict) -> str:
    t = _header_text(r) + (f" · 미국 {_md(r['date'])} 마감" if r["slot"] == "am" else "")
    dw = data_warning(r)
    return f"<header><b>{t}</b><span>매매 결정은 각자</span></header>" + (f'<div class="dw">{esc(dw)}</div>' if dw else "")


def _exit_head(h: dict, s: dict, size: int) -> str:
    f, t = h.get("facts") or {}, s["track"]
    px = f'<span class="px">{won(f["close"])}<small>{arrow(f["today"])} {abs(f["today"]):.1f}%</small></span>' if f else ""
    return (f'<div class="a1">{art("siren", size)}<span>{esc(h["name"])}<small>{t["d"]}일째 · {_md(t["event_date"])}</small></span>{px}</div>'
            f'<h1>{esc(s["exit"])} <em>정리</em></h1>')


def _alerts(r: dict) -> str:
    ex, ca = exits(r), cautions(r)
    if not ex and not ca:
        return f'<div class="calm">{art("guard", 34)} 경고 없음</div>' if r.get("regime") else ""
    o = ""
    for h, s in ex:
        f = h.get("facts") or {}
        fig = alert_line(h["name"], f["chart"], s["track"], f["close"]) if f.get("chart") and s["track"].get("stop") else ""
        o += f'<div class="alert">{_exit_head(h, s, 46)}{fig}</div>'
    if ca:
        o += '<div class="caut">' + "".join(
            f'<div>{art("warn", 32)}<span class="hd"><b>{esc(c["name"])}</b> <small>{c["who"]}</small></span>{badge(c["ok"])}'
            f'<div class="say"><b>{esc(c["head"])}</b>{"".join(f"<small>{esc(x)}</small>" for x in c["sub"])}</div></div>' for c in ca) + "</div>"
    return o


def _level_bar(stop, target, now, buy=None, w: int = 200) -> str:
    if not (stop and target and now) or target <= stop:
        return ""
    P = lambda v: (v - stop) / (target - stop) * 100
    return f'<div class="bar"><span>손절 {won(stop)}</span>{range_bar(P(now), w, marks=(P(buy),) if buy else ())}<span>목표 {won(target)}</span></div>'


def _buy_now(info: str) -> tuple[float | None, float | None]:
    """Core 카드 문구 "매수가 11,820 → +0.8%" → (매수가, 지금 값)."""
    m = re.search(r"매수가 ([\d,]+) → ([+\-−]?[\d.]+)%", info or "")
    if not m:
        return None, None
    b = float(m.group(1).replace(",", ""))
    return b, b * (1 + float(m.group(2).replace("−", "-")) / 100)


def _hero(r: dict, sub: str) -> str:
    """제목 + 차단기 장면. 그림 · 제목 · 숫자가 같은 Core 판정 값에서 나온다."""
    g, m = r["regime"], _mass(r)
    n = f'<div class="n">복귀 섹터<b>{m["sectors"]}/{m["cut"]}</b></div>' if m else ""
    return (f'<div class="hero"><div class="tx"><div><div class="big">{gate_text(r)}</div><div class="sub">{esc(sub)}</div></div>{n}</div>'
            f'{gate_scene(g["state"], m.get("sectors", 0), m.get("cut", 0), g["mass_today"])}</div>')


def _h2(ic: str, title: str, small: str = "") -> str:
    """칸 제목 — 도트 아이콘 + 이름 + 오른쪽 작은 글(small은 HTML 그대로)."""
    return f'<h2><span class="ht">{art(ic, 32)}{esc(title)}</span>{small if small.startswith("<span") else f"<small>{small}</small>" if small else ""}</h2>'


def _gate(r: dict, title: str = "") -> str:
    g = r.get("regime")
    if g is None:
        return '<section><div class="gt"><div class="big">국내 정리본 없음</div></div><p class="ev">장세 판단을 못 했습니다.</p></section>'
    tail = g["strategy"].removeprefix("신규 매수 없음 · ")
    o = f'<section>{_h2("bank", title) if title else ""}{_hero(r, f"코스피 {g['state']} {g['days']}일째 · {tail}")}'
    for c in r.get("candidates") or []:
        buy, now = _buy_now(c.get("info", ""))
        o += (f'<div class="cand"><b>{esc(c["name"])}</b><small>{esc(_r(c.get("setup", "")))}</small>'
              + (_level_bar(c.get("stop"), c.get("target"), now, buy) or f'<small>{esc(_r(c.get("info", "")))}</small>') + "</div>")
    for w in r.get("observe") or []:
        buy, now = _buy_now(w.get("info", ""))
        o += (f'<div class="wt">{art("scope", 32)}<span><b>{esc(w["name"])}</b> 관찰 · 규칙 아님</span>'
              f'<span class="r">{f"매수가 {pct((now / buy - 1) * 100)}" if buy else ""}</span>{_level_bar(w.get("stop"), w.get("target"), now, buy)}</div>')
    return o + "</section>"


def _hold_detail(h: dict, s: dict) -> str:
    f, fl, c, t = h["facts"], h.get("flow") or {}, h.get("card") or {}, s["track"] or {}
    o = ""
    if s["verdict"]:
        o += f'<p class="vd">{esc(s["rank"])} → {esc(s["verdict"])} {badge(s["grade"] == "검증됨")}</p>'
    if s["note"]:
        o += f'<div class="ev" style="margin:0 0 8px">{esc(s["note"])}</div>'
    if s["past"]:
        o += f'<div class="ev" style="margin:0 0 8px">{esc(_md(t["sig"]) + " " + t["kind"] + " → " if t else "")}{esc(s["past"])}</div>'
    if f.get("chart"):
        o += candles(h["name"], f["chart"], f["close"], (("손절", t.get("stop")), ("목표", t.get("target"))) if t else ())
    cell = lambda k, v, cl="": f'<div>{k}<b class="{cl}">{v}</b></div>'
    kv = [cell("20일", pct(f["r20"]), sgn(f["r20"])), cell("1년", pct(f["r250"], 0), sgn(f["r250"])), cell("1년 고점에서", pct(f["dd250"])),
          cell("거래량", f'{f["vol_ratio"]:.1f}배')]
    if "inst_sum20" in fl:
        kv.append(cell("기관 20일", f'{"+" if fl["inst_sum20"] > 0 else "−"}{won(abs(fl["inst_sum20"]) / 100)}억'))
    if "short_pct20" in fl:
        kv.append(cell("공매도", f'{fl["short_pct20"]:.1f}%'))
    o += f'<div class="kv">{"".join(kv)}</div>'
    for k, rg in (("내일 평소 범위", c.get("next_range")), ("한 달 범위 · 10번 중 8번", f.get("month"))):
        if rg:
            a, b = rg
            o += (f'<div class="wide">{k}{range_bar((f["close"] - a) / (b - a) * 100, 326)}'
                  f'<div class="e"><b>{won(a)}</b><b>{won(b)}</b></div></div>')
    if c.get("pbr") and c.get("pbr_pct") is not None:
        p = c["pbr_pct"] * 100
        o += f'<div class="wide">PBR {c["pbr"]:.2f} · 자기 5년 중 {p:.0f}%{range_bar(p, 326, marks=(80,))}</div>'
    ab, w = absorb_note(h)
    if regime_kind(h) == "deep":
        o += f'<div class="ev">많이 빠지고 기관이 판 종목 — {DEEP_TAIL}</div>'
    ev = ([ab] if ab and not w else []) + list(f.get("events", [])) + ([f'작년 {f["prelim_ly"]} 잠정실적'] if f.get("prelim_ly") else [])
    return o + (f'<div class="ev">{esc(" · ".join(ev))}</div>' if ev else "")


def _hold(r: dict) -> str:
    hs = r.get("holdings") or []
    if not hs:
        return ""
    o = "<section>" + _h2("case", f"보유 {len(hs)}")
    for g in r.get("hold_groups") or []:
        n = len(g["codes"])
        sq = "".join(f'<i{" class=on" if i < n else ""}></i>' for i in range(g["n_hold"]))
        o += f'<div class="grp"><span class="sq">{sq}</span><span><b>{esc(g["theme"])} {n}종목</b>이 같은 재료 · {"오늘" if r["slot"] == "pm" else _md(_kr_date(r))} <b>{pct(g["today"])}</b></span></div>'
    bk = r.get("basket") or {}
    if bk.get("month"):
        o += (f'<p class="ev"><b>{bk["n"]}종목이 {bk["n_eff"]:.1f}종목처럼</b> 움직임 · '
              f'묶음 한 달 범위 {pct(bk["month"][0], 0)} – {pct(bk["month"][1], 0)}</p>')
    vs = [h["facts"]["gap250"] for h in hs if h.get("facts")]
    if not vs:
        return o + '<p class="ev">일봉 값 없음</p></section>'
    warned = {c["name"] for c in cautions(r) if c["flow"]}
    tag_of = lambda h, s: "정리" if s["exit"] else "주의" if h["name"] in warned else "판단" if s["verdict"] else ""
    o += sea_scene([{"name": h["name"], "v": h["facts"]["gap250"], "warn": bool(tag_of(h, holding_state(h)))} for h in hs if h.get("facts")])
    o += (f'<div class="row rh"><span></span><span class="c"><span>20일 전</span><span>누르면 차트</span></span>'
          f'<span style="text-align:right">{"오늘" if r["slot"] == "pm" else _md(_kr_date(r))}</span><span></span></div>')
    for h in hs:
        s, f = holding_state(h), h.get("facts")
        tag = tag_of(h, s)
        nm = f'<span class="nm">{esc(h["name"])}{f"<em>{tag}</em>" if tag else ""}</span>'
        if not f:
            o += f'<div class="row">{nm}<span class="ev">일봉 값 없음</span></div>'
            continue
        cl = [x[3] for x in (f.get("chart") or {}).get("ohlc", [])][-21:]
        ribbon = heat_row([(b / a - 1) * 100 for a, b in zip(cl, cl[1:])]) if len(cl) > 5 else ""
        o += (f'<details class="h"><summary class="row">{nm}<span>{ribbon}</span>'
              f'<span class="ch {sgn(f["today"])}">{pct(f["today"])}</span><i class="cv"></i></summary><div class="in">{_hold_detail(h, s)}</div></details>')
    return o + "</section>"


def _watch(r: dict) -> str:
    ws = sorted((h for h in r.get("watch") or [] if h.get("card")), key=lambda h: -h["card"]["pos"])
    if not ws:
        return ""
    act = sum(bool(h.get("active")) for h in ws)
    warned = {c["name"] for c in cautions(r) if c["who"] == "관심"}
    rows = "".join(f'<div class="bx"><span class="nm">{esc(h["name"])}{art("warn", 17, "주의") if h["name"] in warned else ""}</span>'
                   f'{range_bar(h["card"]["pos"] * 100, 210)}<span class="p">{h["card"]["pos"] * 100:.0f}%</span></div>' for h in ws)
    return ("<section>" + _h2("scope", f"관심 {len(ws)}", f"매수 신호 {act}" if act else "매수 신호 없음")
            + f'<div class="bx bxh"><span></span><span class="c"><span>박스 하단</span><span>상단</span></span><span></span></div>{rows}</section>')


def _bars(rows: list[tuple[str, float, str]]) -> str:
    """0 기준선에서 좌우로 뻗는 막대 — (이름, %, 이름 아래 작은 글)."""
    top, low, z = max(0, *(v for _, v, _ in rows)), min(0, *(v for _, v, _ in rows)), 36
    k = min((100 - z) / top if top else 1e9, z / -low if low else 1e9)
    o = ""
    for n, v, sub in rows:
        v = round(v, 1) or 0.0                         # −0.04%를 파란 0.0%로 보이지 않게
        pos = f"left:{z:.1f}%" if v >= 0 else f"right:{100 - z:.1f}%"
        o += (f'<div class="th ti" style="--z:{z:.1f}%">{theme_icon(n)}<span class="nm">{esc(n)}{f"<small>{esc(sub)}</small>" if sub else ""}</span>'
              f'<span class="b"><i class="{sgn(v)}" style="{pos};width:{max(.8, abs(v) * k):.1f}%"></i></span><span class="v {sgn(v)}">{pct(v)}</span></div>')
    return o


def _themes(r: dict, title: str = "테마") -> str:
    gs = (r.get("themes") or {}).get("groups") or []
    if not gs:
        return ""
    if r.get("weekend"):
        a, b = _weekly_themes(r, 4)
        rows, small = [(_short(g["theme"]), g["r5"], "") for g in a + b[::-1]], "5거래일 평균 등락"
    else:
        cut = gs[:THEME_TOP] + gs[-THEME_LOW:] if len(gs) > THEME_TOP + THEME_LOW else gs
        rows, small = [(_short(g["theme"]), g["avg"], "") for g in cut], "평균 등락"
    return f'<section>{_h2("bars", title, small)}<div style="margin-top:8px">{_bars(rows)}</div></section>'


def _money(r: dict) -> str:
    gs = ((r.get("themes") or {}).get("flow") or {}).get("groups") or []
    gs = sorted((g for g in gs if g.get("heat") and g.get("share_x") is not None), key=lambda g: -g["share_x"])
    if not gs:
        return ""
    heat = lambda g: [x[1] for x in sorted(g["heat"], key=lambda x: x[0]) if x[1] is not None]
    rows = [f'<div class="mo"><span class="nm">{esc(_short(g["theme"]))}</span>{heat_row(heat(g))}'
            f'<span class="m">{coins(g["share_x"])}<b>{g["share_x"]:.1f}</b></span></div>' for g in gs]
    more = (f'<details class="mre"><summary>나머지 {len(rows) - MONEY_TOP}개<i class="cv"></i></summary>{"".join(rows[MONEY_TOP:])}</details>'
            if len(rows) > MONEY_TOP else "")
    return ("<section>" + _h2("coin", "돈이 몰린 곳", "거래대금 몫, 동전 하나 = 평소") + '<div class="mo moh"><span></span>'
            f'<span class="c"><span>20일 전</span><span>{"오늘" if r["slot"] == "pm" else _md(_kr_date(r))}</span></span><span></span></div>'
            + "".join(rows[:MONEY_TOP]) + more + "</section>")


def _us_tiles(r: dict, macro: bool = True) -> str:
    uv = r.get("us_close") or {}
    t = [(n, uv[k]) for n, k in (("S&P500", "S&P500(SPY)"), ("나스닥100", "나스닥100(QQQ)"), ("반도체", "반도체(SOXX)")) if uv.get(k) is not None]
    tile = lambda n, v: f'<div class="{sgn(v) if abs(v) >= US_BOLD else "l"}">{esc(n)}<b class="{sgn(v)}">{pct(v, 2)}</b>{art(("up" if v >= 0 else "down") + ("w" if abs(v) >= US_BOLD else ""), 21)}</div>'
    o = f'<div class="us">{"".join(tile(n, v) for n, v in t)}</div>' if t else ""
    mv, cells = r.get("macro") or {}, []
    for k, n, f in (("US_10Y", "미국 10년", "{:.2f}%"), ("USDKRW", "원/달러", "{:,.1f}"), ("WTI", "WTI", "{:.2f}"), ("HY", "하이일드", "{:.2f}%")):
        x = mv.get(k)
        if x and x.get("value") is not None:
            c, bp = x.get("chg"), x.get("chg_unit") == "bp"
            ch = "" if c is None else f"{'+' if c > 0 else '−' if c < 0 else ''}{abs(c):.{1 if bp else 2}f}{'bp' if bp else '%'}"
            cells.append(f"<div>{n}<b>{f.format(x['value'])}</b>{ch}</div>")
    return o + (f'<div class="mc">{"".join(cells)}</div>' if cells and macro else "")


def _us(r: dict, title: str = "해외") -> str:
    us, b = r["srcs"].get("3_us_market"), _us_tiles(r)
    small = f"미국 {_md(us['date'])} 마감" if us else ""
    return f'<section>{_h2("globe", title, small)}{b}</section>' if b else ""


def _sectors(r: dict) -> str:
    ss = sorted((r.get("us_themes") or {}).get("sectors") or [], key=lambda s: -s["chg"])
    if not ss:
        return ""
    cut = ss[:SEC_TOP] + ss[-SEC_LOW:] if len(ss) > SEC_TOP + SEC_LOW else ss
    return ("<section>" + _h2("bars", "미국 섹터", "작은 글 = 국내 연관 테마") + '<div style="margin-top:8px">'
            + _bars([(s["theme"], s["chg"], s["kr"] if s.get("kr") and s["kr"] != s["theme"] else "") for s in cut]) + "</div></section>")


def _news(r: dict, n: int = NEWS_N) -> str:
    nw = next((x for x in r["ref"] if x["k"] == "뉴스"), None)
    iss = [x for x in (r.get("issues_all") or (nw or {}).get("issues") or []) if x.get("title") and not re.match(r"\d{4}\.\d{2}\.\d{2}\s", x["title"])][:n]   # 날짜로 시작하는 정기 표 글은 뺌
    if not iss:
        return ""
    t = lambda x: (f'<a href="{esc(x["link"])}" style="color:inherit;text-decoration:none">{esc(x["title"][:60])}</a>' if x.get("link") else esc(x["title"][:60]))
    return ("<section>" + _h2("news", "뉴스", "다룬 채널 수") + '<div style="margin-top:6px">'
            + "".join(f'<div class="fv"><span class="n" aria-label="{x["channels"]}채널">{x["channels"]}</span><span>{t(x)}</span></div>' for x in iss)
            + "</div></section>")


def _signals(r: dict) -> str:
    S = signals(r)
    if not S:
        return ""
    return f'<div class="rf">{_h2("bulb", "참고 신호", badge(False))}' + "".join(
        f'<div class="s"><span>{esc(a).replace(" · ", "<br>", 1)}</span><span><b>{esc(b)}</b><br>{esc(c)}</span></div>' for a, b, c in S) + "</div>"


def _burden(r: dict) -> str:
    ck = r.get("checklist")
    if not ck or ck.get("burden") is None:
        return ""
    v, ch = ck["burden"], ck.get("change") or {}
    mv, d = _ck_move(ck), ch.get("d_burden")
    note = " · ".join(x for x in (ck["level"], mv, f"직전 {d:+.1f}".replace("-", "−") if d else "") if x)
    chips = "".join(f"<span>{esc(n)}</span>" for n, x in _ck_contrib(ck)[:3] if x >= 1)
    chips += "".join(f'<span class="w">나빠짐 · {esc(c["title"])}</span>' for c in ch.get("cards", []) if c["arrow"] == "▲")
    if (ck.get("credit_alert") or {}).get("on"):
        chips += '<span class="w">AI · 저신용 신용 압박</span>'
    return (f'<section>{_h2("crate", "매크로 부담", badge(False))}<div class="big2">{v:.0f}<small> / 100 · {esc(note)}</small></div>{load_scene(v)}'
            f'<div class="zl"><span>짐 하나 = 10점</span><span>적을수록 좋음</span></div><div class="chips">{chips}</div></section>')


def _lq_value(i: dict) -> str:
    v, u = i["value"], i["unit"]
    if abs(v) >= 1000:
        return won(v)
    return f"{v:.0f}bp" if u == "bp" else f"{v:.2f}배" if u in ("x", "배") else f"{v:.1f}"


def _liquidity(r: dict) -> str:
    lq = r.get("liquidity")
    if not lq:
        return ""

    def row(i: dict) -> str:
        p = (i.get("risk_pct") or 0) * 100
        # 경보가 1년 위치가 아니라 절대 수준(VKOSPI 등) · 한 달 변화 때문이면 점이 왼쪽에 있어 헷갈린다 → 까닭을 글로
        fig = f'<span class="ab">{esc(i["why"][0])}</span>' if i.get("alert") and p < 90 and i.get("why") else range_bar(p, 170)
        return (f'<div class="lq{" on" if i.get("alert") else ""}"><span class="nm">{esc(LQ_SHORT.get(i["name"], i["name"]))}</span>{fig}'
                f'<span class="v">{_lq_value(i)}</span></div>')

    on, off = [i for i in lq["items"] if i.get("alert")], [i for i in lq["items"] if not i.get("alert")]
    head = '<div class="lq moh"><span></span><span class="c"><span>1년 중 잠잠</span><span>위험</span></span><span></span></div>' if on else ""
    more = f'<details class="mre"><summary>경보 없는 {len(off)}개<i class="cv"></i></summary>{"".join(map(row, off))}</details>' if off else ""
    return f'<section>{_h2("drop", "유동성 · 신용", f"경보 {len(on)}/{len(lq["items"])} · 참고")}{head}{"".join(map(row, on))}{more}</section>'


def _foreign(r: dict) -> str:
    st = ((r.get("foreign_view") or {}).get("story") or {}).get("steps") or []
    if not st:
        return ""
    return (f'<section>{_h2("crowd", "외국인 시선", badge(False))}<div style="margin-top:4px">'
            + "".join(f'<div class="fv"><span class="n">{i}</span><span>{esc(_trim(s["verdict"]))}</span></div>' for i, s in enumerate(st, 1)) + "</div></section>")


GLOSSARY = [
    ("차단기", "횡보 · 하락장에서는 하루에 복귀한 섹터가 기준 수 이상인 날(대량 복귀일)만 새로 산다. 칸이 다 차면 봉이 올라간다."),
    ("검증됨 · 참고", "검증됨은 과거 자료로 확인한 규칙이 낸 판단 · 경고. 참고는 지금 상태를 보여 주는 자료."),
    ("수면 그림", "수면이 250일선(최근 250일 평균). 잠수함은 그 아래, 기구는 그 위에 있는 종목이고 숫자는 얼마나 떨어져 있나."),
    ("동물", "코스피 장세. 곰 = 하락장, 황소 = 상승장, 게 = 횡보 · 전환. 지금 상태일 뿐 전망이 아니다."),
    ("추세 강도", "60일선 · 120일선 · 52주 고가 · 3 – 12개월 수익률 순위의 평균."),
    ("PBR 상단", "PBR이 자기 5년 중 상위 20%. 횡보장의 되돌림 주의 종목 중 이 경우는 이후 덜 약했다. 하락장 강한 종목은 이 경우 표시하지 않는다."),
    ("이탈일", "박스 아래로 깨진 날. 하락장에서는 그날 외인 · 기관이 받아 준 종목이 판 종목보다 이후 20일 나았다."),
    ("수급 경고", "연기금 5일 이상 연속 순매수. 이후 시장보다 약한 경향이라 주의로 본다."),
    ("내일 평소 범위", "평소 움직임대로라면 머무는 범위."),
    ("한 달 범위", "20거래일 뒤 종가가 10번 중 8번 머무는 폭. 방향이 아니라 크기다. 2021 – 2026년 848종목 채점에서 79.7%가 안에 들었고, 크게 움직인 2026년은 76%."),
    ("n종목처럼", "같은 금액으로 나눠 가졌을 때 실제로 위험이 나뉜 종목 수. 1에 가까우면 한 종목에 몰아 산 것과 비슷하다."),
    ("돈이 몰린 곳", "그 묶음이 전체 거래대금에서 차지하는 몫 ÷ 평소 몫. 이후 방향을 말해 주지는 않는다."),
    ("4등분", "코스피 · 미국 주식 · 미국 국채 · 금을 25%씩 원화로 사고 해마다 다시 맞춘 경우. 코스피 보유보다 덜 흔들리고 덜 빠졌지만 더 버는 방법은 아니다. 세금 · 비용은 빼지 않았다."),
]
GLOSSARY_AM = [("매크로 부담", "금리 · 신용 · 환율 등 체크 항목의 흐름을 0 – 100으로 모은 값. 낮을수록 좋다."),
               ("유동성 · 신용", "점이 오른쪽일수록 최근 1년 중 위험한 쪽. 노란 점이 경보.")]


def _fold_money_map(r: dict) -> str:
    m = r.get("money_map") or {}
    if not m.get("count"):
        return ""
    c = m["count"]
    n3 = f'<div class="mm"><div>이틀 연속<b>{c["①"]}</b></div><div>한 주<b>{c["②"]}</b></div><div>한 달<b>{c["③"]}</b></div></div>'
    rows = "".join(f'<div class="th"><span class="nm">{esc(x["name"])}</span>{range_bar(x["any"] / x["n"] * 100, 200)}<span class="v">{x["any"]}/{x["n"]}</span></div>'
                   for x in (m.get("groups") or [])[:8])
    both = next((x["stocks"] for x in m.get("cells") or [] if x["cell"] == "세 층 모두"), [])
    return _fold("거래대금 지도", n3 + rows + _dl([
        ("세 층 모두", " · ".join(x["name"] for x in both[:8])), ("오늘 끊김", " · ".join(x["name"] for x in (m.get("cut") or [])[:8])),
        ("참고", "평소 2배 이상 붙은 종목 수. 몰림 · 끊김 모두 이후 수익과 관계없었음")]))


def _folds(r: dict) -> str:
    ref, mv, ck, g = {x["k"]: x for x in r["ref"]}, r.get("macro") or {}, r.get("checklist") or {}, r.get("regime")
    us, nw = ref.get("해외") or {}, ref.get("뉴스") or {}
    mac = lambda *ks: " · ".join(f"{mv[k].get('name', k)} {mv[k]['value']:,.2f}" for k in ks if mv.get(k) and mv[k].get("value") is not None)
    T = lambda rows: _dl([(a, re.sub(r"20\d\d-(\d\d)-(\d\d)", r"\1/\2", _trim(_r(b)))) for a, b in rows])
    o = _fold_money_map(r) if r["slot"] == "pm" else ""
    o += _fold("해외 · 매크로 · 리포트", T([
        ("코스피 수급", r.get("flows", "")), ("미국 섹터", us.get("t2", "").removeprefix("섹터: ")), ("크게 움직임", us.get("t3", "").removeprefix("큰 움직임: ")),
        ("금리", mac("KR_3Y", "US_2Y", "US_30Y")), ("그 밖", mac("VIX", "DXY", "GOLD", "COPPER")),
        ("매크로 부담", f"{ck['burden']}/100 ({ck['level']}, 낮을수록 좋음)" if r["slot"] == "pm" and ck.get("burden") is not None else ""),
        ("리포트", nw.get("reports", "")), ("종목 기사", nw.get("holdings_news", ""))]))
    if g is not None:
        live = [(f"실전 · {s['name']}", f"{s['n']}건 맞음 {s['hit']:.0%}" + ("" if s["avg"] is None else f" · 평균 {s['avg']:+.2f}%p") + f" (백테스트 {s['bt']})")
                for s in live_stats()]
        o += _fold("판단 근거", T([("장세", g["text"]), ("대량 복귀일", g["mass_text"]), ("규칙 성과", g["why"]), ("장세별 성과", g["nums"]), *live]))
    return f'<div class="fd">{o}{_fold("읽는 법", _dl(GLOSSARY + (GLOSSARY_AM if r["slot"] == "am" else [])))}</div>'


# ── 완성 ──────────────────────────────────────────────────────────────────

def body(r: dict, made: str) -> str:
    """칸 순서: 판단 · 오늘 할 일에 가까운 것 먼저, 느린 배경은 뒤로(2026-10-15 사용자)."""
    if r.get("weekend"):
        parts = [_alerts(r), _us(r, "금요일 미국"), _signals(r), _news(r, 7), _gate(r, "지난주 국내"), _hold(r), _themes(r, "지난주 테마"),
                 _sectors(r), _foreign(r), _burden(r), _liquidity(r)]
    elif r["slot"] == "am":
        parts = [_alerts(r), _us(r, "밤사이 미국"), _signals(r), _gate(r, f"어제 국내 · {_md(_kr_date(r))}"), _hold(r), _sectors(r),
                 _themes(r, "어제 국내 테마"), _money(r), _news(r), _foreign(r), _burden(r), _liquidity(r)]
    else:
        parts = [_alerts(r), _gate(r), _hold(r), _watch(r), _themes(r), _money(r), _us(r), _news(r), _signals(r), mix_compare(r.get("asset_mix"))]
    foot = (f"<footer>국내 {_md(_kr_date(r))} 종가 · {made} 생성 · 투자자별 값은 잠정치일 수 있음<br>"
            "목표가 · 실적 · 투자자별 누적 등은 PC의 전체 자료 파일에 있음</footer>")
    return _trim_html("<main>" + _header(r) + "".join(parts) + _folds(r) + foot + "</main>")


def title(r: dict) -> str:
    return ("주말 정리 " if r.get("weekend") else "아침 리포트 미국 " if r["slot"] == "am" else "국내 마감 리포트 ") + _md(r["date"])


def _css(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8")


def render_board(r: dict, made: str) -> str:
    b = body(r, made)
    return page(b, _css("board.css") + art_css(b), title(r))


def _card_pm(r: dict, rows: list[str], k: int) -> str:
    g = r.get("regime")
    if g:
        names = " · ".join(c["name"] for c in (r.get("candidates") or [])[:3])
        gate = _hero(r, names or f"코스피 {g['state']} {g['days']}일째 · {g['strategy'].removeprefix('신규 매수 없음 · ')}")
    else:
        gate = '<div class="cg"><div class="gt"><div class="big">국내 정리본 없음</div></div></div>'
    gs = (r.get("themes") or {}).get("groups") or []
    ct = ""
    if k and len(gs) >= 2 * k:
        ct = '<div class="ct"><i>강한 테마</i><i>약한 테마</i>' + "".join(
            f'<div>{theme_icon(x["theme"], 34)}<span>{esc(_short(x["theme"]))}</span><b class="{sgn(x["avg"])}">{pct(x["avg"])}</b></div>'
            for p in zip(gs[:k], gs[::-1][:k]) for x in p) + "</div>"
    return gate + "".join(rows) + ct


def _card_am(r: dict, rows: list[str], n_sig: int, macro: bool, scene: bool) -> str:
    g, S, ck = r.get("regime"), signals(r)[:n_sig], r.get("checklist") or {}
    o = (f'<div class="ch1"><span class="ht">{art("globe", 46)}{"금요일 미국" if r.get("weekend") else "밤사이 미국"}</span><small>{_md(r["date"])} 마감</small></div>'
         f'<div class="cg2">{_us_tiles(r, macro)}</div>')
    if S:
        o += ('<div class="cg2">' + "".join(f'<div class="cs"><span>{esc(a)}</span><span><b>{esc(b)}</b> {esc(c)}</span></div>' for a, b, c in S) + "</div>")
    sub = f"어제 국내 · 코스피 {g['state']} {g['days']}일째" if g else ""
    line = f'<div class="ch1">{gate_text(r) if g else "국내 정리본 없음"}<small>{esc(sub)}</small></div>'
    o += (_hero(r, sub) if g and scene else line) + "".join(rows)
    if ck.get("burden") is not None:
        n = max(0, min(10, round(ck["burden"] / 10)))
        o += (f'<div class="cr">매크로 부담 <span class="bx10">{art("crate", 24) * n}</span><b>{ck["burden"]:.0f}</b>{badge(False)}</div>')
    return o


# 카드 구성 — 앞의 것이 넘치면 다음 것. 마감 (경고 줄, 테마 줄), 아침 (경고 줄, 참고 신호 줄, 금리 · 환율 줄, 장면)
CARD_PM = [(3, 4), (3, 3), (3, 2), (2, 3), (2, 2), (2, 1), (2, 0), (1, 0)]
CARD_AM = [(2, 3, True, True), (2, 3, False, True), (2, 2, False, True), (2, 3, True, False), (2, 2, True, False), (2, 2, False, False), (1, 0, False, False)]


def render_card(r: dict, squeeze: int = 0) -> str:
    """텔레그램 요약 카드 HTML(540×675) — board_shot.shot()이 2배로 찍는다. 늘 밝은 화면.
    squeeze = CARD_PM · CARD_AM의 몇 번째 구성을 쓸지. 넘치면 하나씩 올려 다시 부른다(make_card)."""
    css = _css("board.css").split("@media (min-width")[0] + _css("board_card.css")
    ex, pm = exits(r), r["slot"] == "pm"
    rows = [f'<div class="cr">{art("warn", 28)}<span><b>{esc(h["name"])}</b> {esc(s["exit"])} → 정리</span></div>' for h, s in ex[1:]]
    rows += [f'<div class="cr">{art("warn", 28)}<span><b>{esc(c["name"])}</b> {esc(c["head"])}</span>{badge(c["ok"])}</div>'
             for c in cautions(r)]
    lv = CARD_PM if pm else CARD_AM
    room, *opt = lv[min(squeeze, len(lv) - 1)]
    left = len(rows) - room
    o = f'<div class="alert">{_exit_head(*ex[0], 64)}</div>' if ex else ""
    if data_warning(r):
        o += '<div class="dw" style="font-size:16px;padding:8px 24px">⚠ 일부 자료 수집 실패 — 전날 값이 섞였을 수 있음</div>'
    o += _card_pm(r, rows[:room], *opt) if pm else _card_am(r, rows[:room], *opt)
    o += f'<div class="cf"><span>{esc(_header_text(r))}</span><span>{f"경고 {left}건 더 있음 · " if left > 0 else ""}매매 결정은 각자</span></div>'
    return page(_trim_html(f"<main>{o}</main>"), css + art_css(o), "카드")


def board_text(r: dict) -> str:
    """카드에 붙는 짧은 글 — 알림 미리보기와 검색용. 첫 줄 = 가장 급한 것, 숫자는 쓰지 않는다."""
    L = [f"⚠ {h['name']} {s['exit']} → 정리" for h, s in exits(r)]
    g = r.get("regime")
    if g is None:
        kr = "국내 정리본 없음 — 장세 판단 못 함"
    else:
        c = r.get("candidates") or []
        kr = (f"신규 후보: {' · '.join(x['name'] for x in c[:4])}" if c else "신규 매수 없음 · 보유 관리") + f" (코스피 {g['state']}{' · 대량 복귀일' if g['mass_today'] else ''})"
    if r["slot"] == "am":
        us = [x.removeprefix("· ") for x in _tg_us(r)]
        L.append(("금요일 " if r.get("weekend") else "밤사이 ") + " / ".join(us[:1] + us[2:]))
        sig = [x.removeprefix("· ") for x in _tg_signals(r) if not x.startswith("· 분기")]
        if sig:
            L.append(f"{kr_day(r)} 참고: " + " / ".join(sig))
    L.append(kr)
    hold = [f"{h['name']} {_hold_word(s['verdict'])}" for h in r.get("holdings", []) if (s := holding_state(h))["verdict"] and not s["exit"]]
    if hold:
        L.append("보유: " + " · ".join(hold))
    warn = list(dict.fromkeys(c["name"] for c in cautions(r) if c["flow"]))
    if warn:
        L.append("수급 주의: " + " · ".join(warn))
    if data_warning(r):
        L.append("일부 자료 수집 실패 — 전날 값이 섞였을 수 있음")
    return "\n".join(L)


def make_card(r: dict, out) -> dict | None:
    """카드를 찍는다 — 넘치면 줄을 줄여 다시. 돌려주는 값은 board_shot.shot()과 같음(실패하면 None)."""
    import board_shot
    info = None
    for q in range(len(CARD_PM if r["slot"] == "pm" else CARD_AM)):
        info = board_shot.shot(render_card(r, q), out, 540, 675)
        if info is None or not info["overflow"]:
            break
    return info
