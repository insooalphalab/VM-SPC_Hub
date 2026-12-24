"""전체 자료 리포트의 시장 칸 — 국내 테마 · 돈의 흐름 · 자금 지도 · 미국 섹터 · 주말 뉴스. full_report.render_html이 부른다."""
from __future__ import annotations

from report_data import _e, _md
from report_words import THEME_NEWS_MIN, US_LOW, US_TOP, _kr_brief, _theme_pick, _weekly_themes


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
