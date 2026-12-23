"""리포트 그림 다시 그리기 — visual-tone 스킬의 3D 엔진으로 주식용 소품을 "만화 잉크" 그림체(2026-12-24 사용자 선택)로 그려 img/*.webp로 저장한다.

  python -X utf8 1_core/art/make_art.py                 # 없는 그림만
  python -X utf8 1_core/art/make_art.py chip sc-gate     # 이름이 이렇게 시작하는 것만 다시
  python -X utf8 1_core/art/make_art.py --fast --out 폴더  # 시험용(거친 테두리)

매일 도는 리포트는 이 파일을 부르지 않는다 — img/에 미리 그려 둔 그림을 읽기만 한다(board.py). 그림을 바꿀 때만 돌린다.
필요한 것: ~/.claude/skills/visual-tone, Chrome 또는 Edge, 인터넷(three.js). 소품은 stock_props.js에 직접 그린 것이라 출처 표기가 없다.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = Path.home() / ".claude" / "skills" / "visual-tone"
PAL = {"main": "#1f8a78", "ink": "#1c1c22", "point": "#ffc71f", "stop": "#f0512f", "ok": "#35b56a"}   # 청록 + 노랑 + 검은 테두리. 상승 빨강 · 하락 파랑과 겹치지 않게
ICON_PX, SUB_PX, SCENE_PX = 160, 200, 1080


def jobs() -> dict[str, dict]:
    """{파일 이름: 그릴 일} — 값이 들어가는 장면은 나올 수 있는 값을 모두 미리 그린다."""
    names = re.findall(r"^W\('([\w-]+)'", (HERE / "stock_props.js").read_text(encoding="utf-8"), re.M)
    out = {n: {"prop": n} for n in names if not n.startswith("sc-")}
    for who in ("bear", "crab"):
        out |= {f"sc-gate-{who}-{k:02d}": {"prop": "sc-gate", "text": [who, str(k)]} for k in range(21)}
        out[f"sc-gate-{who}-open"] = {"prop": "sc-gate", "text": [who, "20", "1"]}
    out["sc-gate-bull"] = {"prop": "sc-gate", "text": ["bull", "0", "0", "1"]}
    return out | {f"sc-load-{k:02d}": {"prop": "sc-load", "text": [str(k)]} for k in range(11)}


def ink_engine(js: str) -> str:
    """visual-tone 엔진에 만화 잉크 그림체를 끼운다: 빛을 한 곳에 고정(3단 명암이 흐려지지 않게) + inkStyle()."""
    def rep(a: str, b: str) -> None:
        nonlocal js
        if js.count(a) != 1:
            raise SystemExit(f"visual-tone 엔진이 바뀌었습니다 — make_art.ink_engine을 맞춰 주세요: {a[:50]}")
        js = js.replace(a, b)
    rep("// 해와 하늘빛을", (HERE / "ink_style.js").read_text(encoding="utf-8") + "// 해와 하늘빛을")
    rep("r.setRenderTarget(acc); r.clear();", "inkStyle(S, o.asp[0] > 1000 ? .045 : .075); r.setRenderTarget(acc); r.clear();")
    rep("const key = i % 5 < 3;", "const key = true;")
    rep(".25 + (rnd() - .5) * .34, 1.15, .95 + (rnd() - .5) * .34", ".35, 1.25, .95")
    rep("sun.intensity = key ? 3.2 : 2.75", "sun.intensity = 2.6")
    rep("new T.AmbientLight('#e6eefb', .55)", "new T.AmbientLight('#ffffff', 1.05)")
    return js


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--out", type=Path, default=HERE / "img")
    a = ap.parse_args()
    sys.path.insert(0, str(SKILL / "scripts"))
    import tone
    from PIL import Image
    a.out.mkdir(parents=True, exist_ok=True)
    todo = {k: j for k, j in jobs().items() if (any(k.startswith(n) for n in a.names) if a.names else not (a.out / f"{k}.webp").exists())}
    if not todo:
        print("새로 그릴 그림 없음")
        return 0
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        base = tone.ASSETS
        (t / "engine.html").write_bytes((base / "engine.html").read_bytes())
        (t / "engine.js").write_text(ink_engine((base / "engine.js").read_text(encoding="utf-8")), encoding="utf-8")
        # 창고 소품과 이름이 겹치면 뒤에 등록한 이쪽 것이 이긴다
        (t / "props.js").write_text((base / "props.js").read_text(encoding="utf-8") + "\n" + (HERE / "stock_props.js").read_text(encoding="utf-8"), encoding="utf-8")
        tone.ASSETS = t
        tone.props.cache_clear()
        files, n, errs = tone.draw(list(todo.values()), tone.palette(PAL), t / "o", 8 if a.fast else 32)
        for (k, _), f in zip(todo.items(), files):
            p = t / "o" / f
            if not p.exists():
                continue
            im = Image.open(p).convert("RGBA")
            if k.startswith("sc-"):
                im.thumbnail((SCENE_PX, SCENE_PX), Image.LANCZOS)
            else:                                          # 작은 그림은 정사각형 가운데에 놓아 크기를 맞춘다
                side = max(im.size) + 8
                sq = Image.new("RGBA", (side, side))
                sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
                px = SUB_PX if k in ("sub", "balloon") else ICON_PX
                im = sq.resize((px, px), Image.LANCZOS)
            im.save(a.out / f"{k}.webp", "WEBP", quality=86, method=6)
    for e in errs:
        print("문제:", e)
    print(f"{len(todo)}개 중 {n}개 그림 → {a.out}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
