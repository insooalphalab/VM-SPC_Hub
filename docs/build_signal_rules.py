"""신호 아키텍처 화면을 만든다 — python -X utf8 docs/build_signal_rules.py

규칙 = signal_rules_data.py, 흐름도 · 절차 · 쉬운 설명 = signal_hub_data.py, 과거 사례 · 맞은 비율 = signal_rules_cases.json, 모양 = signal_rules_template.html.
결과 = 신호_아키텍처.html(사람이 보는 화면) + 신호규칙_목록.md(넘겨받는 사람용). 둘 다 직접 고치지 않는다.
규칙이 가리키는 코드 줄이 없어졌으면 멈춘다 — 코드가 바뀌었는데 설명만 남는 것을 막는다.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

import signal_hub_data as H
from signal_rules_data import AREAS, CORE, HUB, RULES

HERE = Path(__file__).resolve().parent
HUB_DIR, CORE_DIR = HERE.parent, HERE.parents[1] / "VM-SPC_Core"
OUT, OUT_MD = HERE / "신호_아키텍처.html", HERE / "신호규칙_목록.md"
LABEL = {"r20": "20일 동안 오른 값", "r5": "5일 동안 오른 값", "ind20": "개인이 20일 동안", "ins20": "기관이 20일 동안", "mom": "1년 동안 오른 값", "size": "하루 거래대금",
         "hi52": "1년 최고가와 비교", "on20": "밤에 오른 값, 20일 합", "d120": "120일 평균과 비교", "dry": "5일 거래량 ÷ 60일", "clv20": "하루 범위 안의 종가 자리", "sue": "최근 실적",
         "dlo": "1년 최저가를 찍은 날", "skew": "드물게 크게 튄 정도", "trend": "추세 강도", "pstreak": "연기금이 이어서 산 날"}


def fact(x: dict) -> tuple[str, str]:
    """측정값 하나 → (이름, 쉬운 말). 순위는 같은 날 모든 종목을 100개로 줄여 센 자리."""
    k, v, rank = x["k"], x["v"], x["rank"]
    if k in ("ind20", "ins20"):
        n = float(v.rstrip("%")) / 100
        v = f"하루 거래대금의 {abs(n):.1f}배를 {'샀습니다' if n > 0 else '팔았습니다'}"
    if rank is None:
        return LABEL[k], v
    near = {"dlo": ("오래된", "최근인"), "sue": ("좋은", "나쁜")}.get(k, ("높은", "낮은"))
    place = f"위에서 {max(1, 100 - rank)}번째로 {near[0]}" if rank > 50 else f"{max(1, rank)}번째로 {near[1]}"
    if k in ("ind20", "ins20"):
        place = f"100개 중 {max(1, 100 - rank)}번째로 많이 산" if rank > 50 else f"100개 중 {max(1, rank)}번째로 많이 판"
        return LABEL[k], f"{v}. {place} 종목입니다"
    place = place.replace("위에서 ", "")
    return LABEL[k], (f"{v}. " if v else "") + f"100개 중 {place} 종목입니다"


def case(name: str, c: dict, hit: bool, buy: bool) -> dict:
    head = [("종목", f"{c['name']} ({c['code']})")]
    if name in ("breakout", "mass"):
        what = "30일 천장을 처음 넘은 다음 날 샀습니다" if name == "breakout" else "대량 복귀일 다음 날 샀습니다"
        how = {"손절": "손절선에 닿았습니다", "20일 만기": "20일이 지나 팔았습니다"}.get(c["exit"], "규칙대로 팔았습니다")
        return {"facts": head + [("산 날", c["date"]), ("산 이유", what), ("손절선까지", f"{c['stop']}%"), ("가진 날", f"{c['hold']}일")], "end": f"{how}. 비용을 빼고 {c['ret']:+.1f}%입니다."}
    better = c["ret"] > c["avg"]
    end = f"{c['H']}일 뒤 {c['ret']:+.1f}%입니다. 같은 때 평균은 {c['avg']:+.1f}%입니다. 평균보다 {'나았습니다' if better else '뒤처졌습니다'}."
    assert better == (hit == buy), (name, c)
    return {"facts": head + [("고른 날", c["date"]), ("그날의 시장", "횡보장" if c["reg"].startswith("횡보") else c["reg"])] + [fact(x) for x in c["facts"]], "end": end}


def find_line(code: tuple) -> tuple[str, int]:
    repo, file, text = code
    p = (HUB_DIR if repo == HUB else CORE_DIR) / file
    if not p.exists():
        return f"{repo}/{file}", 0
    return f"{repo}/{file}", next((n for n, s in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if text in s), 0)


def to_md(rows: list[dict]) -> str:
    out = ["# 신호 규칙 목록", "", f"규칙 {len(rows)}개. **이 파일은 직접 고치지 않습니다.** `docs/signal_rules_data.py`를 고치고 `python -X utf8 docs/build_signal_rules.py`를 실행합니다.",
           "읽는 순서, 고치는 법, 남은 문제는 `신호규칙.md`에 있습니다. 쉬운 설명과 과거의 예는 `신호_아키텍처.html`에 있습니다.", "",
           "- 번호는 설명 화면의 번호와 같습니다.", "- `찾는 글`: 그 파일에서 이 글을 찾으면 규칙이 있는 줄이 나옵니다.", ""]
    for a in AREAS:
        mine = [(i, r) for i, r in enumerate(rows, 1) if r["a"] == a["id"]]
        out += [f"## {a['name']} ({len(mine)}개)", ""]
        for i, r in mine:
            h = r.get("heads") or ("앞 기간", "최근 기간")
            s = f"- **{i}. {r['t']}** [{r['st']} / {r['grade']}] {' '.join(r['do'])}"
            s += " **조심:** " + " ".join(r["no"]) if r.get("no") else ""
            s += "".join(f" **{n[0]}:** {h[0]} {n[1]}, {h[1]} {n[2]}." for n in r.get("num") or [])
            s += f" 기록: {r['ref']}."
            out.append(s + (f" 파일: `{r['code'][0]}/{r['code'][1]}` 찾는 글: `{r['code'][2]}`" if r.get("code") else ""))
        out.append("")
    return "\n".join(out)


def hub(rows: list[dict], nv: int) -> dict:
    """흐름도 · 절차 · 쉬운 설명 — 글 속 {nv}를 채우고, 상자가 가리키는 규칙 제목을 번호로 바꾼다."""
    nodes = {}
    for k, (tag, title, what, files, io, warn, rel) in H.NODES.items():
        ids = []
        for x in rel:
            hit = [i for i, r in enumerate(rows) if r["a"] == x or r["t"].startswith(x)]
            assert hit, f"{k}: 규칙을 못 찾음 — {x}"
            ids += hit
        nodes[k] = {"tag": tag, "title": title, "what": what, "files": files, "io": io, "warn": warn, "rules": ids}
    for v in H.VIEWS:
        ids = {b[0] for b in v["boxes"]}
        assert all(a in ids and b in ids for a, b, _ in v["edges"]) and ids <= set(nodes) and v["start"] in ids, v["id"]
    d = {"nodes": nodes, "views": H.VIEWS, "eli": H.ELI, "steps": H.STEPS, "schedule": H.SCHEDULE, "verify": H.VERIFY, "state": H.STATE,
         "principles": H.PRINCIPLES, "commands": H.COMMANDS, "files": H.FILES}
    for f, _ in H.FILES:
        assert (HUB_DIR / f).exists(), f
    return json.loads(json.dumps(d, ensure_ascii=False).replace("{nv}", str(nv)))


def main() -> int:
    cases, rows, bad = json.loads((HERE / "signal_rules_cases.json").read_text(encoding="utf-8")), [], []
    for i, r in enumerate(RULES):
        x = {k: r[k] for k in ("a", "st", "t", "why", "do", "no", "num", "heads", "reg", "ref", "grade") if k in r}
        if r.get("code"):
            path, line = find_line(r["code"])
            x["code"] = path
            if not line:
                bad.append(f"{i + 1} 코드에서 못 찾음: {path} | {r['code'][2]}")
        if r.get("case"):
            c, buy = cases[r["case"]], r["a"] == "buy"
            x["hit"] = [c["hit_rec"], c["base"]] if c.get("base") else None
            x["cases"] = [case(r["case"], c["case"][k], k == "hit", buy) for k in ("hit", "miss")]
        rows.append(x)
    if bad:
        raise SystemExit("규칙이 가리키는 코드를 다시 볼 곳:\n" + "\n".join(bad))
    with (CORE_DIR / "docs" / "검증" / "목록.csv").open(encoding="utf-8-sig") as f:
        nv = sum(1 for _ in csv.reader(f)) - 1
    data = json.dumps({"areas": AREAS, "rules": rows, "nv": nv, "day": f"{date.today():%Y-%m-%d}", "hub": hub(rows, nv)}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (HERE / "signal_rules_template.html").read_text(encoding="utf-8")
    assert html.count("/*DATA*/null") == 1
    OUT.write_text(html.replace("/*DATA*/null", data), encoding="utf-8", newline="\n")
    OUT_MD.write_text(to_md(RULES), encoding="utf-8", newline="\n")
    print(f"규칙 {len(rows)}개 · 흐름도 {len(H.VIEWS)}장 → {OUT.name} ({OUT.stat().st_size // 1024}KB) · {OUT_MD.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
