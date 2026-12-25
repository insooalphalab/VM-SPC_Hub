"""전체 자료 리포트(HTML) — 표 · 근거까지 다 있는 판. PC의 results/에 저장만 하고 텔레그램으로는 보내지 않는다(보내는 것은 board.py)."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from report_data import FLOW_WARN_TAIL, KST, RESULTS, ROLES, ROLE_NAME, TITLE, _e, _md, _r, absorb_note, data_warning, far_high_note, flow_warn, holding_state
from report_words import HOT_SHARE, _hot_share, _soxx, _trim, _trim_html, core_summary, quarter_line, ref_signals, us_signals
from signal_log import live_stats
from full_macro import _html_checklist, _html_foreign, _html_liquidity
from report_theme import GOLDEN_THEME
from core_charts import charts_html
from full_themes import _html_kr_brief, _html_money_map, _html_theme_flow, _html_themes, _html_us_sectors, _html_weekend_news, _html_weekly_kr

CSS = (Path(__file__).resolve().parent / "full_report.css").read_text(encoding="utf-8")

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
    P.append("<p>경고 = 연기금 연속 순매수 5일 이상 — 보유 · 관찰 주의용, 매수 신호 아님.</p>")
    P.append(f"<p>참고 = 기관합계 20일 중 15일 이상 순매수(20일 합 > 0) · 공매도 거래대금 비중 20일 평균 상위 10%(기준일 {_e(sd or '–')}) · 매물대 = 250일 거래량 중 현재가 위 0 – 20% 구간 비중 상위 10%.</p>"
             "<p>투자자별 값은 16:00 기준 KRX 잠정치일 수 있음.</p></details>")
    return "".join(P)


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
    live = live_stats()
    if live:
        P.append("<p><b>실전 기록</b>(리포트에 나간 신호의 실제 결과) — " + " · ".join(
            f"{_e(s['name'])} {s['n']}건 맞음 {s['hit']:.0%}" + ("" if s["avg"] is None else f" 평균 {s['avg']:+.2f}%p")
            + f"(백테스트 {_e(s['bt'])})" for s in live) + ". 표본이 적어 참고만.</p>")
    return ('<details class="fold"><summary>참고 신호 근거</summary>' + "".join(P) + "</details>") if P else ""


# ── HTML ────────────────────────────────────────────────────────────────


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
                         f'손절 <span class="px">{c.get("stop") or 0:,}</span>'
                         + (f' · 목표 <span class="px">{c["target"]:,}</span>' if c.get("target") else "") + "</span>"      # 돌파 후보는 목표가가 없음
                         '<span class="badge on">신규 후보</span></div>')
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
                R += [x for x in (far_high_note(h, r),) if x]
                fw = (f'<br><span class="fw">⚠ {_e(" · ".join(W))} — {FLOW_WARN_TAIL}</span>' if W else "") + \
                     (f'<br><span class="sub">참고: {_e(" · ".join(R))}</span>' if R else "")
                P.append(f'<tr><td>{_e(h["name"])}</td><td>{_e(_r(h.get("head", "")))}{fw}</td><td>{_e(_r(h.get("verdict", "")))}</td></tr>')
            P.append("</table></details>")
    return P


# ── 보유 종목 세 층(2026-10-15 사용자 승인) ─────────────────────────────────────────────
# ① 경고 = 검증된 수급 경고만(flow_warn) · ② 추세 = 250일선 이격 × 120일선 방향 + Core 추세 강도(9.330 · 9.342: 이어지는 쪽, 끝은 모름)
# ③ 사실 · 위험 = 예측 아님(2_kr holding_facts.py 값). 맨 위에 같은 테마 묶음(60일 상관).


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
    if (r.get("basket") or {}).get("month"):
        b = r["basket"]
        P.append(f'<div class="card hgrp"><div class="gh">보유 묶음의 흔들림</div><div class="gl">{b["n"]}종목이 <b>{b["n_eff"]:.1f}종목</b>처럼 움직임(최근 60일, 같은 금액 가정). '
                 f'20거래일 뒤 10번 중 8번은 {_pc(b["month"][0])} – {_pc(b["month"][1])} 안.</div></div>')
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
                 + (f'<br><span class="muted">수급: {_e(sub)}</span>' if sub else "")
                 + (f'<br><span class="muted">참고: {_e(fh)}</span>' if (fh := far_high_note(h, r)) else "") + '</span></div>')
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


def _html_folds(r: dict, tg: str) -> list[str]:
    """맨 아래 접힌 칸 — 신호 · 판단 근거, 뉴스 · 해외 전체, 정리본 원문."""
    P: list[str] = []
    ev = signal_evidence_html(r)
    if ev:
        P.append(ev)
    if r["slot"] != "am":
        fe = flow_evidence_html(r)
        if fe:
            P.append(fe)
    g = r.get("regime")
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
    return P + _html_sources(r, tg)


def _html_sources(r: dict, tg: str) -> list[str]:
    """정리본 원문 · 생성 시각 · status + 텔레그램 문안."""
    P: list[str] = []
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
    return P


def render_html(r: dict, tg: str) -> str:
    am = r["slot"] == "am"
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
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

    P += _html_folds(r, tg)
    P.append(f'<p class="sub" style="margin-top:16px">만든 시각 {now} KST · hub-core build_report.py</p>')

    return ('<!DOCTYPE html>\n<html lang="ko"><head><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
            f"<title>{TITLE[r['slot']]} {_e(r['date'])}</title>\n<style>{CSS}</style>"
            + GOLDEN_THEME + BADGE_FIX + (f"<style>{r['_chart_css']}</style>" if r.get('_chart_css') else "") + '</head>\n<body>\n  <div class="rb"></div>\n' + _trim_html("\n".join(P)) + "\n</body></html>\n")
