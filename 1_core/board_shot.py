"""요약 카드 찍기 — HTML을 이 PC의 Chrome(창 없음)으로 PNG로 바꾼다. 실패하면 None(리포트는 글만 보냄).

  python board_shot.py 화면.html 저장.png [폭] [dark] [open]     # 확인용: 폭에 맞춘 전체 화면 캡처와 가로 넘침 검사
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CHROMES = [Path("C:/Program Files/Google/Chrome/Application/chrome.exe"), Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
           Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")]
PROBE = ("<script>addEventListener('load',()=>document.fonts.ready.then(()=>{let d=document.documentElement,"
         "o=[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&!e.closest('svg'));"
         "parent.postMessage([document.body.scrollHeight,d.scrollWidth,innerWidth,o.slice(0,4).map(e=>e.className||e.tagName)],'*')}))</script></body>")


def shot(page: str, out: Path, w: int = 540, h: int | None = None, dark: bool = False, scale: int = 2, timeout: int = 90) -> dict | None:
    """page(HTML 글자열) → out(PNG). h를 주면 그 높이로 자르고, 없으면 내용 끝까지. 돌려주는 값 {height, overflow, wide}."""
    exe = next((c for c in CHROMES if c.exists()), None)
    if exe is None:
        print("[board_shot] Chrome 없음", file=sys.stderr)
        return None
    from PIL import Image
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            t = Path(td)
            (t / "a.html").write_text(page.replace("</body>", PROBE), encoding="utf-8")
            # 창 최소 폭 제한을 피하려고 iframe에 넣어 찍는다
            (t / "w.html").write_text(
                f"<!doctype html><title>0</title><body style='margin:0;background:#f0f'><iframe id=f src=a.html style='border:0;display:block;width:{w}px;height:{h or 900}px'>"
                f"</iframe><script>onmessage=e=>{{{'' if h else 'f.style.height=e.data[0]+`px`;'}document.title=JSON.stringify(e.data)}}</script>", encoding="utf-8")
            base = [str(exe), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={t / 'p'}",
                    f"--force-device-scale-factor={scale}", f"--window-size={max(w, 520)},{h or 9000}", "--virtual-time-budget=4000",
                    f"--blink-settings=preferredColorScheme={0 if dark else 1}"]
            url = (t / "w.html").as_uri()
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.run([*base, f"--screenshot={t / 'o.png'}", url], capture_output=True, timeout=timeout, creationflags=flags)
            dom = subprocess.run([*base, "--dump-dom", url], capture_output=True, timeout=timeout, creationflags=flags).stdout.decode("utf-8", "replace")
            m = re.search(r"<title>(\[.*?\])</title>", dom)
            info = json.loads(m.group(1)) if m else [0, 0, w, []]
            im = Image.open(t / "o.png").convert("RGB")
            hh = h or info[0] or im.height // scale
            im.crop((0, 0, w * scale, min(hh * scale, im.height))).save(out)
        return {"height": info[0], "overflow": bool(h and info[0] > h), "wide": info[3]}
    except Exception as ex:  # noqa: BLE001 — 카드는 없어도 리포트는 나가야 함
        print(f"[board_shot] 찍기 실패: {type(ex).__name__}: {ex}", file=sys.stderr)
        return None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[3:]
    src = Path(sys.argv[1]).read_text(encoding="utf-8")
    if "open" in a:
        src = src.replace("<details", "<details open")
    print(shot(src, Path(sys.argv[2]), next((int(x) for x in a if x.isdigit()), 390), dark="dark" in a))
