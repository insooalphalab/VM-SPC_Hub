"""전체 자료 리포트(HTML) — 표 · 근거까지 다 있는 판. PC의 results/에 저장만 하고 텔레그램으로는 보내지 않는다(보내는 것은 board.py)."""
from __future__ import annotations

import os
import sys
from datetime import datetime

from report_data import FLOW_WARN_TAIL, KST, RESULTS, ROLES, ROLE_NAME, TITLE, _e, _md, _r, absorb_note, data_warning, flow_warn, holding_state
from report_words import (
    HOT_SHARE, THEME_NEWS_MIN, US_LOW, US_TOP, _hot_share, _kr_brief, _soxx, _theme_pick, _trim, _trim_html, _weekly_themes,
    core_summary, quarter_line, ref_signals, us_signals,
)
from full_macro import _html_checklist, _html_foreign, _html_liquidity
from report_theme import GOLDEN_THEME
from core_charts import charts_html

# 판단 안내는 맨 위 한 줄만(2026-10-10 사용자: "판단은 개별로 알아서 한 줄만 가장 위에 — 너무 자주 반복") — 칸마다 붙이지 않는다
TOP_LINE = "※ 판단은 검증된 규칙만 · 매매 결정은 각자"   # 2026-10-11 VM-core 점검(사용자 승인) — 본문의 판단 줄과 맞춤


def flow_evidence_html(r: dict) -> str:
    """접힌 칸 '수급 경고 근거' — 해당 종목이 하나라도 있을 때만."""
    hs = r.get("holdings", []) + r.get("watch", [])
    rows = [(h, *flow_warn(h, r["date"])) for h in hs]
    rows = [x for x in rows if x[1] or x[2]]
    if not rows:
        return ""
    kr = r["srcs"].get("2_kr_market") or {}
    sd = ((kr.get("_items") or {}).get("flow_flags") or {}).get("value", {}).get("short_date")
    P = ['<details class="fold"><summary>수급 경고 근거</summary><table><tr><th>종목</th><th>연기금 연속</th><th>기관 20일 중 순매수</th><th>공매도 비중 20일</th><th>매물대</th></tr>']
    for h, _, _ in rows:
        f = h["flow"]
        sp = f"{f['short_pct20']}% · 상위 {max(1, round((1 - f['short_rank']) * 100))}%" if "short_pct20" in f else "–"
        ov = f"{f['overhang']:.0%} · 상위 {max(1, round((1 - f['overhang_rank']) * 100))}%" if "overhang" in f else "–"
        P.append(f"<tr><td>{_e(h['name'])}{'' if h.get('hold') else ' (관심)'}</td><td>{_e(f.get('pension_streak', '–'))}일</td>"
                 f"<td>{_e(f.get('inst_days20', '–'))}일 · 합 {f.get('inst_sum20', 0) / 100:+,.0f}억</td><td>{_e(sp)}</td><td>{_e(ov)}</td></tr>")
    P.append("</table>")
    P.append("<p>경고 = 연기금 연속 순매수 5일 이상 · 기관합계 20일 중 15일 이상 순매수(20일 합 > 0) — 보유 · 관찰 주의용, 매수 신호 아님.</p>")
    P.append(f"<p>참고 = 공매도 거래대금 비중 20일 평균 상위 10%(기준일 {_e(sd or '–')}) · 매물대 = 250일 거래량 중 현재가 위 0 – 20% 구간 비중 상위 10%.</p>"
             "<p>투자자별 값은 16:00 기준 KRX 잠정치일 수 있음.</p></details>")
    return "".join(P)


def _live_stats() -> list[dict]:
    try:
        import signal_log
        return signal_log.stats()
    except Exception as ex:  # noqa: BLE001 — 기록이 깨져도 리포트는 나가게
        print(f"[build_report] 실전 기록 읽기 실패: {ex}", file=sys.stderr)
        return []


def signal_evidence_html(r: dict) -> str:
    """접힌 칸 '참고 신호 근거' — 오늘 계산값 · 정의 · 과거 성과 · 검증 번호. 오늘 보이는 신호가 하나도 없으면 칸을 만들지 않음."""
    P = []
    if r["slot"] == "am":
        us = us_signals(r)
        if us:
            P.append("<p><b>미국 섹터 → 국내 테마</b></p><table><tr><th>미국 섹터</th><th>ETF</th><th>등락</th><th>σ배수</th>"
                     "<th>국내 테마</th><th>어제 국내 순위</th><th>표시</th></tr>")
            for s in us:
                z = "–" if s.get("z") is None else f"{s['z']:+.1f}"
                rk = f"{s['kr_rank']} / {s['kr_n']}" if s.get("kr_rank") else "–"
                P.append(f"<tr><td>{_e(s['theme'])}</td><td>{_e(s['etf'])}</td><td>{s['chg']:+.1f}%</td><td>{z}</td>"
                         f"<td>{_e(s['kr'])}</td><td>{rk}</td><td>{'이미 반영' if s['already'] else ('조금 강한 경향' if s['up'] else '조금 약한 경향')}</td></tr>")
            P.append("</table><p>신호 = 미국 섹터 ETF 등락 ÷ 60일 표준편차 ±1.5 이상(또는 ±2%). 다음 국내 거래일 그 테마가 다른 테마보다 평균 +0.18%p(같은 방향 54%, 평소 50%) — 매매 규칙 아님.</p>")
        sx = _soxx(r)
        if sx:
            z = "" if sx.get("z") is None else f", σ {sx['z']:+.1f}"
            P.append(f"<p><b>SOXX → 지수</b> — SOXX {sx['chg']:+.1f}%{z}. 갭 같은 방향 85 – 91%, 장중 · 3일 추가는 0 근처.</p>")
    else:
        gs = (r.get("themes") or {}).get("groups") or []
        if gs:
            hot = [g for g in gs if _hot_share(g) >= HOT_SHARE]
            rows = [gs[0]] + [g for g in hot if g is not gs[0]]
            P.append("<p><b>1위 · 무더기 급등 테마 추격 주의</b> — " + " · ".join(
                f"{_e(g['theme'])} 평균 {g['avg']:+.1f}% · +5% 종목 {g['hot']}/{g['n']}" for g in rows)
                + ". 다음 날 시가에 사면 다른 테마보다 평균 −0.2%p, 이긴 비율 42%(평소 47%).</p>")
    if quarter_line(r):
        q = r.get("quarter") or {}
        P.append(f"<p><b>분기 국면</b>({_e(_md(q.get('asof', '')))} 기준, 직전 63거래일 평균 − 그 앞 63거래일 평균) — "
                 + " · ".join(x for x in (f"WTI {q['wti_q_pct']:+.1f}%" if "wti_q_pct" in q else "",
                                          f"10Y-2Y {q['curve_q_pp']:+.2f}%p" if "curve_q_pp" in q else "") if x) + "</p>")
        if (q.get("wti_q_pct") or 0) > 0:
            P.append("<p>유가 상승 분기 → 다음 분기 에너지화학 +8.6%p · 운송 +10.4%p(다른 테마 대비), 10년 중 8번.</p>")
        if (q.get("curve_q_pp") or 0) > 0:
            P.append("<p>10Y-2Y 가팔라진 분기 → 다음 분기 코스피 +12.3% vs 나머지 −1.2%, 7번 중 5번.</p>")
    live = _live_stats()
    if live:
        P.append("<p><b>실전 기록</b>(리포트에 나간 신호의 실제 결과) — " + " · ".join(
            f"{_e(s['name'])} {s['n']}건 맞음 {s['hit']:.0%}" + ("" if s["avg"] is None else f" 평균 {s['avg']:+.2f}%p")
            + f"(백테스트 {_e(s['bt'])})" for s in live) + ". 표본이 적어 참고만.</p>")
    return ('<details class="fold"><summary>참고 신호 근거</summary>' + "".join(P) + "</details>") if P else ""


# ── HTML ────────────────────────────────────────────────────────────────

BASE_CSS = """
  * { box-sizing:border-box; }
  body { background:var(--bg); color:var(--tx); margin:0 auto; }
  a { color:inherit; border-bottom:1px dotted var(--dim); text-decoration:none; }
  .sub { color:var(--dim); font-size:0.75rem; }
  .market { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 10px; padding:12px 14px; margin:12px 0 8px;
            border:1px solid var(--line); background:var(--card); }
  .market.up b { color:var(--up); } .market.dn b { color:var(--dn); } .market.side b { color:var(--warn); }
  .market .mf { color:var(--tx); font-weight:700; } .market .mx { flex-basis:100%; color:var(--mut); font-size:0.78rem; }
  h2 { font-size:0.8rem; color:var(--mut); font-weight:600; margin:22px 0 6px; letter-spacing:.3px; }
  .card { background:var(--card); border:1px solid var(--line); padding:12px 14px; margin-bottom:8px; }
  .row { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 10px; padding:6px 0; border-bottom:1px solid var(--line); }
  .row:last-child { border-bottom:0; }
  .row .nm { min-width:96px; } .row .tx { flex:1; min-width:180px; }
  .badge { font-size:0.7rem; color:var(--dim); border:1px solid var(--line); padding:1px 8px; white-space:nowrap; }
  .muted { color:var(--mut); font-size:0.82rem; }
  .ref { border-left:3px solid var(--line); }
  .ref .row { font-size:0.85rem; } .ref .k { color:var(--dim); font-size:0.72rem; min-width:44px; }
  .late { color:var(--warn); font-size:0.72rem; }
  details.fold { margin-top:8px; border:1px solid var(--line); background:var(--card); padding:8px 12px; font-size:0.8rem; color:var(--mut); }
  details.fold > summary { cursor:pointer; font-weight:600; }
  details.fold table { width:100%; border-collapse:collapse; margin-top:6px; }
  details.fold th, details.fold td { padding:3px 4px; text-align:left; border-bottom:1px solid var(--line); vertical-align:top; }
  details.fold p { margin:6px 0; line-height:1.6; }
  .warnbox { border-color:var(--warn); color:var(--warn); font-size:0.85rem; }
  .fw { color:var(--warn); font-size:0.78rem; }
  h2 .no { display:inline-block; min-width:1.4em; color:var(--dim); font-family:'IBM Plex Mono',monospace; }
  .ok { color:var(--up); } .partial { color:var(--warn); } .failed { color:var(--dn); }
  .core .sig-h { margin:10px 0 2px; font-size:0.72rem; color:var(--dim); border-top:1px dashed var(--line); padding-top:8px; }
  .core ul.sig li { font-size:0.85rem; }
  .core ul { margin:0; padding-left:18px; } .core li { margin:4px 0; line-height:1.65; font-size:0.9rem; }
  .tl .it { padding:9px 0; border-bottom:1px solid var(--line); }
  .tl .it:last-of-type { border-bottom:0; }
  .tl .h { display:flex; flex-wrap:wrap; align-items:baseline; gap:2px 8px; font-size:0.88rem; }
  .tl .h b { font-weight:700; }
  .tl .d { margin-top:3px; font-size:0.78rem; color:var(--mut); line-height:1.6; }
  .tl .up { color:var(--up); } .tl .dn { color:var(--dn); }
  .tl .tag { font-size:0.68rem; color:var(--warn); border:1px solid var(--line); padding:0 6px; }
  .tl .tag.new { color:var(--dim); }
  .tl .chip { font-size:0.7rem; color:var(--mut); border:1px solid var(--line); padding:0 6px; border-bottom:1px solid var(--line); }
  .tl .sep { margin-top:8px; padding-top:6px; font-size:0.7rem; color:var(--dim); border-top:1px dashed var(--line); }
  .tl p.sub { margin:6px 0 0; line-height:1.6; }
  .tm table { width:100%; border-collapse:collapse; font-size:0.8rem; }
  .tm th { color:var(--dim); font-weight:500; font-size:0.7rem; text-align:left; padding:3px 6px 3px 0; border-bottom:1px solid var(--line); }
  .tm td { padding:5px 6px 5px 0; border-bottom:1px solid var(--line); vertical-align:top; white-space:nowrap; }
  .tm td.top { white-space:normal; color:var(--mut); }
  .tm .up { color:var(--up); } .tm .dn { color:var(--dn); }
  .tm p.sub { margin:6px 0 0; }
  @media (max-width:520px) { .tm table { font-size:0.72rem; } .tm th:nth-child(4), .tm td:nth-child(4) { display:none; } }
  @media (max-width:520px) { .row .nm { min-width:0; } }
"""


# GOLDEN_THEME은 .badge를 IBM Plex Mono로 그려 한글 자간이 벌어진다("판 단 없 음") — 배지만 한글 글꼴로(테마 뒤에 둬야 이김)
BADGE_FIX = "<style>.badge { font-family:'Noto Sans KR',-apple-system,\"Malgun Gothic\",sans-serif; font-variant-numeric:normal; }</style>"


def _html_kr(r: dict) -> list[str]:
    """국내 마감 리포트 윗부분 — 장세 · 전략 한 줄과 오늘 할 일."""
    P: list[str] = []
    g = r.get("regime")
    if g is None:
        P.append('<div class="market side"><b>국내 시장 정리본 없음</b><span class="mx">장세 판단을 못 했습니다 — 2_kr_market 상태를 확인하세요.</span></div>')
    else:
        cls = {"상승장": "up", "하락장": "dn"}.get(g["state"], "side")
        P.append(f'<div class="market {cls}"><b>코스피 {_e(g["state"])} {_e(g["days"])}일째</b>'
                 f'<span class="mf">{_e(g["strategy"])}</span>'
                 f'<span class="mx">{_e(g["favor"])}</span>'
                 f'<span class="mx">{"🟢 오늘 대량 복귀일 · " if g["mass_today"] else "대량 복귀일 아님 · "}{_e(g["mass_text"].split("·", 1)[-1].strip())}</span></div>')

        # 2. 오늘 할 일
        P.append("<h2>오늘 할 일</h2>")
        P.append('<div class="card">')
        if r["candidates"]:
            for c in r["candidates"]:
                P.append(f'<div class="row"><span class="nm">{_e(c.get("name"))}</span><span class="tx">{_e(c.get("setup", ""))} · '
                         f'손절 <span class="px">{c.get("stop", 0):,}</span> · 목표 <span class="px">{c.get("target", 0):,}</span></span>'
                         f'<span class="badge on">신규 후보</span></div>')
        else:
            P.append('<div class="row"><span class="nm">신규 후보</span><span class="tx">없음 — 규칙 충족 0개</span></div>')
        for o in r["observe"]:
            P.append(f'<div class="row"><span class="nm">{_e(o["name"])}</span><span class="tx muted">{_e(_r(o.get("info", "")))}</span>'
                     f'<span class="badge">관찰 · 거래 규칙 아님</span></div>')
        P.append("</div>")
        P += _html_holdings(r)
        if r["watch"]:
            nw_ = sum(bool(flow_warn(h, r["date"])[0]) for h in r["watch"])
            P.append('<details class="fold"><summary>관심 종목 ' + str(len(r["watch"])) + "개 — 매수 신호 없음"
                     + (f" · 수급 경고 {nw_}" if nw_ else "") + "</summary><table>")
            for h in r["watch"]:
                W, R = flow_warn(h, r["date"])
                fw = (f'<br><span class="fw">⚠ {_e(" · ".join(W))} — {FLOW_WARN_TAIL}</span>' if W else "") + \
                     (f'<br><span class="sub">참고: {_e(" · ".join(R))}</span>' if R else "")
                P.append(f'<tr><td>{_e(h["name"])}</td><td>{_e(_r(h.get("head", "")))}{fw}</td><td>{_e(_r(h.get("verdict", "")))}</td></tr>')
            P.append("</table></details>")
    return P


# ── 보유 종목 세 층(2026-10-15 사용자 승인) ─────────────────────────────────────────────
# ① 경고 = 검증된 수급 경고만(flow_warn) · ② 추세 = 250일선 이격 × 120일선 방향 + Core 추세 강도(9.330 · 9.342: 이어지는 쪽, 끝은 모름)
# ③ 사실 · 위험 = 예측 아님(2_kr holding_facts.py 값). 맨 위에 같은 테마 묶음(60일 상관).
HOLD_CSS = """
 .hgrp { border-left:3px solid var(--warn); } .hgrp .gh { font-size:0.75rem; color:var(--warn); font-weight:700; margin-bottom:4px; }
 .hgrp .gl { font-size:0.85rem; line-height:1.65; }
 .hc .hh { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 10px; padding-bottom:6px; border-bottom:1px solid var(--line); margin-bottom:4px; }
 .hc .hn { font-weight:700; font-size:0.95rem; } .hc .hb { font-weight:700; } .hc .hh .badge { margin-left:auto; }
 .ly { display:flex; gap:10px; padding:4px 0; font-size:0.84rem; line-height:1.6; }
 .lk { min-width:56px; color:var(--dim); font-size:0.74rem; padding-top:2px; } .lk.w { color:var(--warn); }
 .lt { flex:1; } .hc .up, .hgrp .up { color:var(--up); } .hc .dn, .hgrp .dn { color:var(--dn); } .hc .wn { color:var(--warn); }
 @media (max-width:520px){ .ly { flex-direction:column; gap:0; } .hc .hh .badge { margin-left:0; } }
"""


def _pc(v: float, d: int = 1) -> str:
    return f'<span class="{"up" if v > 0 else "dn"}">{v:+.{d}f}%</span>'


def _trend_word(x: dict) -> tuple[str, str]:
    a, b = x["gap250"] > 0, x["slope120"] > 0
    return ("살아 있음", "up") if a and b else (("꺾임", "dn") if not a and not b else ("엇갈림", "wn"))


def _html_holdings(r: dict) -> list[str]:
    P: list[str] = []
    for g in r.get("hold_groups", []):
        out = f' 나머지와는 {g["corr_out"]:.2f}.' if g.get("corr_out") is not None else ""
        P.append(f'<div class="card hgrp"><div class="gh">묶음으로 보기</div>'
                 f'<div class="gl">{_e(g["theme"])} {len(g["codes"])}종목({_e(" · ".join(g["names"]))})은 최근 60일 서로 상관 평균 '
                 f'<b>{g["corr_in"]:.2f}</b> — 사실상 한 덩어리로 움직입니다.{out}</div>'
                 f'<div class="gl">오늘 평균 <b>{_pc(g["today"])}</b> — 보유의 {len(g["codes"])}/{g["n_hold"]}이 같은 재료에 걸려 있습니다.</div></div>')
    news = r.get("holdings_news", [])
    for h in r["holdings"]:
        s = holding_state(h)
        rank = s["rank"]
        x = h.get("facts") or {}
        W, Rf = flow_warn(h, r["date"])
        ab, ab_warn = absorb_note(h)
        warns = ([" · ".join(W) + f" — {FLOW_WARN_TAIL}"] if W else []) + ([ab] if ab_warn else [])
        P.append('<div class="card hc">')
        top = (f'{_pc(x["today"])}<span class="sub">오늘 · 거래량 평소 {x["vol_ratio"]:.1f}배</span>' if x else "")
        P.append(f'<div class="hh"><span class="hn">{_e(h["name"])}</span>{top}</div>')
        if s["exit"]:
            P.append(f'<div class="ly"><span class="lk w">판단</span><span class="lt"><b>{_e(s["exit"])} → 정리</b></span></div>')
        if s["verdict"]:       # 등급 표시는 그 등급을 받은 판단 문구에만
            P.append(f'<div class="ly"><span class="lk">판단</span><span class="lt">{_e(s["verdict"])} <span class="badge{" vf" if s["grade"] == "검증됨" else ""}">{_e(s["grade"])}</span></span></div>')
        elif not s["exit"]:
            P.append('<div class="ly"><span class="lk">판단</span><span class="lt muted">판단 없음</span></div>')
        if s["past"]:
            P.append(f'<div class="ly"><span class="lk">지난 일</span><span class="lt muted">{_e(s["past"])}</span></div>')
        P.append(f'<div class="ly"><span class="lk w">① 경고</span><span class="lt fw">{"<br>".join("⚠ " + _e(w) for w in warns)}</span></div>' if warns else
                 '<div class="ly"><span class="lk">① 경고</span><span class="lt muted">검증된 경고 없음</span></div>')
        if not x:
            P.append(f'<div class="ly"><span class="lk">② 추세</span><span class="lt">{_e(rank)} <span class="muted">(일봉 값 없음)</span></span></div></div>')
            continue
        tw, tc = _trend_word(x)
        P.append(f'<div class="ly"><span class="lk">② 추세</span><span class="lt">긴 추세 <b class="{tc}">{tw}</b> — '
                 f'250일선 {x["gap250"]:+.0f}% {"위" if x["gap250"] > 0 else "아래"} · 120일선 {"오르는 중" if x["slope120"] > 0 else "내리는 중"} · '
                 f'1년 {x["r250"]:+.0f}% · {_e(rank)}</span></div>')
        volw = "평소보다 큼" if x["vol_rank"] >= 0.8 else ("평소보다 작음" if x["vol_rank"] <= 0.2 else "평소 수준")
        facts = [f'20일 {_pc(x["r20"])}' + (f'(코스피200 {x["bm20"]:+.1f}%)' if "bm20" in x else ""),
                 f'1년 고점 대비 {_pc(x["dd250"])}', f'하루 보통 ±{x["vol20"]:.1f}% 움직임({volw})']
        f = h.get("flow") or {}
        fl = ([f'기관 20일 합 {f["inst_sum20"] / 100:+,.0f}억({f["inst_days20"]}일 순매수)'] if "inst_sum20" in f else []) + \
             ([f'공매도 비중 {f["short_pct20"]}%'] if "short_pct20" in f else [])
        if ab and not ab_warn:
            fl.append(ab)
        sub = " · ".join(fl) + (f' · 참고: {" · ".join(Rf)}' if Rf else "")
        P.append(f'<div class="ly"><span class="lk">③ 사실</span><span class="lt">{" · ".join(facts)}'
                 + (f'<br><span class="muted">수급: {_e(sub)}</span>' if sub else "") + '</span></div>')
        ev = list(x.get("events", [])) + ([f'작년엔 {x["prelim_ly"]} 잠정실적 발표'] if x.get("prelim_ly") else []) + \
             [f'기사: {n["title"]}' for n in news if h["name"] in n.get("names", "")][:2]
        if ev:
            P.append('<div class="ly"><span class="lk">사건</span><span class="lt muted">' + " / ".join(_e(e) for e in ev) + "</span></div>")
        P.append("</div>")
    return P


def _html_charts(r: dict) -> list[str]:
    """종목 차트 — 보유 · 신규(Core 페이지의 종목 칸을 그대로, core_charts.py). 요약 아래(자세한 단계)."""
    if r.get("regime") is None:
        return []
    css, body = charts_html(r["date"], {h["code"] for h in r["holdings"]}, {c["code"] for c in r["candidates"] if c.get("code")})
    r["_chart_css"] = css
    return ["<h2>종목 차트 — 보유 · 신규</h2>", body]


def _html_ref(r: dict, heading: str) -> list[str]:
    P = [f"<h2>{heading}</h2>", '<div class="card ref">']
    for x in r["ref"]:
        late = ' <span class="late">기준일 뒤 자료</span>' if x["late"] else ""
        if x["k"] == "해외":
            extra = "".join(f'<br><span class="muted">{_e(s)}</span>' for s in (x.get("t2"), x.get("t3")) if s)
            P.append(f'<div class="row"><span class="k">해외</span><span class="tx">{_e(x["t"])}{late}{extra}</span></div>')
        elif x["k"] == "매크로":
            P.append(f'<div class="row"><span class="k">매크로</span><span class="tx">{_e(x["t"])} <span class="sub">{_e(_md(x["d"]))} 기준</span>{late}</span></div>')
        else:
            items = "<br>".join(f'<a href="{_e(i["link"])}">{_e(i["issue"])}</a> <span class="sub">채널 {i["channels"]}</span> — '
                                f'<span class="muted">{_e(i["title"][:70])}</span>' for i in x.get("issues", []))
            P.append(f'<div class="row"><span class="k">뉴스</span><span class="tx">{items}</span></div>')
            ub = x.get("us_brief")
            if ub:
                P.append(f'<div class="row"><span class="k">미국</span><span class="tx"><a href="{_e(ub.get("link", ""))}">{_e(ub["text"])}</a></span></div>')
    if r.get("night_futures"):
        P.append(f'<div class="row"><span class="k">야간선물</span><span class="tx">{_e(r["night_futures"])}</span></div>')
    P.append("</div>")
    return P


def _html_core(r: dict, heading: str) -> list[str]:
    S = core_summary(r)
    if not S:
        return []
    sig = ref_signals(r)
    extra = ('<div class="sig-h">참고 신호</div><ul class="sig">' + "".join(f"<li>{_e(x)}</li>" for x in sig) + "</ul>") if sig else ""
    return [f"<h2>{heading}</h2>", '<div class="card core"><ul>' + "".join(f"<li>{_e(s)}</li>" for s in S) + "</ul>" + extra + "</div>"]


def _streak_tag(n: int) -> str:
    return f'<span class="tag">{n}일째</span>' if n >= 2 else ('<span class="tag new">오늘</span>' if n == 1 else "")


def _pct(v, digits: int = 1, unit: str = "%") -> str:
    return "" if v is None else f'<span class="{"up" if v > 0 else "dn" if v < 0 else ""}">{v:+.{digits}f}{unit}</span>'


def _html_themes(r: dict, heading: str) -> list[str]:
    """테마 흐름 — 테마마다 두 줄(이름 · 평균 등락 · 지속 · 뉴스 / 상위 종목). 휴대폰에서 칸이 쪼개지지 않게 표 대신 목록(2026-10-10)."""
    t = r.get("themes") or {}
    rows, weak = _theme_pick(r)
    P = [f"<h2>{heading}</h2>"]
    if not rows:
        P.append(f'<div class="card ref"><span class="muted">테마 자료 없음 — {_e(t.get("note", "2 국내 themes.json 없음"))}</span></div>')
        return P
    P.append('<div class="card ref tl">')
    for g in rows:
        nw = r.get("theme_news", {}).get(g["theme"])
        news = ""
        if nw:
            news = (f'<a class="chip" href="{_e(nw["link"])}">뉴스 {nw["channels"]}채널</a>' if nw.get("link")
                    else f'<span class="chip">뉴스 {nw["channels"]}채널</span>')
        meta = f'+5%↑ {g["hot"]}/{g["n"]}' + (f' · 5일 {g["r5"]:+.1f}%' if g.get("r5") is not None else "")
        top = " · ".join(f'{_e(x["name"])} {_pct(x["pct"])}' for x in g["top"])
        P.append(f'<div class="it"><div class="h"><b>{_e(g["theme"])}</b> {_pct(g["avg"])} {_streak_tag(g["streak"])} '
                 f'<span class="sub">{meta}</span> {news}</div><div class="d">{top}</div></div>')
    if weak:
        P.append('<p class="sub">약한 테마: ' + " · ".join(f'{_e(g["theme"])} {_pct(g["avg"])}' for g in weak) + "</p>")
    titles = [x for x in sorted(r.get("theme_news", {}).values(), key=lambda x: (-x["channels"], -x["msgs"]))
              if x["channels"] >= THEME_NEWS_MIN and x.get("title")][:3]
    for x in titles:
        P.append(f'<p class="sub">{_e(x["theme"])} 뉴스 — <a href="{_e(x["link"])}">{_e(x["title"][:70])}</a></p>')
    P.append(f'<p class="sub">{_e(_md(t.get("date", "")))} 종가 · Core 테마 묶음 {len(t.get("groups", []))}개 중 평균 등락 상위와 뉴스 많은 테마 · '
             f'"N일째" = 평균 등락 상위 {t.get("top_n", 5)} 연속 · 뉴스 = 그 테마 종목 · 키워드를 다룬 채널 수.</p></div>')
    return P


# ── 테마 돈의 흐름(2026-10-15 사용자 승인 — 테마 사이클 자료의 관점: 어디로 돈이 갔나 · 어느 덩치가 움직였나 · 며칠 머물렀나) ──
# 값은 2_kr themes.json "flow"(theme_flow.py · theme_map.json). 방향 판단 없음(참고).
FLOW_CSS = """
 .tf .tiers { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; }
 .tf .tier { flex:1; min-width:96px; border:1px solid var(--line); padding:6px 8px; font-size:0.78rem; }
 .tf .tier b { display:block; font-size:0.72rem; color:var(--dim); font-weight:600; }
 .tf .sum { font-size:0.86rem; line-height:1.65; margin:4px 0 8px; }
 .tf .g { padding:7px 0; border-bottom:1px solid var(--line); }
 .tf .g:last-of-type { border-bottom:0; }
 .tf .gh { display:flex; flex-wrap:wrap; align-items:baseline; gap:2px 8px; font-size:0.88rem; }
 .tf .gd { margin-top:2px; font-size:0.76rem; color:var(--mut); line-height:1.6; }
 .tf .up { color:var(--up); } .tf .dn { color:var(--dn); }
 .tf .tag { font-size:0.68rem; color:var(--warn); border:1px solid var(--line); padding:0 6px; }
 .heat { overflow-x:auto; margin-top:6px; }
 .heat table { border-collapse:separate; border-spacing:2px; font-size:0.66rem; }
 .heat td { width:16px; height:16px; padding:0; text-align:center; }
 .heat td.n { width:auto; white-space:nowrap; padding-right:6px; color:var(--mut); text-align:left; }
 .heat td.on { outline:1px solid var(--tx); }
 .heat th { font-weight:400; color:var(--dim); font-size:0.6rem; }
"""


def _heat_bg(v) -> str:
    if v is None:
        return "transparent"
    a = min(abs(v) / 6, 1) * 0.85 + 0.08
    return f"color-mix(in srgb, var({'--up' if v > 0 else '--dn'}) {a * 100:.0f}%, transparent)"


def _html_theme_flow(r: dict, heading: str) -> list[str]:
    f = (r.get("themes") or {}).get("flow") or {}
    gs = f.get("groups") or []
    P = [f"<h2>{heading}</h2>"]
    if not gs:
        P.append(f'<div class="card ref"><span class="muted">테마 흐름 자료 없음 — {_e(f.get("note", "2 국내 themes.json flow 없음"))}</span></div>')
        return P
    P.append('<div class="card ref tf">')
    # 어느 덩치가 움직였나
    tz = f.get("tiers") or {}
    P.append('<div class="tiers">' + "".join(
        f'<div class="tier"><b>{tn} {t["n"]}종목</b>{_pct(t["ret"])} · 거래대금 {t["share"]:.0f}%'
        f'<span class="sub"> (평소 {t["share_usual"]:.0f}%)</span></div>' for tn, t in tz.items()) + "</div>")
    # 한 줄: 돈이 몰린 곳 · 빠진 곳(거래대금 몫이 평소 대비 크게 바뀐 그룹 — 몫 0.5% 이상만)
    big = [g for g in gs if g.get("share_x") and g["share"] >= 0.5]
    inn = sorted([g for g in big if g["share_x"] >= 1.2], key=lambda g: -g["share_x"])[:3]
    outg = sorted([g for g in big if g["share_x"] <= 0.8], key=lambda g: g["share_x"])[:3]
    lead = max(tz.items(), key=lambda kv: kv[1]["share"] - kv[1]["share_usual"])[0] if tz else ""
    s = []
    if inn:
        s.append("돈이 더 몰린 곳: " + " · ".join(f'<b>{_e(g["theme"])}</b>(평소의 {g["share_x"]:.1f}배)' for g in inn))
    if outg:
        s.append("빠진 곳: " + " · ".join(f'{_e(g["theme"])}({g["share_x"]:.1f}배)' for g in outg))
    if lead:
        s.append(f"거래대금이 평소보다 {lead}주 쪽으로 쏠림")
    if s:
        P.append('<div class="sum">' + "<br>".join(s) + "</div>")
    for g in gs:
        tiers = " · ".join(f'{tn} {_pct(t["ret"])}' for tn, t in g.get("tiers", {}).items())
        spread = (f' · 확산 {g["spread"]:.2f}' if g.get("spread") is not None else "")
        top = " · ".join(f'{_e(x["name"])} {_pct(x["pct"])}' for x in g["top"])
        P.append(f'<div class="g"><div class="gh"><b>{_e(g["theme"])}</b> {_pct(g["ret"])} {_streak_tag(g["streak"])}'
                 f'<span class="sub">5일 {g["r5"]:+.1f}% · 거래대금 몫 {g["share"]:.1f}%(평소 {g["share_x"]:.1f}배) · 오른 종목 {g["up"]}/{g["n"]}{spread}</span></div>'
                 f'<div class="gd">{tiers}<br>{top}</div></div>')
    # 히트맵 — 최근 20거래일 그룹별 거래대금 가중 등락, 최신 날짜가 왼쪽, 테두리 = 그날 상위 {top_n}
    days = [d for d, _, _ in gs[0]["heat"]][::-1]
    P.append('<details class="fold" open><summary>최근 20거래일 히트맵</summary><div class="heat"><table><tr><th></th>'
             + "".join(f'<th>{d[8:]}</th>' for d in days) + "</tr>")
    for g in gs:
        P.append(f'<tr><td class="n">{_e(g["theme"])}</td>' + "".join(
            f'<td class="{"on" if on else ""}" style="background:{_heat_bg(v)}" title="{d} {"" if v is None else f"{v:+.1f}%"}"></td>'
            for d, v, on in g["heat"][::-1]) + "</tr>")
    P.append("</table></div></details>")
    P.append(f'<p class="sub">{_e(_md(f.get("date", "")))} 종가 · {f.get("n_stocks")}종목 · 등락 = 20일 거래대금 가중 · '
             f'확산 = 5등 ÷ 1등 등락 · 층 = 대형 10조+ · 중형 1 – 10조 · 소형 1조 미만 · 테두리 = 그날 상위 {f.get("top_n", 5)}.</p></div>')
    return P


# 거래대금 지도(2026-11-30 사용자 — 외부 "머니맵" 관점을 우리 데이터로) — 2_kr money_map.json. 돈이 붙은 곳만, 방향 판단 없음.
def _html_money_map(r: dict) -> list[str]:
    m = r.get("money_map") or {}
    P = ["<h2>돈이 붙은 곳 — 거래대금 지도</h2>"]
    if not m.get("cells") and not m.get("segments"):
        if m.get("note"):
            P.append(f'<div class="card ref"><span class="muted">거래대금 지도 자료 없음 — {_e(m["note"])}</span></div>')
        return P if m.get("note") else []
    c, ks = m.get("count", {}), m.get("kosdaq_share", {})
    P.append('<div class="card ref tf">')
    P.append(f'<div class="sum">평소(직전 20일)의 2배 이상 거래대금이 붙은 종목 — 이틀 연속 <b>{c.get("①", 0)}</b>'
             f' · 한 주(5일 중 3일) <b>{c.get("②", 0)}</b> · 한 달(20일 중 5일) <b>{c.get("③", 0)}</b>개'
             f' <span class="sub">(대상 {m.get("n_universe")}종목 · 코스닥 비중 이틀 {ks.get("①", 0)} · 한 주 {ks.get("②", 0)})</span><br>'
             '돈이 붙은 곳을 보여 주는 지도일 뿐 — 몰림 · 끊김 모두 이후 수익과 관계없었음(9.357). 걸린 종목은 대개 이미 오른 뒤.</div>')
    seg = m.get("segments") or []
    if seg:
        hot = [s for s in seg if s["x5"] >= 1.1]
        if hot:
            P.append('<p style="margin:4px 0">대금이 평소보다 늘어난 곳: ' + " · ".join(
                f'<b>{_e(s["seg"])}</b>({s["x5"]:.2f}배, 비중 {s["share20"]:.1f} → {s["share5"]:.1f}%)' for s in hot) + "</p>")
        P.append("<table><tr><th>시장 · 규모</th><th>5일 대금 ÷ 직전 20일</th><th>대금 비중</th><th>이틀</th><th>한 주</th><th>한 달</th></tr>")
        for s in seg:
            P.append(f'<tr><td>{_e(s["seg"])} <span class="sub">{s["n"]}</span></td><td>{s["x5"]:.2f}배</td>'
                     f'<td>{s["share20"]:.1f} → {s["share5"]:.1f}%</td><td>{s["l1"]}</td><td>{s["l2"]}</td><td>{s["l3"]}</td></tr>')
        P.append("</table>")
    gs = m.get("groups") or []
    if gs:
        P.append('<p class="sub" style="margin:8px 0 2px">묶음(테마 · 업종)별 걸린 종목 — 시가총액 큰 순</p>'
                 "<table><tr><th>묶음</th><th>이틀</th><th>한 주</th><th>한 달</th><th>걸린 비율</th><th>종목</th></tr>")
        for g in gs[:10]:
            P.append(f'<tr><td>{_e(g["name"])}</td><td>{g["l1"]}</td><td>{g["l2"]}</td><td>{g["l3"]}</td>'
                     f'<td>{g["pct"]}% <span class="sub">({g["any"]}/{g["n"]})</span></td><td class="sub">{_e(" · ".join(g["names"][:5]))}</td></tr>')
        P.append("</table>")
    for cl in m.get("cells") or []:
        names = " · ".join(f'{_e(x["name"])}<span class="sub">({x["r_t"]:.1f}배)</span>' for x in cl["stocks"][:8])
        more = f' <span class="sub">외 {cl["n"] - 8}</span>' if cl["n"] > 8 else ""
        P.append(f'<div class="g"><div class="gh"><b>{_e(cl["cell"])}</b> {cl["n"]}개'
                 f'<span class="sub">5일 수익 중간값 {cl["ret5_med"]:+.1f}% · 20일 {cl["ret20_med"]:+.1f}%</span></div>'
                 f'<div class="gd">{names}{more}</div></div>')
    if m.get("cut"):
        P.append('<p class="sub" style="margin:6px 0 0">어제까지 이틀 이상 붙었다가 오늘 끊긴 종목: '
                 + " · ".join(f'{_e(x["name"])}({x["r_t"]:.1f}배)' for x in m["cut"]) + "</p>")
    P.append(f'<p class="sub">{_e(_md(m.get("date", "")))} 종가 · 거래대금 = 종가 × 거래량 · 평소 대금 10억 이상만 · '
             '이틀 = 그날 직전 20일 평균 대비(날마다 밀림), 한 주 · 한 달 = 창 시작 전 20일 평균 대비(고정) · '
             '규모 = 시장별 시가총액 순위(코스피 1 – 100 · 101 – 300, 코스닥 1 – 100 · 101 – 400) · 범위는 코스피 상위 400 · 코스닥 상위 200 중심이라 코스닥 소형은 거의 없음.</p></div>')
    return P


def _html_us_sectors(r: dict, heading: str) -> list[str]:
    """미국 섹터 흐름 — 섹터마다 두 줄(섹터 · ETF 등락 · 지속 · 국내 연관 / 많이 움직인 종목)."""
    t = r.get("us_themes") or {}
    ss = t.get("sectors") or []
    P = [f"<h2>{heading}</h2>"]
    if not ss:
        P.append(f'<div class="card ref"><span class="muted">미국 섹터 자료 없음 — {_e(t.get("note", "3 해외 us_themes.json 없음"))}</span></div>')
        return P
    kr = {g["theme"]: g for g in (r.get("themes") or {}).get("groups", [])}
    strong, weak = ss[:US_TOP], [s for s in ss[::-1][:US_LOW][::-1] if s not in ss[:US_TOP]]
    P.append('<div class="card ref tl">')
    for i, s in enumerate(strong + weak):
        if i == len(strong) and weak:
            P.append('<div class="sep">약한 섹터</div>')
        k = kr.get(s.get("kr", ""))
        link = ""
        if s.get("kr"):
            link = f'<span class="chip">국내 {_e(s["kr"])}' + (f' · {"어제 " if r["slot"] == "am" else ""}{k["avg"]:+.1f}%' if k else "") + "</span>"
        meta = f'{_e(s["etf"])}' + (f' · 평소의 {abs(s["z"]):.1f}배' if s.get("z") is not None else "") + (f' · 5일 {s["r5"]:+.1f}%' if s.get("r5") is not None else "")
        top = " · ".join(f'{_e(x["code"])} {_pct(x["pct"])}' for x in s["top"])
        P.append(f'<div class="it"><div class="h"><b>{_e(s["theme"])}</b> {_pct(s["chg"])} {_streak_tag(s["streak"])} '
                 f'<span class="sub">{meta}</span> {link}</div><div class="d">{top}</div></div>')
    mv = t.get("movers") or []
    if mv:
        P.append(f'<p class="sub">큰 움직임(±{t.get("big_pct", 5):.0f}% 이상): ' + " · ".join(
            f'{_e(m["code"])} {_pct(m["pct"])} <span class="sub">{_e(m["sector"])}</span>' for m in mv[:10]) + "</p>")
    P.append(f'<p class="sub">{_e(_md(t.get("date", "")))} 미국 종가 · VM-SPC Global 섹터 ETF {len(ss)}개와 구성 대형주 · "N일째" = ETF 등락 상위 {t.get("top_n", 5)} 연속 · '
             "국내 칩 = 같은 성격의 국내 테마.</p></div>")
    return P


def _html_kr_brief(r: dict) -> list[str]:
    l1, l2 = _kr_brief(r)
    g = r.get("regime") or {}
    cls = {"상승장": "up", "하락장": "dn"}.get(g.get("state"), "side")
    P = ["<h2>어제 국내</h2>", f'<div class="market {cls}"><span class="mf">{_e(l1)}</span>']
    if l2:
        P.append(f'<span class="mx">{_e(l2)}</span>')
    if g:
        n = len(r.get("candidates", []))
        P.append(f'<span class="mx">신규 후보 {n}개' + (f' · 관찰 {_e(", ".join(o["name"] for o in r.get("observe", [])))}' if r.get("observe") else "") + "</span>")
    P.append("</div>")
    return P


def _html_weekend_news(r: dict) -> list[str]:
    iss = r.get("issues_all", [])
    if not iss:
        return []
    P = ["<h2>주말 뉴스 — 다룬 채널 수 순</h2>", '<div class="card ref">']
    for i, x in enumerate(iss, 1):
        t = f'<a href="{_e(x["link"])}">{_e(x["title"][:70])}</a>' if x.get("link") else _e(x.get("title", "")[:70])
        P.append(f'<div class="row"><span class="k">{i}</span><span class="tx">{_e(x["issue"])} <span class="sub">채널 {x["channels"]}</span>'
                 f'<br><span class="muted">{t}</span></span></div>')
    for x in r.get("holdings_news", []):
        P.append(f'<div class="row"><span class="k">종목</span><span class="tx">{_e(x["names"])} — <span class="muted">{_e(x["title"])}</span></span></div>')
    if r.get("reports", {}).get("text"):
        P.append(f'<div class="row"><span class="k">리포트</span><span class="tx">{_e(r["reports"]["text"])}</span></div>')
    P.append("</div>")
    return P


def _html_weekly_kr(r: dict) -> list[str]:
    P = _html_kr_brief(r)
    P[0] = "<h2>지난주 국내</h2>"
    top, bot = _weekly_themes(r)
    if top:
        P.append('<div class="card"><div class="row"><span class="k">주간 강세</span><span class="tx">'
                 + " · ".join(f"{_e(g['theme'])} {_pct(g['r5'])}" for g in top) + "</span></div>"
                 + ('<div class="row"><span class="k">주간 약세</span><span class="tx">'
                    + " · ".join(f"{_e(g['theme'])} {_pct(g['r5'])}" for g in bot) + "</span></div>" if bot else "")
                 + f'<p class="sub">테마 묶음 5거래일 평균 등락 · {_e(_md((r.get("themes") or {}).get("date", "")))} 기준</p></div>')
    return P


def render_html(r: dict, tg: str) -> str:
    am = r["slot"] == "am"
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    g = r.get("regime")
    P: list[str] = []
    dw = f'<div class="card warnbox">{_e(data_warning(r))}</div>' if data_warning(r) else ""
    if r.get("weekend"):
        P.append(f'<h1>주말 정리 · 미국 {_e(r["date"])} 마감 · 주말 뉴스</h1>')
        P.append(f'<div class="intro">{_e(TOP_LINE)}</div>')
        if dw:
            P.append(dw)
        P += _html_core(r, "핵심")
        P += _html_weekend_news(r)
        P += _html_weekly_kr(r)
        P += _html_us_sectors(r, "미국 섹터 흐름(금요일)")
        P += _html_foreign(r)
        P += _html_checklist(r)
        P += _html_liquidity(r)
        P += _html_ref(r, "자세히 — 금요일 미국 · 매크로")
    elif am:
        P.append(f'<h1>{TITLE["am"]} · 미국 {_e(r["date"])} 마감</h1>')
        P.append(f'<div class="intro">{_e(TOP_LINE)}</div>')
        if dw:
            P.append(dw)
        # 칸 순서(2026-10-15 사용자: "중요한 순서대로") — 판단 · 오늘 할 일에 가까운 것 먼저, 느린 배경 · 원자료는 뒤로
        P += _html_core(r, "핵심")
        P += _html_kr_brief(r)
        P += _html_us_sectors(r, "미국 섹터 흐름")
        P += _html_themes(r, "어제 국내 테마 · 밤사이 뉴스 언급")
        P += _html_theme_flow(r, "어제 국내 테마 돈의 흐름")
        P += _html_foreign(r)
        P += _html_checklist(r)
        P += _html_liquidity(r)
        P += _html_ref(r, "자세히 — 밤사이 숫자")
    else:
        P.append(f'<h1>{TITLE["pm"]} · {_e(r["date"])}</h1>')
        P.append(f'<div class="intro">{_e(TOP_LINE)}</div>')
        if dw:
            P.append(dw)
        P += _html_kr(r)
        P += _html_core(r, "요약")
        P += _html_charts(r)
        P += _html_themes(r, "테마 흐름")
        P += _html_theme_flow(r, "테마 돈의 흐름")
        P += _html_money_map(r)
        P += _html_ref(r, "자세히 — 해외 · 매크로 · 뉴스")

    # 칸 번호(2026-10-11 사용자: "순번이 있어야") — 위에서부터 1, 2, 3 …, 접힌 칸은 맨 아래 근거
    k = 0
    for i, x in enumerate(P):
        if x.startswith("<h2>"):
            k += 1
            P[i] = x.replace("<h2>", f'<h2><span class="no">{k}</span> ', 1)

    # 4. 접힌 칸
    ev = signal_evidence_html(r)
    if ev:
        P.append(ev)
    if not am:
        fe = flow_evidence_html(r)
        if fe:
            P.append(fe)
    if g is not None:
        P.append('<details class="fold"><summary>판단 근거</summary>')
        P.append(f"<p>{_e(g['why'])}</p><p>{_e(g['nums'])}</p><p>{_e(g['text'])} · 대량 복귀일 근거 {_e(g['mass_ref'])}</p>")
        if r.get("flows"):
            P.append(f"<p>코스피 수급: {_e(r['flows'])}</p>")
        P.append("</details>")
    nw = r["srcs"].get("5_news")
    if nw:
        it = nw["_items"]
        P.append('<details class="fold"><summary>뉴스 더 보기</summary>')
        for k in ("kr_close", "reports", "holdings_news"):
            if k in it:
                P.append(f"<p><b>{_e(it[k]['title'])}</b> — {_e(it[k]['text'])}</p>")
        P.append("</details>")
    us = r["srcs"].get("3_us_market")
    mc = r["srcs"].get("4_macro")
    if us or mc:
        P.append('<details class="fold"><summary>해외 · 매크로 전체</summary>')
        if us:
            P.append(f"<p>{_e(us['_items'].get('us_close', {}).get('text', ''))}</p>")
            if r.get("etf_note"):
                P.append(f"<p>{_e(r['etf_note'])}</p>")
        if mc:
            for it in mc.get("items", []):
                P.append(f"<p><b>{_e(it['title'])}</b> — {_e(it['text'])}</p>")
        P.append("</details>")

    P.append('<details class="fold"><summary>정리본 원문 · 생성 시각 · status</summary><table>'
             "<tr><th>역할</th><th>기준일</th><th>생성</th><th>status</th><th>원문</th></tr>")
    for role in ROLES:
        s = r["srcs"].get(role)
        if s is None:
            P.append(f'<tr><td>{ROLE_NAME[role]}</td><td colspan="4" class="failed">정리본 없음</td></tr>')
            continue
        md = s["_file"].with_suffix(".md")
        rel = os.path.relpath(md if md.exists() else s["_file"], RESULTS).replace("\\", "/")
        st = s.get("status", "?")
        late = ' <span class="late">기준일 뒤</span>' if s["_late"] else ""
        P.append(f'<tr><td>{ROLE_NAME[role]}</td><td>{_e(s["date"])} {_e(s.get("slot", ""))}{late}</td>'
                 f'<td>{_e(s.get("generated_at", "")[:16].replace("T", " "))}</td><td class="{_e(st)}">{_e(st)}</td>'
                 f'<td><a href="{_e(rel)}">{_e(s["_file"].name)}</a></td></tr>')
    P.append("</table>")
    notes = [f"{ROLE_NAME[k]}: {s['notes']}" for k, s in r["srcs"].items() if s and s.get("notes")]
    for n in notes:
        P.append(f"<p>{_e(_trim(n))}</p>")
    P.append(f'<p>텔레그램 문안</p><pre style="white-space:pre-wrap;font-family:\'IBM Plex Mono\',monospace;font-size:0.75rem">{_e(tg)}</pre>')
    P.append("</details>")
    P.append(f'<p class="sub" style="margin-top:16px">만든 시각 {now} KST · hub-core build_report.py</p>')

    return ('<!DOCTYPE html>\n<html lang="ko"><head><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
            f"<title>{TITLE[r['slot']]} {_e(r['date'])}</title>\n<style>{BASE_CSS}{HOLD_CSS}{FLOW_CSS}</style>"
            + GOLDEN_THEME + BADGE_FIX + (f"<style>{r['_chart_css']}</style>" if r.get('_chart_css') else "") + '</head>\n<body>\n  <div class="rb"></div>\n' + _trim_html("\n".join(P)) + "\n</body></html>\n")
