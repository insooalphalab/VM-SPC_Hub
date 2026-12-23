"""리포트에 넣는 3D 그림(art/img/*.webp) — 이름으로 부르고, 한 페이지에서 쓰인 그림만 CSS에 한 번씩 넣는다.

그림은 art/make_art.py가 미리 그려 둔 것(만화 잉크 그림체, 직접 그림). 매일 실행 때는 읽기만 한다.
그림마다 뜻이 하나씩 있다: 곰 = 하락장, 황소 = 상승장, 게 = 횡보·전환, 차단기 = 신규 매수 규칙, 수면 = 250일선(잠수함 아래 · 기구 위),
짐 하나 = 매크로 부담 10점, 동전 하나 = 평소 거래대금 몫. 전망으로 읽힐 그림(맑음 · 비 · 로켓 등)은 넣지 않는다.
"""
from __future__ import annotations

import base64
import functools
import html
import re
from pathlib import Path

IMG = Path(__file__).resolve().parent / "art" / "img"
ANIMAL = {"하락장": "bear", "상승장": "bull"}                      # 그 밖(횡보·전환) = 게
THEME = [   # (이름에 들어 있는 말, 그림) — 위에서부터 처음 맞는 것
    ("소부장", "gear"), ("반도체", "chip"), ("전력기기", "bolt"), ("유틸리티", "bolt"), ("원전", "reactor"), ("원자력", "reactor"), ("우라늄", "reactor"),
    ("2차전지", "battery"), ("리튬", "battery"), ("화장품", "lipstick"), ("조선", "ship"), ("해운", "ship"), ("로봇", "robot"), ("AI", "robot"),
    ("방산", "tank"), ("자동차", "car"), ("전기차", "car"), ("바이오", "capsule"), ("헬스", "capsule"), ("의료", "capsule"), ("제약", "capsule"),
    ("IT", "phone"), ("통신", "phone"), ("소프트웨어", "phone"), ("금융", "bank"), ("은행", "bank"), ("보험", "bank"), ("증권", "bars"),
    ("에너지", "drum"), ("석유", "drum"), ("금광", "gold"), ("구리", "gold"), ("철강", "ingot"), ("소재", "ingot"), ("건설", "crane"), ("산업재", "crane"),
    ("운송", "plane"), ("항공", "plane"), ("여행", "plane"), ("우주", "plane"), ("게임", "pad"), ("인터넷", "globe"), ("필수소비재", "noodle"),
    ("소비재", "noodle"), ("엔터", "mic"), ("미디어", "mic"), ("부동산", "house"), ("주택", "house"), ("클라우드", "cloud"), ("사이버보안", "guard")]


@functools.lru_cache(maxsize=None)
def _size(name: str) -> tuple[int, int]:
    from PIL import Image
    with Image.open(IMG / f"{name}.webp") as im:
        return im.size


def art(name: str, px: int, label: str = "", style: str = "") -> str:
    """작은 그림 — px = 정사각형 한 변. label이 없으면 꾸밈(읽어 주지 않음)."""
    a = f'role="img" aria-label="{html.escape(label, quote=True)}"' if label else 'aria-hidden="true"'
    return f'<i class="ar a-{name}" style="width:{px}px;height:{px}px;{style}" {a}></i>'


def scene(name: str, label: str) -> str:
    """칸 폭에 맞춘 장면 — 그림 파일이 없으면 빈 글."""
    if not (IMG / f"{name}.webp").exists():
        return ""
    w, h = _size(name)
    return f'<i class="ar as a-{name}" style="aspect-ratio:{w}/{h}" role="img" aria-label="{html.escape(label, quote=True)}"></i>'


def theme_icon(name: str, px: int = 32) -> str:
    k = next((v for w, v in THEME if w in name), None)
    return art(k, px) if k else f'<i style="display:inline-block;width:{px}px"></i>'


def coins(x: float, px: int = 17, most: int = 4) -> str:
    """동전 — 하나 = 평소의 1배, 반쪽 = 0.5배."""
    k = min(most * 2, round(x * 2))
    half = f'<i class="ar a-coin" style="width:{px / 2:g}px;height:{px}px;background-size:{px}px;background-position:left center"></i>'
    return f'<span class="cn">{art("coin", px) * (k // 2)}{half if k % 2 else ""}</span>'


def gate_scene(state: str, back: int, need: int, is_open: bool) -> str:
    """차단기 장면 — 봉의 노란 칸 = 오늘 복귀한 섹터 / 필요한 섹터(20칸). 봉이 올라가는지는 Core 판정(is_open)만 따른다. 상승장은 차단기 없음."""
    who = ANIMAL.get(state, "crab")
    if who == "bull" or not need:
        return scene("sc-gate-bull" if who == "bull" else f"sc-gate-{who}-00", f"코스피 {state}")
    k = "open" if is_open else f"{max(0, min(20, round(back / need * 20))):02d}"
    return scene(f"sc-gate-{who}-{k}", f"코스피 {state}, 복귀 섹터 {back}/{need}, 차단기 {'올라감' if is_open else '내려감'}")


def load_scene(v: float) -> str:
    n = max(0, min(10, round(v / 10)))
    return scene(f"sc-load-{n:02d}", f"매크로 부담 {v:.0f}점, 짐 {n}개")


def _name_lines(name: str, most: float) -> list[str]:
    """그림 아래 이름 — 칸보다 길면 비슷한 길이 두 줄로. 한글 1, 영문 · 숫자 0.62칸으로 셈."""
    k = [0.62 if ch.isascii() else 1.0 for ch in name]
    if sum(k) <= most or len(name) < 2:
        return [name]
    i = min(range(1, len(name)), key=lambda j: abs(sum(k[:j]) - sum(k[j:]) - 0.1))
    return [name[:i], name[i:]]


def sea_scene(items: list[dict], h: int = 264) -> str:
    """보유 종목과 250일선 — 수면 = 250일선, 아래 = 잠수함, 위 = 기구. items = [{name, v(%), warn}]"""
    lo, hi, n = min(-20.0, *(i["v"] for i in items)), max(6.0, *(i["v"] for i in items)), len(items)
    any_up = any(i["v"] >= 0 for i in items)
    top, bot = (74 if any_up else 34), h - 48
    Y = lambda v: top + (hi - v) * (bot - top) / (hi - lo)
    sea, cw = Y(0), 92 / n
    side = "left:8px;right:auto" if items[-1]["v"] >= 0 and items[0]["v"] < 0 else ""        # 끝 칸이 기구면 이름표를 왼쪽으로
    step = 10 if hi - lo <= 45 else 20 if hi - lo <= 120 else 50
    o = f'<div class="sea" style="height:{h}px" role="group" aria-label="250일선 대비 위치"><div class="wa" style="top:{sea:.0f}px"></div><b class="sk" style="top:{sea - 20:.0f}px;{side}">250일선</b>'
    for g in range(-step, int(lo) - 1, -step):
        if Y(g) < h - 8:
            o += f'<div class="gl" style="top:{Y(g):.0f}px"><span>−{-g}%</span></div>'
    px = min(54, int(318 / n))
    for i, it in enumerate(items):
        up, y = it["v"] >= 0, Y(it["v"])
        ls = _name_lines(it["name"], 330 / n / 12.2)
        txt = f'<b>{"+" if it["v"] > 0 else "−"}{abs(it["v"]):.0f}%</b>' + "<br>".join(html.escape(x) for x in ls)
        pic = art("balloon" if up else "sub", px) + (art("warn", 18, "주의", "position:absolute;right:-2px;top:0") if it.get("warn") else "")
        tall = 17 + 14 * len(ls)
        t = max(2, min(sea - px - tall - 2, y - px / 2 - tall)) if up else max(sea - 4, min(h - px - tall - 1, y - px / 2))
        o += (f'<div class="it {"sv" if up else "dv"}" style="left:{cw * i:.2f}%;width:{cw:.2f}%;top:{t:.0f}px">'
              + (f"<p>{txt}</p>" if up else "") + f'<span class="pc" style="width:{px}px">{pic}</span>' + ("" if up else f"<p>{txt}</p>") + "</div>")
    return o + "</div>"


def css(body: str) -> str:
    """body에 쓰인 그림만 data URI로."""
    o = ".ar{display:inline-block;flex:none;background:center/contain no-repeat;vertical-align:middle}.as{display:block;width:100%}"
    for n in sorted(set(re.findall(r'class="ar(?: as)? a-([\w-]+)"', body))):
        p = IMG / f"{n}.webp"
        if p.exists():
            o += f".a-{n}{{background-image:url(data:image/webp;base64,{base64.b64encode(p.read_bytes()).decode()})}}"
    return o
