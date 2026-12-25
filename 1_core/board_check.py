"""보내는 화면 점검 — 가장 최근 마감 · 아침 · 주말판과 특수한 날(청산 · 후보 · 상승장 · 자료 빠짐)을 가짜 값으로 만들어 report-polish 스킬에 넣는다.

  python -X utf8 board_check.py            # 줄 정렬 · 줄바꿈 · 넘침 (휴대폰 폭 셋, 접힘 · 펼침) + 카드 넘침
  python -X utf8 board_check.py 폴더        # 만든 화면 · 카드를 그 폴더에 남김(눈으로 볼 때)

보내거나 results/를 고치지 않는다. board.py · board.css · art/를 고치면 돌려 본다. 스킬이 없는 PC에서는 카드만 본다.
"""
from __future__ import annotations

import copy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import board
import report_data as D

SKILL = Path.home() / ".claude/skills/report-polish/scripts/polish_check.py"


def cases() -> dict[str, dict]:
    kr, us = D._dates("2_kr_market")[-1], D._dates("3_us_market")[-1]
    pm, am, wk = D.build(kr, "pm"), D.build(us, "am"), D.build(us, "am", weekend=True)
    for r in (pm, am, wk):
        r["warn"] = ""
    out = {"마감": pm, "아침": am, "주말": wk}

    def variant(name: str, base: dict) -> dict:
        out[name] = copy.deepcopy(base)
        return out[name]

    for name, base in (("마감_청산", pm), ("아침_청산", am)):
        r = variant(name, base)
        r["warn"] = "시험 단계"
        for h in [h for h in r.get("holdings", []) if h.get("detail") and h.get("facts")][:2]:
            c = h["facts"]["close"]
            h["detail"]["track"] = {"kind": "가짜 이탈", "sig": h["facts"]["chart"]["from"], "d": 12, "limit": 20, "stop": c * .97, "target": c * 1.2, "act": "",
                                    "event": "손절선 닿음", "event_date": kr, "event_ago": 0}
    r = variant("마감_대량복귀", pm)
    r["regime"].update(state="하락장", mass_today=True, strategy="대량 복귀일 가짜 이탈 (응축 종목 제외)")
    r["srcs"]["2_kr_market"]["_items"]["mass_recovery"]["value"].update(sectors=23, cut=20, today=True)
    r["candidates"] = [{"code": "0", "name": f"긴이름후보종목{i}", "setup": "대량 복귀일 복귀(오늘 종가) → 내일 시가 매수", "stop": 9000, "target": 12500,
                        "info": "매수가 10,000 → +1.5% · 손절 9,000 · 목표 12,500"} for i in range(4)]
    r = variant("마감_상승장", pm)
    r["regime"].update(state="상승장", days=1, mass_today=False, strategy="돌파")
    r["candidates"] = [{"code": "0", "name": "돌파후보", "setup": "오늘 첫 돌파 → 내일 시가 매수", "stop": 9000, "target": None, "info": "RS 88 · 손절 9,000"}]
    for h in r.get("holdings", []):
        if h.get("facts"):
            h["facts"]["gap250"] = abs(h["facts"]["gap250"]) * 3
    r = variant("마감_횡보", pm)
    r["regime"].update(state="횡보·전환", mass_today=False)
    r = variant("마감_빈날", pm)
    r.update(holdings=[], watch=[], hold_groups=[], themes={}, money_map={}, observe=[], macro={}, us_close={}, ref=[], issues_all=[])
    r = variant("마감_국내없음", pm)
    r.update(regime=None, candidates=[], holdings=[], watch=[], observe=[])
    r["srcs"]["2_kr_market"] = None
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    bad = 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(td)
        out.mkdir(parents=True, exist_ok=True)

        def one(item: tuple[str, dict]) -> tuple[int, str]:
            name, r = item
            f = out / f"{name}.html"
            f.write_text(board.render_board(r, "00:00"), encoding="utf-8")
            card = board.make_card(r, out / f"{name}_카드.png")
            ok = bool(card) and not card["overflow"]
            n, msg = int(not ok), f"{name}: 카드 {'정상' if ok else '넘침 또는 실패 ' + str(card)}"
            if SKILL.exists():
                p = subprocess.run([sys.executable, "-X", "utf8", "-I", str(SKILL), str(f), "--for", "phone"], capture_output=True, text=True, encoding="utf-8")
                n += p.returncode != 0
                msg += "\n   " + (p.stdout or p.stderr).strip().replace("\n", "\n   ")
            return n, msg
        with ThreadPoolExecutor(3) as pool:            # 경우마다 따로 떨어진 일이라 셋씩 함께
            for n, msg in pool.map(one, cases().items()):
                bad += n
                print(msg, flush=True)
    print("모두 정상" if not bad else f"{bad}곳 확인 필요")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
