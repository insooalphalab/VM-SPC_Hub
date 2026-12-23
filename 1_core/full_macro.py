"""전체 자료 리포트의 매크로 칸(HTML) — 매크로 부담 점수 · 유동성 신용 모니터 · 외국인 시선. full_report.py가 부른다."""
from __future__ import annotations


from report_data import _e
from report_words import CK_SHORT, _ck_contrib, _ck_level, _ck_move, _trim


# ── 매크로 체크리스트(4_macro checklist.json, 2026-10-15 사용자 결정 · 참고) ──────────────────────
# 흐름 방식(VM-SPC Core 9.334 · 9.335, 약함 개선안): 흐름 부담 0 – 100(50 중립)과 2016 – 월말 상위 · 하위 1/3로 높음 · 중간 · 낮음.
# 검증 전이라 판단 문장에 섞지 않고 참고로만. 아침 리포트(주말판 포함)에만.
CK_COLOR = {"G": "var(--up)", "A": "var(--warn)", "R": "var(--dn)", "B": "var(--dim)"}


def _ck_gauge(ck: dict) -> str:
    """0 – 100 막대(낮음 · 중간 · 높음 구간)와 지금 위치, 최근 24개월 월말 점수 선."""
    b, (lo, hi), nu = ck["burden"], (ck.get("cut") or (None, None)), ck.get("neutral", 50)
    W = 320
    x = lambda v: max(0, min(W, v / 100 * W))
    zone = "" if lo is None else (f'<rect x="0" y="8" width="{x(lo):.0f}" height="10" fill="var(--up)" opacity=".35"/>'
                                  f'<rect x="{x(lo):.0f}" y="8" width="{x(hi) - x(lo):.0f}" height="10" fill="var(--warn)" opacity=".35"/>'
                                  f'<rect x="{x(hi):.0f}" y="8" width="{W - x(hi):.0f}" height="10" fill="var(--dn)" opacity=".35"/>')
    g = (f'<svg viewBox="0 0 {W} 34" width="100%" style="max-width:{W}px;display:block" role="img" aria-label="부담 점수 {b:.0f}">'
         f'{zone}<line x1="{x(nu):.0f}" y1="4" x2="{x(nu):.0f}" y2="22" stroke="var(--dim)" stroke-dasharray="2 2"/>'
         f'<polygon points="{x(b) - 5:.0f},2 {x(b) + 5:.0f},2 {x(b):.0f},9" fill="var(--tx)"/>'
         f'<text x="0" y="32" font-size="9" fill="var(--dim)">0 좋음</text><text x="{x(nu) - 14:.0f}" y="32" font-size="9" fill="var(--dim)">중립 {nu:.0f}</text>'
         f'<text x="{W - 40}" y="32" font-size="9" fill="var(--dim)">100 부담</text></svg>')
    h = list((ck.get("hist") or {}).values())[-12:]   # 최근 1년 월말(2026-10-21 사용자: 2년 → 1년)
    if len(h) >= 6:
        hh = h + [b]
        mn, mx = min(hh + [lo or 50]) - 2, max(hh + [hi or 50]) + 2
        X = lambda i: i / (len(hh) - 1) * W
        Y = lambda v: 40 - (v - mn) / (mx - mn) * 36
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(hh))
        cut = "" if lo is None else (f'<line x1="0" x2="{W}" y1="{Y(hi):.1f}" y2="{Y(hi):.1f}" stroke="var(--dn)" stroke-dasharray="3 3" opacity=".6"/>'
                                     f'<line x1="0" x2="{W}" y1="{Y(lo):.1f}" y2="{Y(lo):.1f}" stroke="var(--up)" stroke-dasharray="3 3" opacity=".6"/>')
        g += (f'<svg viewBox="0 0 {W} 44" width="100%" style="max-width:{W}px;display:block;margin-top:4px" role="img" aria-label="최근 1년 월말 부담 점수">'
              f'{cut}<polyline points="{pts}" fill="none" stroke="var(--tx)" stroke-width="1.5"/>'
              f'<circle cx="{X(len(hh) - 1):.1f}" cy="{Y(b):.1f}" r="2.5" fill="var(--tx)"/></svg>'
              f'<p class="sub" style="margin:0">최근 1년 월말 점수(점선 = 높음 · 낮음 문턱)</p>')
    return g


def _ck_badge(g: str, word: str) -> str:
    return f'<span class="badge" style="color:{CK_COLOR.get(g, "var(--dim)")};border-color:{CK_COLOR.get(g, "var(--line)")}">{_e(word)}</span>'


def _ck_state(c: dict) -> str:
    """형태별 지금 상태 한 줄."""
    f = c.get("form", "")
    if f.startswith("L") and "rank" in c:
        return f"{f[1:]}년 중 {c['rank']:.0%} 위치"
    if f.startswith("F") and "chg" in c:
        u = "%" if c.get("pct") else ("%p" if c["unit"] in ("%", "%p") else "")
        return f"{f[1:]}개월 {c['chg']:+.2f}{u} (평소 대비 {c['z']:+.1f}σ)"
    if f == "Q" and "q" in c:
        return f"5년 {'상단' if c['rank5'] >= 0.5 else '하단'} · 6개월 {'상승' if c['chg6'] > 0 else '하락'}"
    return ""


def _ck_row(c: dict) -> str:
    g = c.get("grade")
    role = c.get("role")
    word = {"G": "낮음", "A": "높은 편", "R": "높음", "B": "자료 부족"}.get(g, "")
    unit = c["unit"] if c["unit"] in ("%", "%p", "원", "엔", "$") else ""
    st = c.get("streak")
    streak = "" if not st else f"{'상승' if st > 0 else '하락'} {abs(st)}개월째"
    if role == "sync":
        tag = '<span class="sub">동시 지표</span>'
    elif role == "off":
        tag = f'<span class="sub">기록만 — {_e(c.get("why", ""))}</span>'
    elif role == "new":
        tag = '<span class="sub">검증 대기</span>' if g != "B" else f'<span class="sub">{_e(c.get("why", "자료 부족"))}</span>'
    else:
        tag = _ck_badge(g or "B", word)
    return (f"<tr><td>{_e(c['label'])}</td><td>{_e(c.get('value_txt', '–'))}{_e(unit)} <span class='sub'>{_e((c.get('date') or '')[5:])}</span></td>"
            f"<td class='sub'>{_e(c.get('form_txt', ''))} · {'클수록 부담' if c['dir'] > 0 else '작을수록 부담' if c['dir'] < 0 else '방향 없음'}</td>"
            f"<td>{_e(_ck_state(c))}</td><td>{tag}</td><td class='sub'>{_e(streak)}</td></tr>")


def _ck_plain_html(ck: dict) -> list[str]:
    """쉬운 말로 — 무엇이 바뀌었나 · 지금 위험한 지점 · 아직 번지지 않은 곳 · 다음에 볼 것(4_macro `plain`, 2026-10-20 사용자). 방향 판단 없음."""
    pl = ck.get("plain") or {}
    if not pl.get("risk") and not pl.get("changed"):
        return []
    P = ['<div style="border-left:3px solid var(--warn);padding:4px 10px;margin:8px 0">', '<p style="margin:0 0 4px"><b>쉬운 말로 — 지금 어디가 위험한가</b></p>']
    for head, key in (("바뀐 것", "changed"), ("위험한 지점", "risk"), ("아직 번지지 않은 곳", "ok"), ("다음에 볼 것", "watch")):
        if pl.get(key):
            P.append(f'<p class="sub" style="margin:4px 0 0">{head}</p><ul style="margin:2px 0 0 18px;padding:0">'
                     + "".join(f"<li>{_e(x)}</li>" for x in pl[key]) + "</ul>")
    P.append("</div>")
    return P


def _ck_change_html(ck: dict) -> list[str]:
    """직전 대비 · 괴리 · 카드 칩 · 최근 바뀐 날(2026-10-20 사용자 — 급변 때 변화부터)."""
    P = []
    ch = ck.get("change") or {}
    arrow = {c["no"]: c["arrow"] for c in ch.get("cards", [])}
    chips = []
    for k in ck["cards"] + ck.get("ref_cards", []):
        if k["grade"] not in "GAR":
            continue
        a = arrow.get(k["no"], "")
        chips.append(f'<span class="badge" style="color:{CK_COLOR[k["grade"]]};border-color:{CK_COLOR[k["grade"]]};margin:2px">'
                     f'{_e(CK_SHORT.get(k["no"], k["title"]))}{(" " + a) if a else ""}</span>')
    if chips:
        P.append('<p class="sub" style="margin:8px 0 2px">카드 한눈에(초록 낮음 · 노랑 높은 편 · 빨강 높음, ▲▼ = 직전보다 나빠짐 · 나아짐)</p>'
                 f'<div style="display:flex;flex-wrap:wrap">{"".join(chips)}</div>')
    if ch:
        db = ch.get("d_burden")
        moved = " · ".join(f"{c['label']} {c['arrow']}" for c in ch.get("checks", [])[:4])
        cards = " · ".join(f"{CK_SHORT.get(c['no'], c['title'])} {c['from']}→{c['to']}" for c in ch.get("cards", []) if c["from"] != c["to"])
        P.append(f'<p style="margin:6px 0 2px">직전({_e(ch["prev_date"][5:])}) 대비: 점수 {db:+.1f}' if db is not None else f'<p style="margin:6px 0 2px">직전({_e(ch["prev_date"][5:])}) 대비:')
        P[-1] += (f" · 카드 {_e(cards)}" if cards else " · 카드 등급 변화 없음") + (f' <span class="sub">· 많이 움직인 체크: {_e(moved)}</span>' if moved else "") + "</p>"
    if ck.get("divergence"):
        P.append(f'<p style="margin:2px 0"><b>상태 vs 가격</b> — {_e(ck["divergence"])}</p>')
    ca = ck.get("credit_alert") or {}
    if ca.get("on"):
        P.append(f'<p style="margin:2px 0;color:var(--dn)">⚠ {_e(ca["text"])} <span class="sub">(참고 — 점수 밖, 아래 "AI · 저신용 신용" 표)</span></p>')
    ev = ck.get("events") or []
    if ev:
        P.append('<p class="sub" style="margin:4px 0 0">최근 바뀐 날: ' + " / ".join(f"{_e(e['date'][5:])} {_e(e['text'])}" for e in ev[-5:]) + "</p>")
    return P


def _html_checklist(r: dict) -> list[str]:
    ck = r.get("checklist")
    if not ck or ck.get("burden") is None:
        return []
    lo, hi = ck.get("cut") or (None, None)
    P = ["<h2>매크로 부담 점수</h2>", '<div class="card tm">']
    col = {"높음": "var(--dn)", "낮음": "var(--up)"}.get(ck.get("level"), "var(--warn)")
    p3 = ck.get("burden_6m_ago")
    P.append(f'<div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><span style="font-size:2rem;font-weight:700;color:{col}">{ck["burden"]:.0f}</span>'
             f'<span class="muted">/ 100 · <b>{_e(_ck_level(ck))}</b> 구간'
             + (f' · 6개월 전 {p3:.0f} → {_e(_ck_move(ck))}' if p3 is not None else "") + '</span></div>')
    P.append('<p class="sub" style="margin:2px 0 6px">낮을수록 좋음.'
             + (f' 낮음 {lo:.0f} 이하 · 높음 {hi:.0f} 이상.' if lo is not None else "")
             + f' 자료 {_e(ck["data_to"])}까지.</p>')
    P += _ck_plain_html(ck)
    P.append(_ck_gauge(ck))
    P += _ck_change_html(ck)
    cb = _ck_contrib(ck)
    if cb:
        mx = max(abs(v) for _, v in cb) or 1
        P.append(f'<p class="sub" style="margin:10px 0 2px">점수를 올리고 내린 카드(점, 합 ≈ 점수 − 중립 {ck.get("neutral", 50):.0f})</p><table>')
        for n, v in cb:
            w = abs(v) / mx * 100
            bar = (f'<span style="display:inline-block;height:8px;width:{w:.0f}%;max-width:120px;background:{"var(--dn)" if v > 0 else "var(--up)"};opacity:.7"></span>')
            P.append(f"<tr><td>{_e(n)}</td><td style='text-align:right'>{v:+.1f}</td><td style='width:50%'>{bar}</td></tr>")
        P.append("</table>")
    for b in ck["board"]:     # 가격 반응 보드
        P.append(f'<p class="sub" style="margin:4px 0 2px">가격 반응(1주) — {_e(b["name"])}: <b>{_e(b["summary"])}</b></p><table>')
        for x in b["rows"]:
            u = "bp" if x["unit"] == "bp" else "%"
            P.append(f"<tr><td>{_e(x['label'])}</td><td>{x['from']:.4g} → {x['to']:.4g}</td><td>{x['chg']:+.1f}{u}</td>"
                     f"<td>{_e(x['arrow'])} {'악화' if x['arrow'] == '▲' else '완화' if x['arrow'] == '▼' else ''}</td></tr>")
        P.append("</table>")
    P.append('<table style="margin-top:8px"><tr><th>#</th><th>카드</th><th>흐름</th><th>가장 부담 쪽 체크</th></tr>')
    for k in ck["cards"] + ck["aux"]:
        top = max((c for c in k["checks"] if "signal" in c), key=lambda c: c["signal"], default=None)
        tt = f"{top['label']} — {_ck_state(top)}" if top else "–"
        P.append(f"<tr><td>{_e(k['no'])}</td><td>{_e(k['title'])}</td><td>{_ck_badge(k['grade'], k['word'])}</td><td class='top'>{_e(tt)}</td></tr>")
    P.append("</table>")
    for k in ck.get("ref_cards", []):     # AI 투자 · 인프라 참고 카드(2026-10-20, 점수 밖)
        P.append(f'<p style="margin:10px 0 2px"><b>{_e(k["title"])}</b> {_ck_badge(k["grade"], k["word"])} '
                 f'<span class="sub">— {_e(k["desc"])}</span></p><table><tr><th>체크</th><th>값</th><th>지금 상태</th><th>등급</th></tr>')
        for c in k["checks"]:
            g = c.get("grade") or "B"
            word = {"G": "낮음", "A": "높은 편", "R": "높음"}.get(g, _trim(c.get("why", "자료 부족")))
            P.append(f"<tr><td>{_e(c['label'])}</td><td>{_e(c.get('value_txt', '–'))}</td><td>{_e(_ck_state(c))}</td><td>{_ck_badge(g, word)}</td></tr>")
        P.append("</table>")
    if ck.get("strands"):
        P.append('<p class="sub" style="margin:8px 0 2px">같은 줄기 — 같이 움직이는 점수 체크 묶음(2016 – 상관 0.7 이상). 묶어서 다시 계산해도 점수는 거의 같음</p><table>')
        for x in ck["strands"]:
            P.append(f"<tr><td>{_e(x['name'])}</td><td class='sub'>체크 {x['n']}개</td><td>{_ck_badge(x['grade'], {'G': '낮음', 'A': '높은 편', 'R': '높음'}[x['grade']])}</td>"
                     f"<td class='sub'>{_e(' · '.join(x['labels'][:4]) + (' …' if x['n'] > 4 else ''))}</td></tr>")
        P.append("</table>")
    if ck.get("sync"):
        P.append('<p class="sub" style="margin:8px 0 2px">동시 지표 — 지금 시장 상태(예측 아님)</p><table>')
        for c in ck["sync"]:
            P.append(f"<tr><td>{_e(c['label'])}</td><td>{_e(c.get('value_txt', '–'))}</td><td>{_e(_ck_state(c))}</td></tr>")
        P.append("</table>")
    P.append("</div>")
    P.append('<details class="fold"><summary>체크리스트 전체 — 체크 · 값 · 형태 · 지금 상태 · 등급 · 흐름 지속</summary>')
    pend = ck.get("pending", [])
    for k in ck["cards"] + ck.get("ref_cards", []) + ck["aux"] + pend:
        badge = "" if k in pend else _ck_badge(k["grade"], k["word"])
        P.append(f"<p><b>{_e(k['no'])}. {_e(k['title'])}</b> {badge} — {_e(_trim(k['desc']))}</p>")
        P.append("<table><tr><th>체크</th><th>값 · 날짜</th><th>형태 · 방향</th><th>지금 상태</th><th>등급</th><th>6개월 흐름</th></tr>"
                 + "".join(_ck_row(c) for c in k["checks"]) + "</table>")
    P.append("<p>점수 = 체크 신호 평균을 2016년 이후 하위 · 상위 5%가 0 · 100이 되게 늘린 값. n년 순위 = 최근 n년 중 위치 · "
             "n개월 흐름 = n개월 변화 ÷ 평소 변화폭(σ) · 국면 = 5년 수준 상 · 하 × 6개월 상승 · 하락. 원천: FRED · yfinance.</p></details>")
    return P


def _lq_spark(it: dict, W=200, H=64) -> str:
    pts = [(d, v) for d, v in sorted((it.get("series_1y") or {}).items()) if v is not None]
    if len(pts) < 4:
        return ""
    vals = [v for _, v in pts] + [it["value"]]
    med, ab = it.get("median_1y"), it.get("abs")
    extra = [x for x in (med, ab) if x is not None and (ab is None or x != ab or min(vals) * 0.5 <= x <= max(vals) * 1.5)]
    lo, hi = min(vals + extra), max(vals + extra)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    X = lambda i: i / (len(pts) - 1) * (W - 4) + 2
    Y = lambda v: 4 + (hi - v) / (hi - lo) * (H - 8)
    col = "var(--dn)" if it.get("alert") else "var(--tx)"
    line = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(pts))
    g = f'<svg viewBox="0 0 {W} {H}" width="100%" style="display:block" role="img" aria-label="{_e(it["name"])} 1년">'
    if med is not None:
        g += f'<line x1="0" x2="{W}" y1="{Y(med):.1f}" y2="{Y(med):.1f}" stroke="var(--dim)" stroke-dasharray="3 3" opacity=".7"/>'
    if ab is not None and lo <= ab <= hi:
        g += f'<line x1="0" x2="{W}" y1="{Y(ab):.1f}" y2="{Y(ab):.1f}" stroke="var(--dn)" stroke-dasharray="1 3" opacity=".8"/>'
    g += (f'<polyline points="{line}" fill="none" stroke="{col}" stroke-width="1.4"/>'
          f'<circle cx="{X(len(pts) - 1):.1f}" cy="{Y(pts[-1][1]):.1f}" r="2.5" fill="{col}"/></svg>')
    return g


def _lq_val(it, v, chg=False):
    if v is None:
        return "–"
    u = it["unit"]
    if u == "bp":
        return f"{v:+,.0f}bp" if chg else f"{v:,.0f}bp"
    if u == "x":
        return f"{v:+.2f}" if chg else f"{v:.2f}x"
    if chg:
        return f"{v:+,.0f}" if abs(v) >= 100 else f"{v:+.1f}"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.1f}"


def _tier_chart(t: dict, color: str, W=360, H=70) -> str:
    pts = [(d, v) for d, v in sorted(t["series_3y"].items()) if v is not None]
    if len(pts) < 4:
        return ""
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    X = lambda i: i / (len(pts) - 1) * (W - 4) + 2
    Y = lambda v: 4 + (hi - v) / (hi - lo) * (H - 8)
    line = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(pts))
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" style="display:block" role="img" aria-label="{_e(t["name"])} 3년">'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6"/></svg>')


def _html_liquidity(r: dict) -> list[str]:
    lq = r.get("liquidity")
    if not lq:
        return []
    al = [i for i in lq["items"] if i.get("alert")]
    P = ["<h2>유동성 · 신용 모니터</h2>", '<div class="card tm">']
    P.append(f'<p style="margin:0 0 4px"><b style="color:{"var(--dn)" if al else "var(--up)"}">{"● 경보 " + str(len(al)) + "개" if al else "● 경보 없음"}</b> — {_e(lq["headline"])}</p>')
    if lq.get("issues"):
        P.append('<ul style="margin:4px 0 8px;padding-left:18px">' + "".join(f'<li style="font-size:0.85rem;line-height:1.6">{_e(s)}</li>' for s in lq["issues"]) + "</ul>")
    P.append('<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px">')
    for it in lq["items"]:
        if it.get("missing"):
            continue
        col = "var(--dn)" if it.get("alert") else "var(--tx)"
        why = f'<div class="sub" style="color:var(--dn)">{_e(" · ".join(it["why"]))}</div>' if it.get("why") else ""
        P.append(f'<div style="border:1px solid var(--line);padding:6px 8px">'
                 f'<div style="font-size:0.78rem;font-weight:600">{_e(it["name"])}</div><div class="sub">{_e(it["desc"])}</div>'
                 f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px">'
                 f'<span style="font-size:1.1rem;font-weight:700;color:{col}">{_lq_val(it, it["value"])}</span>'
                 f'<span class="sub">1주 {_lq_val(it, it["chg_1w"], True)} · 1개월 {_lq_val(it, it["chg_1m"], True)} · 백분위 {it["pct_1y"]:.0%}</span></div>'
                 f'{_lq_spark(it)}{why}<div class="sub" style="text-align:right">기준일 {_e(it["date"][5:])}</div></div>')
    P.append("</div>")
    P.append('<p class="sub" style="margin:4px 0 0">회색 점선 = 1년 중앙값 · 빨간 점선 = 절대 경보선 · 빨간 선 = 경보. '
             'VKOSPI는 KIS 지수 시세(2_kr, 장 마감 뒤 갱신 — 파일이 없으면 코스피 20일 실현 변동성으로 대신).</p>')
    tiers = lq.get("tiers") or []
    if tiers:
        TC = {"ig": "#3e63dd", "bbb_us": "#30a46c", "hy": "#8e4ec6", "ccc": "#e5484d"}
        P.append('<p style="margin:12px 0 2px;font-size:0.85rem"><b>미국 회사채 신용 스프레드</b> <span class="sub">(일별, 국채 대비 가산금리, 3년)</span> — '
                 + " · ".join(f'<span style="color:{TC.get(t["key"])}">{_e(t["name"].split("(")[0].strip())}</span> {t["value"]:,.0f}bp' for t in tiers) + "</p>")
        for t in tiers:
            P.append(f'<div style="display:flex;justify-content:space-between;font-size:0.78rem;margin-top:6px"><b style="color:{TC.get(t["key"])}">{_e(t["name"])}</b>'
                     f'<span class="sub">최근 {t["value"]:,.0f}bp({_e(t["date"][5:])}) · 3년 범위 {t["range_3y"][0]:,.0f} – {t["range_3y"][1]:,.0f}bp · 1개월 {t["chg_1m"]:+,.0f}bp</span></div>'
                     + _tier_chart(t, TC.get(t["key"], "var(--tx)")))
    ks = lq.get("kr_state") or []
    if ks:      # 국내 상태 지도(2026-10-17 사용자 — 레버리지 쏠림 · 신용 위치 · 수급 달력, 방향 신호 아님)
        P.append('<p style="margin:12px 0 2px;font-size:0.85rem"><b>국내 상태</b> <span class="sub">(지금 상태 설명 — 방향 신호 아님)</span></p>'
                 '<ul style="margin:2px 0 0;padding-left:18px">' + "".join(
                     f'<li style="font-size:0.84rem;line-height:1.6{";color:var(--warn)" if x.get("flag") else ""}">{_e(_trim(x["text"]))}</li>' for x in ks) + "</ul>")
    P.append(f'<p class="sub" style="margin:8px 0 0">{_e(_trim(lq["rule"]))}. 원천: ECOS · FRED · Yahoo.</p></div>')
    return P


# ── 외국인 시선(4_macro foreign_view.json, 2026-10-15 사용자) — 달러로 셈하는 외국인 쪽에서 본 한국. 동시 지표(예측 아님), 아침판만 ──
FV_COLOR = {"한국 EWY": "#e5484d", "대만 EWT": "#30a46c", "나스닥 QQQ": "#3e63dd", "브라질 EWZ": "#f76b15",
            "인도 INDA": "#8b8d98", "일본 EWJ": "#ab4aba", "신흥국 EEM": "#ffc53d",
            "코스피": "#e5484d", "닛케이": "#ab4aba", "대만 가권": "#30a46c", "항셍": "#8b8d98", "상해": "#ffc53d"}
FV_VERDICT_COLOR = {"한국 최약세": "var(--dn)", "괴리": "var(--warn)", "한국만 과도 매도": "var(--dn)", "발동 — 외국인 자금 이탈 가능성": "var(--warn)",
                    "발동": "var(--warn)", "아직 아님": "var(--up)", "원화 강세": "var(--tx)", "원화 약세": "var(--dn)"}


def _fmt_usd(m) -> str:
    """백만 달러 → '−212억 달러' 꼴."""
    if m is None:
        return "–"
    return f"{m / 100:+,.0f}억 달러"


def _lines_chart(ser: dict, now_label: dict | None = None, W=360, H=170) -> str:
    """{이름: {날짜: 값}} 여러 선 — 첫날 = 0 누적 % 그림."""
    if not ser:
        return ""
    L, B = 30, 20
    dates = sorted({d for s in ser.values() for d in s})
    vals = [v for s in ser.values() for v in s.values() if v is not None]
    lo, hi = min(vals + [0]) - 2, max(vals + [0]) + 2
    X = lambda d: L + dates.index(d) / max(1, len(dates) - 1) * (W - L - 6)
    Y = lambda v: 6 + (hi - v) / (hi - lo) * (H - B - 6)
    g = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W * 1.6:.0f}px;display:block" role="img" aria-label="누적 수익 비교">']
    rng = hi - lo
    step = 20 if rng > 60 else (10 if rng > 25 else 5)
    for t in range(int(lo // step) * step, int(hi) + 1, step):
        if lo <= t <= hi:
            g.append(f'<line x1="{L}" x2="{W - 6}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="var(--line)" stroke-width="{1.2 if t == 0 else 0.6}"/>'
                     f'<text x="{L - 4}" y="{Y(t) + 3:.1f}" font-size="8" fill="var(--dim)" text-anchor="end">{t}</text>')
    for i in (0, len(dates) // 2, len(dates) - 1):
        g.append(f'<text x="{X(dates[i]):.1f}" y="{H - 6}" font-size="8" fill="var(--dim)" text-anchor="middle">{dates[i][5:].replace("-", "/")}</text>')
    for nm, s in ser.items():
        pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in sorted(s.items()) if v is not None)
        w = 2.6 if nm in ("한국 EWY", "코스피") else 1.4
        dash = ' stroke-dasharray="3 3"' if nm in ("인도 INDA", "항셍") else ""
        g.append(f'<polyline points="{pts}" fill="none" stroke="{FV_COLOR.get(nm, "var(--tx)")}" stroke-width="{w}"{dash}/>')
    g.append("</svg>")
    last = {nm: [v for _, v in sorted(s.items()) if v is not None][-1] for nm, s in ser.items()}
    leg = " ".join(f'<span style="white-space:nowrap;margin-right:8px"><span style="display:inline-block;width:10px;height:3px;background:{FV_COLOR.get(nm)};vertical-align:middle"></span> {_e(nm)} {(now_label or last)[nm]:+.1f}%</span>'
                   for nm in ser)
    return "".join(g) + f'<p class="sub" style="margin:2px 0 0">{leg}</p>'


def _html_foreign(r: dict) -> list[str]:
    fv = r.get("foreign_view")
    if not fv:
        return []
    st = fv.get("story") or {}
    P = ["<h2>외국인 시선 — 국장 · 원화 · 외인 자금</h2>", '<div class="card tm">']
    if st:
        P.append(f'<p style="margin:0 0 4px;font-size:0.9rem;line-height:1.6"><b>{_e(st.get("chain_words", st["chain"]))}</b></p>'
                 f'<p class="muted" style="margin:0 0 8px;line-height:1.65">{_e(st["paragraph"])}</p>')
        for s in st["steps"]:
            col = ("var(--dn)" if s.get("warn") or any(k in s["verdict"] for k in ("크게 빠졌다", "대량으로 팔", "번졌다", "빠져나가는")) else
                   "var(--warn)" if any(k in s["verdict"] for k in ("번지지 않았다", "아직 작다", "약했다")) else
                   "var(--up)" if any(k in s["verdict"] for k in ("버텼다", "대량으로 사", "규모의 매매는 아니다")) else "var(--tx)")
            body = f'<div style="font-size:0.82rem;line-height:1.6">{_e(s["text"])}</div>'
            if s.get("ev2") is not None or s.get("ev1") is not None:
                lst = lambda xs, h: (f'<div class="sub" style="margin-top:3px">{h}</div><ul style="margin:0;padding-left:18px">'
                                     + "".join(f'<li style="font-size:0.8rem">{_e(x)}</li>' for x in xs) + "</ul>") if xs else ""
                body += lst(s.get("ev2"), "② 쪽 근거") + lst(s.get("ev1"), "① 쪽 근거") + lst(s.get("pending"), "아직 확인 불가") + lst(s.get("counter"), "반대 방향 압력")
            if "idx" in s.get("charts", []) and st.get("idx_series"):
                body += '<div class="sub" style="margin-top:4px">자국 통화 지수 1개월</div>' + _lines_chart(st["idx_series"])
            if "etf" in s.get("charts", []) and fv["etf"]["series"]:
                body += ('<div class="sub" style="margin-top:4px">달러 기준 국가 ETF 누적(6개월)</div>'
                         + _lines_chart(fv["etf"]["series"], {k: v["6개월"] for k, v in fv["etf"]["now"].items()}))
            P.append(f'<div style="border-left:3px solid {col};padding:4px 0 6px 10px;margin:6px 0">'
                     f'<div class="sub">{s["no"]}. {_e(s.get("q", s.get("title", "")))}</div>'
                     f'<div style="font-size:0.9rem;font-weight:700;color:{col};margin:1px 0 3px">{_e(s["verdict"])}</div>{body}</div>')
        P.append('<p class="sub" style="margin:6px 0 0">지금 상황 설명 · 방향 판단 아님.</p>')
    # 숫자 표(접힘)
    dec, sp, fl = fv["usd_kospi"]["decomp"], fv["fx_split"]["split"], fv["foreign"]["flows"]
    rows = "".join(f"<tr><td>{nm}</td><td>{dec[nm]['usd']:+.1f}%</td><td>{dec[nm]['local']:+.1f}%</td><td>{dec[nm]['fx']:+.1f}%</td>"
                   f"<td>{sp.get(nm, {}).get('won_own', 0):+.1f}%</td></tr>" for nm in ("1개월", "3개월", "6개월") if nm in dec)
    fr = "".join(f"<tr><td>{nm}</td><td>{_fmt_usd(fl[nm]['usd_m'])}</td><td class='sub'>3년 중 {fl[nm]['rank3y']:.0%} 위치</td></tr>" for nm in ("5일", "20일", "60일") if nm in fl)
    ef = fv.get("etf_flows") or {}
    n = (ef.get("EWY") or {}).get("days", 0)
    etf = (f"ETF 자금 유출입: {_e((ef.get('EWY') or {}).get('first', ''))}부터 주식 수를 매일 쌓는 중 — 이틀째부터 표시." if n < 2 else
           "".join(f"{_e(t)} {_fmt_usd(v.get('flow_usd_m'))}({v['days']}일) · " for t, v in ef.items() if v.get("days", 0) >= 2))
    P.append('<details class="fold" style="margin-top:8px"><summary>숫자 자세히 — 달러 코스피 분해 · 외국인 순매수 · ETF 자금</summary>'
             f"<table><tr><th></th><th>달러 수익</th><th>주가 몫</th><th>환율 몫</th><th>원화 고유</th></tr>{rows}</table>"
             f"<p>외국인 순매수(달러 환산, {_e(fv['foreign']['date'])}까지, 매일 갱신)</p><table>{fr}</table><p>{etf}</p></details>")
    P.append("</div>")
    return P
