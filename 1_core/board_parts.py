"""리포트 화면 조각 — 값을 받아 SVG · HTML 글자열을 돌려준다. 외부 파일 · JS 없음.
디자인: 프롬프트스튜디오 '차단기 보드'(2026-12-23). 상승 빨강 · 하락 파랑 · 경고 노랑."""
from __future__ import annotations

import base64
import html
import io
import re
from pathlib import Path

from art_img import art

HERE = Path(__file__).resolve().parent
FONT = Path("C:/Windows/Fonts/NotoSansKR-VF.ttf")          # SIL OFL 1.1


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def won(v: float) -> str:
    return f"{v:,.0f}"


def pct(v: float, d: int = 1) -> str:
    v = round(v, d)
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.{d}f}%"


def sgn(v: float) -> str:
    return "u" if v > 0 else "d" if v < 0 else "z"


def arrow(v: float) -> str:
    return "▲" if v > 0 else "▼" if v < 0 else "―"


def badge(ok: bool) -> str:
    return f'<span class="bd ok">{art("guard", 16)}검증됨</span>' if ok else '<span class="bd ref">참고</span>'


def mix_compare(m: dict) -> str:
    """네 자산 4등분과 코스피 보유의 성과 비교(2026-12-25 사용자, 참고) — 지금 숫자만, 판단 · 전망 없음. 값은 4_macro asset_mix.json."""
    if not m:
        return ""
    row = lambda name, k: (f'<div class="s"><span>{name}</span><span><b>4등분 <i class="{sgn(m["mix"][k])}">{pct(m["mix"][k])}</i></b><br>'
                           f'코스피 보유 <i class="{sgn(m["kospi"][k])}">{pct(m["kospi"][k])}</i></span></div>')
    return (f'<div class="rf mx"><h2><span class="ht">{art("case", 32)}나눠 담기 비교</span>{badge(False)}</h2>'
            + row("올해", "ytd") + row("1년 고점 대비", "peak") + "</div>")


def alert_line(name: str, chart: dict, track: dict, now: float, w: int = 358, h: int = 136) -> str:
    """청산 사건이 난 종목의 값 흐름 + 손절선 · 목표선. 손절선 아래로 내려간 구간을 채워 '닿음'을 눈으로 보여 준다."""
    from datetime import date
    first = date.fromisoformat(chart["from"])
    sig = date.fromisoformat(track["sig"])
    e = next((i for i, d in enumerate(chart["dates"]) if d == f"{sig:%m/%d}"), 0) if sig >= first else 0
    s = max(0, e - 12)
    cl, lo, e = [r[3] for r in chart["ohlc"]][s:], [r[2] for r in chart["ohlc"]][s:], e - s
    stop, goal = track["stop"], track.get("target")
    mn, mx = min(min(lo), stop), max(max(cl), goal or 0)
    top, bot, R = 12, h - 8, w - 74
    X = lambda i: 3 + i * (R - 8) / max(1, len(cl) - 1)
    Y = lambda v: bot - (v - mn) * (bot - top) / ((mx - mn) or 1)
    line = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(cl))
    ys, yc = Y(stop), Y(cl[-1])
    below = "".join(f'<rect x="{X(i) - 2.6:.1f}" y="{ys:.1f}" width="4.2" height="{max(1.5, Y(v) - ys):.1f}"/>'
                    for i, v in enumerate(lo) if i >= e and v <= stop)
    # 오른쪽 이름표 세 개가 겹치지 않게 위에서부터 32px 간격
    marks = sorted([(ys, "손절", stop, "")] + ([(Y(goal), "목표", goal, "")] if goal else []) + [(yc, "지금", now, "b")])
    ylab, prev = [], -99.0
    for y, *m in marks:
        prev = max(y, prev + 32)
        ylab.append([prev, *m])
    over = ylab[-1][0] - (h - 13)
    if over > 0:
        for i in range(len(ylab) - 1, -1, -1):
            lim = h - 13 - 32 * (len(ylab) - 1 - i)
            ylab[i][0] = min(ylab[i][0], lim)
    lab = "".join(f'<text x="{w}" y="{y - 3:.1f}" text-anchor="end" class="t1 {c}">{k}</text>'
                  f'<text x="{w}" y="{y + 11:.1f}" text-anchor="end" class="t2 {c}">{won(v)}</text>' for y, k, v, c in ylab)
    yg = f'<line x1="0" x2="{R}" y1="{Y(goal):.1f}" y2="{Y(goal):.1f}" class="lg"/>' if goal else ""
    anchor = "start" if X(e) < 50 else "middle"
    return (f'<svg class="al" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(name)} 값 흐름, 손절 {won(stop)}">'
            f'{yg}<g class="bel">{below}</g><line x1="0" x2="{R}" y1="{ys:.1f}" y2="{ys:.1f}" class="ls"/><polyline points="{line}" class="ln"/>'
            f'<line x1="{X(e):.1f}" x2="{X(e):.1f}" y1="{max(16, Y(cl[e]) - 14):.1f}" y2="{max(18, Y(cl[e]) - 4):.1f}" class="tick"/>'
            f'<text x="{X(e):.1f}" y="{max(12, Y(cl[e]) - 18):.1f}" text-anchor="{anchor}" class="t1">{sig:%m/%d} {esc(track["kind"])}</text>'
            f'<circle cx="{X(len(cl) - 1):.1f}" cy="{yc:.1f}" r="5" class="now"/>{lab}</svg>')


def range_bar(p: float, w: int = 150, h: int = 18, marks: tuple = ()) -> str:
    """왼쪽 끝 0 – 오른쪽 끝 100 안의 위치."""
    X = lambda q: 6 + max(0, min(100, q)) * (w - 12) / 100
    ms = "".join(f'<line x1="{X(q):.1f}" x2="{X(q):.1f}" y1="1" y2="{h - 1}" class="zero"/>' for q in marks)
    return (f'<svg class="tr" viewBox="0 0 {w} {h}" aria-hidden="true"><rect x="0" y="{h / 2 - 3}" width="{w}" height="6" class="box"/>{ms}'
            f'<rect x="{X(p) - 5:.1f}" y="{h / 2 - 7}" width="10" height="14" class="dot"/></svg>')


def candles(name: str, chart: dict, now: float, extra: tuple = (), n: int = 60, w: int = 326, h: int = 160) -> str:
    """최근 n거래일 봉 + 30일선. extra = [(이름, 값)] 가로 점선(손절 · 목표)."""
    o, ma = chart["ohlc"][-n:], chart["ma30"][-n:]
    R = w - 76
    lo, hi = min(r[2] for r in o), max(r[1] for r in o)
    extra = [(k, v) for k, v in extra if v and lo * .75 <= v <= hi * 1.25]     # 너무 먼 선은 봉을 납작하게 만들어 뺌
    mn, mx = min([lo] + [v for _, v in extra]), max([hi] + [v for _, v in extra])
    Y = lambda v: h - 24 - (v - mn) * (h - 36) / ((mx - mn) or 1)
    st, g = R / len(o), ""
    for i, (a, b, c, d) in enumerate(o):
        x, k = i * st + st / 2, "u" if d >= a else "d"
        g += (f'<path class="{k}" d="M{x:.1f} {Y(b):.1f}V{Y(c):.1f}"/><rect class="{k}" x="{x - st * .32:.1f}" y="{Y(max(a, d)):.1f}" '
              f'width="{st * .64:.1f}" height="{max(1, abs(Y(a) - Y(d))):.1f}"/>')
    m = " ".join(f"{i * st + st / 2:.1f},{Y(v):.1f}" for i, v in enumerate(ma) if v == v and mn <= v <= mx)
    used, labs = [], ""
    for k, v, c in [("", now, "b")] + [(k, v, "") for k, v in extra] + [("고", hi, ""), ("저", lo, "")]:
        y = Y(v) + 4
        if any(abs(y - q) < 13 for q in used):
            continue
        used.append(y)
        labs += f'<text x="{w}" y="{y:.1f}" text-anchor="end" class="{c}">{k} {won(v)}</text>'
    ex = "".join(f'<line x1="0" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="lv"/>' for _, v in extra)
    return (f'<svg class="cd" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(name)} 최근 {len(o)}거래일 봉차트">{ex}{g}<polyline points="{m}" class="ma"/>{labs}'
            f'<text x="0" y="{h - 2}">{len(o)}거래일</text><text x="{R}" y="{h - 2}" text-anchor="end">오늘</text></svg>')


def heat_row(v: list[float], w: int = 160, h: int = 16) -> str:
    c = w / len(v)
    return (f'<svg class="ht" preserveAspectRatio="none" viewBox="0 0 {w} {h}" role="img" aria-label="20일 등락, 오늘 {pct(v[-1])}">'
            + "".join(f'<rect x="{i * c + .5:.1f}" y="0" width="{c - 1:.1f}" height="{h}" class="{sgn(x)}" style="opacity:{min(1, .14 + abs(x) / 5):.2f}"/>'
                      for i, x in enumerate(v)) + "</svg>")


# ── 서체 · 페이지 ─────────────────────────────────────────────────────────

def font_css(text: str, family: str = "RptSans") -> str:
    """그날 글에 나온 글자만 추린 가변 서체(굵기 400 – 900)를 HTML 안에 넣는다. 서체 파일이나 fontTools가 없으면 빈 값(기기 서체로 보임)."""
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        f = TTFont(FONT)
        opt = subset.Options()
        opt.layout_features, opt.hinting, opt.name_IDs, opt.notdef_outline = ["kern", "liga", "ccmp"], False, [0, 1, 2, 13, 14], True
        s = subset.Subsetter(opt)
        s.populate(text=text + "0123456789+−-.,%▲▼―·…")
        s.subset(f)
        f = instancer.instantiateVariableFont(f, {"wght": (400, 900)})
        f.flavor = "woff"
        b = io.BytesIO()
        f.save(b)
    except Exception as ex:  # noqa: BLE001 — 서체가 없어도 리포트는 나가야 함
        print(f"[board] 서체 넣기 생략: {type(ex).__name__}: {ex}")
        return ""
    return (f"@font-face{{font-family:'{family}';font-weight:400 900;font-display:swap;"
            f"src:url(data:font/woff;base64,{base64.b64encode(b.getvalue()).decode()}) format('woff')}}")


def page(body: str, css: str, title: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", body)) + title
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light"><title>{esc(title)}</title>'
            '<!-- 서체: Noto Sans KR (SIL OFL 1.1, 글자 추림) / 그림: 직접 그림 -->'
            f'<style>{font_css(text)}{css}</style></head><body>{body}</body></html>')
