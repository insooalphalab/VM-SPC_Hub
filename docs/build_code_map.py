"""코드 지도(docs/코드지도.html)를 만든다 — VM-Hub와 이어진 저장소 5개의 코드가 무슨 일을 하고 어떻게 이어지는지.

  python -X utf8 docs/build_code_map.py

- 읽기만 한다. 다른 저장소(VM-SPC_Core · VM-SPC_Global · KIS_auto · Golden)는 옆 폴더에 있으면 읽고 없으면 건너뛴다.
- git에 올라간 .py · .ps1 · .vbs만 본다(데이터 · 비밀 파일은 열지 않음). 역할 설명은 코드 첫 줄(docstring)에서 가져온다.
- 화면 틀(code_map_template.html)은 prompt_studio · T_aca의 코드 지도와 같다. "꼬인 곳" 탭만 더했다.
- 계산하는 것: import · 실행(예약 스크립트 → 파이썬) · 저장소를 넘는 결과 파일 · 예약 작업에서 닿는지 · 복사본이 갈라진 정도.
"""
from __future__ import annotations

import ast
import difflib
import json
import re
import subprocess
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
OUT = HERE / "코드지도.html"
PROJECTS = ["VM-Hub", "VM-SPC_Core", "VM-SPC_Global", "KIS_auto", "Golden"]
ROLES = ["1_core", "2_kr_market", "3_us_market", "4_macro", "5_news"]
ENTRY = {   # 작업 스케줄러에 켜져 있는 것(CLAUDE.md "매일 예약" 표)
    "VM-SPC_Global/scripts/run_daily_pipeline_hidden.vbs": "07:00", "VM-Hub/scripts/hub_am_hidden.vbs": "07:15",
    "VM-Hub/scripts/hub_pm_hidden.vbs": "16:00", "VM-SPC_Core/scripts/run_daily_pipeline_hidden.vbs": "16:30",
    "VM-Hub/scripts/hub_month_hidden.vbs": "18:30"}

# (id = 화면 색, 이름, 설명, 자리, 앞부분 경로들) — 위에서부터 먼저 맞는 것
GROUPS = [   # 자리: calc = 윗줄(받아서 계산), hub = 아랫줄(정리해서 보내기), band = 평소엔 접어 둠
    ("run", "예약 실행", "작업 스케줄러 → vbs → ps1 → 파이썬", "calc", ["VM-Hub/scripts/", "VM-SPC_Core/scripts/", "VM-SPC_Global/scripts/"]),
    ("screen", "Global", "미국 ETF 수집 · 예측", "calc", ["VM-SPC_Global/"]),
    ("eval", "Core 공용", "KIS · 설정 · 신호 계산", "calc", ["VM-SPC_Core/core/"]),
    ("pub", "Core 수집", "수급 · 공매도 · 공시 · 리포트", "calc", ["VM-SPC_Core/stock_track/", "VM-SPC_Core/dart_events/", "VM-SPC_Core/reports/"]),
    ("asset", "Core 예측", "ETF 예측 · 짝 분석 · 재검증", "calc", ["VM-SPC_Core/vm_predict/", "VM-SPC_Core/vm_spc/", "VM-SPC_Core/pair_spc/", "VM-SPC_Core/etf_rank/"]),
    ("deck", "Core 화면 · 후보", "후보 · 보유 · 박스권 페이지", "calc", ["VM-SPC_Core/scenario/"]),
    ("store", "저장소를 넘는 파일", "두 저장소 이상이 이름을 쓰는 결과 파일", "hub", []),
    ("llm", "허브 공용", "KIS 접속 · 비밀 · 위치", "hub", ["VM-Hub/common/"]),
    ("read", "허브 2 국내", "테마 · 수급 · 대금 지도", "hub", ["VM-Hub/2_kr_market/"]),
    ("graph", "허브 3 해외", "미국 결과 내보내기", "hub", ["VM-Hub/3_us_market/"]),
    ("build", "허브 4 매크로", "금리 · 신용 · 체크리스트", "hub", ["VM-Hub/4_macro/"]),
    ("collect", "허브 5 뉴스", "텔레그램 원문 수집 · 정리", "hub", ["VM-Hub/5_news/"]),
    ("rec", "허브 1 코어", "리포트 만들기 · 전송", "hub", ["VM-Hub/1_core/"]),
    ("ste", "시험", "고친 뒤 돌리는 시험(code-check run)", "band", ["VM-Hub/tests/", "VM-SPC_Core/tests/", "VM-SPC_Global/tests/"]),
    ("test", "검증 스크립트 (Core research/)", "9.x 백테스트. 한 번 돌리고 기록으로 남긴 코드", "band", ["VM-SPC_Core/research/"]),
    ("legacy", "멈춘 원본 (KIS_auto · Golden)", "예약이 꺼져 있고 복사 원본으로만 남은 코드", "band", ["KIS_auto/", "Golden/"]),
    ("misc", "기타", "지도 · 도구", "band", [""]),
]
AREAS = [
    ("a_run", "예약 실행", "매일 다섯 번 자동으로 도는 시작점", ["VM-Hub/scripts", "VM-SPC_Core/scripts", "VM-SPC_Global/scripts"], "VM-Hub/scripts/hub_pm.ps1"),
    ("a_rep", "허브 1 코어 — 리포트", "네 역할의 정리본을 모아 텔레그램 리포트를 만들어 보낸다", ["VM-Hub/1_core"], "VM-Hub/1_core/build_report.py"),
    ("a_kr", "허브 2 국내", "Core 결과를 읽어 테마 · 수급 · 대금 지도로 정리한다", ["VM-Hub/2_kr_market"], "VM-Hub/2_kr_market/export_exchange.py"),
    ("a_us", "허브 3 해외", "Global 결과를 읽어 정리한다", ["VM-Hub/3_us_market"], "VM-Hub/3_us_market/export_exchange.py"),
    ("a_mac", "허브 4 매크로", "금리 · 환율 · 신용을 모아 체크리스트를 만든다", ["VM-Hub/4_macro"], "VM-Hub/4_macro/export_exchange.py"),
    ("a_news", "허브 5 뉴스", "텔레그램 원문을 모으고 추린다", ["VM-Hub/5_news"], "VM-Hub/5_news/reports/run.py"),
    ("a_base", "허브 공용 · 시험", "역할들이 같이 쓰는 KIS 접속 · 비밀 읽기와, 고친 뒤 돌리는 시험", ["VM-Hub/common", "VM-Hub/tests", "VM-SPC_Core/tests", "VM-SPC_Global/tests"], "VM-Hub/common/v2_config.py"),
    ("a_core", "VM-SPC_Core — 매일 쓰는 코드", "국내 일봉 · 수급 수집, 후보와 보유 판단, ETF 예측", ["VM-SPC_Core/core", "VM-SPC_Core/scenario", "VM-SPC_Core/stock_track", "VM-SPC_Core/dart_events", "VM-SPC_Core/reports", "VM-SPC_Core/vm_predict", "VM-SPC_Core/vm_spc", "VM-SPC_Core/pair_spc", "VM-SPC_Core/etf_rank"], "VM-SPC_Core/scenario/screen.py"),
    ("a_glob", "VM-SPC_Global", "미국 ETF 일봉 수집과 예측", ["VM-SPC_Global"], "VM-SPC_Global/vm_predict/v2_run.py"),
    ("a_res", "검증 스크립트", "9.x 검증의 백테스트 코드(Core research/)", ["VM-SPC_Core/research"], "VM-SPC_Core/research/track_stock_combo.py"),
    ("a_old", "멈춘 원본", "예약이 꺼진 옛 프로젝트. 복사 원본으로만 쓴다", ["KIS_auto", "Golden"], ""),
    ("a_data", "저장소를 넘는 파일", "한 저장소가 만들고 다른 저장소가 읽는 결과", ["data:"], ""),
]
FLOW = [
    ("07:00 미국 일일 업데이트 (Global)", "미국 ETF 일봉을 받고 예측을 다시 계산한다. 텔레그램은 보내지 않는다.", "VM-SPC_Global/scripts/run_daily_pipeline.ps1"),
    ("07:15 아침 리포트 (허브)", "텔레그램 뉴스를 모으고 해외 · 매크로 정리본을 만든 뒤 08:00에 보낸다.", "VM-Hub/scripts/hub_am.ps1"),
    ("16:00 마감 리포트 (허브)", "Core 스크립트로 일봉 · 후보 · 보유를 먼저 계산하고, 국내 · 뉴스 정리본을 만들어 16:30에 보낸다.", "VM-Hub/scripts/hub_pm.ps1"),
    ("16:30 국내 일일 업데이트 (Core)", "허브가 받아 둔 일봉으로 ETF 예측 · 공시 · 화면을 갱신하고 구글 드라이브에 복사한다.", "VM-SPC_Core/scripts/run_daily_pipeline.ps1"),
    ("18:30 월말 실전 기록 (허브)", "매일은 지난 기록의 결과만 채우고, 그달 마지막 거래일에만 새 기록을 남긴다.", "VM-Hub/scripts/hub_month.ps1"),
]


def tracked(proj: str) -> list[str]:
    r = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(BASE / proj), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True)
    return sorted(f for f in r.stdout.decode("utf-8", "replace").split("\0")
                  if f.endswith((".py", ".ps1", ".vbs")) and not f.startswith(("Claude outputs/", ".claude/")) and (BASE / proj / f).exists())


def unit(rel: str) -> str:
    """import의 기준 폴더: 허브는 역할 폴더, 나머지는 저장소 맨 위."""
    p = rel.split("/")
    return "/".join(p[:2]) if p[0] == "VM-Hub" and p[1] in ROLES else p[0]


def resolver(files: set[str]):
    by_unit = defaultdict(lambda: defaultdict(list))
    for f in files:
        if f.endswith(".py"):
            by_unit[unit(f)][Path(f).stem].append(f)

    def find(mod: str, here: str) -> str | None:
        u, d, tail = unit(here), here.rsplit("/", 1)[0], mod.replace(".", "/")
        for base in (d, u, f"{u}/core") + (("VM-Hub/common",) if u.startswith("VM-Hub") else ()):
            for c in (f"{base}/{tail}.py", f"{base}/{tail}/__init__.py"):
                if c in files:
                    return c
        if "." not in mod:
            hit = [f for f in by_unit[u].get(mod, []) if "/research/" not in f]
            if len(hit) == 1:
                return hit[0]
            if not hit and u.startswith("VM-Hub/"):     # 허브 역할끼리(1_core → 2_kr_market)
                hit = [f for r in ROLES for f in by_unit[f"VM-Hub/{r}"].get(mod, [])]
                return hit[0] if len(hit) == 1 else None
        return None
    return find


def scan() -> tuple[dict, dict]:
    paths = {f"{p}/{f}" for p in PROJECTS if (BASE / p / ".git").exists() for f in tracked(p)}
    find, nodes, names, facts = resolver(paths), {}, defaultdict(dict), {"funcs": [], "syntax": []}
    for rel in sorted(paths):
        raw = (BASE / rel).read_bytes()
        src = raw.decode("utf-8-sig", "replace")
        n = {"id": rel, "kind": "py" if rel.endswith(".py") else "ps", "lines": src.count("\n") + 1, "doc": "", "imports": [], "links": [], "main": False, "src": src}
        nodes[rel] = n
        if not rel.endswith(".py"):
            code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith(("#", "'")))
            n["doc"] = "\n".join(l.lstrip("#' ").strip() for l in src.splitlines() if l.startswith(("#", "'")))[:600]
            here = rel.rsplit("/", 1)[0]
            root = rel.split("/")[0]
            for line in code.splitlines():
                for m in re.finditer(r"[\w가-힣]+\.ps1", line) if rel.endswith(".vbs") else ():
                    t = f"{here}/{m.group()}"
                    if t in paths:
                        n["links"].append({"to": t, "how": "실행"})
                for m in re.finditer(r'"([\w가-힣\\/]+\.py)"', line):
                    s = m.group(1).replace("\\", "/")
                    role = re.search(r'\$hub "(\w+)"', line)
                    w = [f"VM-Hub/{role.group(1)}/{s}"] if role else ([f"VM-SPC_Core/{s}"] if "$core " in line else []) + [f"{root}/{s}"]
                    t = next((x for x in w if x in paths), None)
                    if t:
                        n["links"].append({"to": t, "how": "실행"})
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            facts["syntax"].append(f"{rel}:{e.lineno}")
            continue
        n["doc"] = (ast.get_docstring(tree) or "").strip()[:600]
        n["main"] = "__main__" in src
        imps, docs = set(), set()
        for x in ast.walk(tree):
            if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and x.body and isinstance(x.body[0], ast.Expr):
                docs.add(id(getattr(x.body[0], "value", None)))
            if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                facts["funcs"].append((x.end_lineno - x.lineno + 1, rel, x.name, x.lineno))
            if isinstance(x, ast.Import):
                mods = [a.name for a in x.names]
            elif isinstance(x, ast.ImportFrom) and x.module and not x.level:
                mods = [x.module] + [f"{x.module}.{a.name}" for a in x.names]
            elif isinstance(x, ast.ImportFrom) and x.level:
                mods = [f"{x.module}" if x.module else a.name for a in x.names]
            else:
                continue
            for m in mods:
                t = find(m, rel)
                if t and t != rel:
                    imps.add(t)
        n["imports"] = sorted(imps)
        for x in ast.walk(tree):
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in docs:
                for m in re.findall(r"[\w가-힣\-]+\.(?:json|jsonl|csv|txt|html|sqlite|db)\b", x.value):
                    names[m].setdefault(rel, None)
                m = re.fullmatch(r"[\w가-힣\\/]+\.py", x.value)
                if m:
                    s = x.value.replace("\\", "/")
                    t = next((c for c in (f"{unit(rel)}/{s}", f"{rel.rsplit('/', 1)[0]}/{s}") if c in paths and c != rel), None)
                    if t:
                        n["links"].append({"to": t, "how": "실행"})
    # 저장소를 넘는 파일: 이름을 쓰는 곳이 두 저장소 이상이고, 읽는 쪽이 옆 저장소 폴더 이름을 함께 적은 것
    skip = {"index.html", "requirements.txt", "summary.json", "latest.json", "config.json", "example.json", "last_notified_date.txt"}
    for name, users in names.items():
        live = [u for u in users if "/research/" not in u and not u.startswith(("KIS_auto", "Golden"))]
        projs = {u.split("/")[0] for u in live}
        cross = [u for u in live if any(p != u.split("/")[0] and p in projs and re.search(r"[\"']" + p + r"[\"'\/]", nodes[u]["src"]) for p in PROJECTS[:3])]
        if len(projs) < 2 or not cross or name in skip or name.startswith("_"):
            continue
        did = "data:" + name
        nodes[did] = {"id": did, "kind": "data", "lines": 0, "doc": "", "imports": [], "links": [], "main": False, "src": ""}
        for u in live:
            w = re.search(r"(write_text|dump|to_csv|\"w\"|'w'|write_bytes)[^\n]*" + re.escape(name) + r"|" + re.escape(name) + r"[^\n]*(write_text|dump|to_csv|\"w\")", nodes[u]["src"])
            nodes[u]["links"].append({"to": did, "how": "만듦" if w else "이름을 씀"})
    return nodes, facts


def reach(nodes: dict, starts: list[str]) -> set[str]:
    seen, todo = set(), [s for s in starts if s in nodes]
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        todo += [t for t in nodes[k]["imports"] + [l["to"] for l in nodes[k]["links"]] if t in nodes]
    return seen


def copies(nodes: dict) -> list[dict]:
    """이름이 같은 .py가 여러 곳에 있으면 처음 것(Core 우선)부터 보며 가장 닮은 것과 비교. 내용이 40% 넘게 같을 때만 복사본으로 본다."""
    by = defaultdict(list)
    for k, n in nodes.items():
        if n["kind"] == "py" and not k.endswith("__init__.py") and "/tests/" not in k:
            by[Path(k).name].append(k)
    rows = []
    for name, ks in by.items():
        if len(ks) < 2:
            continue
        ks.sort(key=lambda k: (not k.startswith("VM-SPC_Core"), not k.startswith("KIS_auto"), k))
        text = {k: [l.rstrip() for l in nodes[k]["src"].splitlines()] for k in ks}
        for i, k in enumerate(ks[1:], 1):
            r, a = max(((difflib.SequenceMatcher(None, text[x], text[k], autojunk=False).ratio(), x) for x in ks[:i]), key=lambda t: t[0])   # 앞의 것들 중 가장 닮은 것이 원본
            if r > (.7 if a.split("/")[0] == k.split("/")[0] and not a.startswith("VM-Hub") else .4):   # 같은 저장소 안에서는 이름만 같은 경우가 많음
                d = sum(1 for l in difflib.unified_diff(text[a], text[k], lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---"))
                pa, pb = a.split("/", 1), k.split("/", 1)
                kind = "twin" if {pa[0], pb[0]} == {"VM-SPC_Core", "VM-SPC_Global"} and pa[1] == pb[1] else "old" if a.startswith(("KIS_auto", "Golden")) or k.startswith(("KIS_auto", "Golden")) else "copy"
                rows.append({"name": name, "a": a, "b": k, "same": round(r * 100, 1), "diff": d, "kind": kind})
    return sorted(rows, key=lambda r: (r["diff"] == 0, -r["diff"]))


def cycles(nodes: dict) -> list[list[str]]:
    out, seen = [], set()
    for a in nodes:
        for b in nodes[a]["imports"]:
            if a in nodes.get(b, {"imports": []})["imports"] and (b, a) not in seen:
                seen.add((a, b))
                out.append([a, b])
    return out


def build() -> dict:
    nodes, facts = scan()
    when = defaultdict(list)
    for s, t in ENTRY.items():
        for k in reach(nodes, [s]):
            when[k].append(t)
    pairs = copies(nodes)
    twin = {c["b"]: c["a"] for c in pairs if c["kind"] == "twin" and not c["diff"]}      # 미국 쪽이 국내 쪽과 똑같은 파일 — 관계도에서 접는다
    used = {t for n in nodes.values() for t in n["imports"] + [l["to"] for l in n["links"]]}
    out = []
    for k, n in nodes.items():
        g = "store" if n["kind"] == "data" else next(x[0] for x in GROUPS if any(k.startswith(p) for p in x[4]))
        area = "a_data" if n["kind"] == "data" else next((a[0] for a in AREAS if any(k.startswith(d + "/") for d in a[3])), "a_run")
        if n["kind"] == "data":
            st = "data"
        elif when.get(k):
            st = "auto"
        elif g in ("test", "legacy"):
            st = "arch"
        elif k.endswith("__init__.py"):
            st = "hand"
        else:
            st = "hand" if n["main"] or k in used or n["kind"] == "ps" else "idle"
        first = n["doc"].split("\n")[0].strip() or ("두 저장소 이상이 쓰는 파일" if n["kind"] == "data" else "(설명 없음)")
        name = k[5:] if n["kind"] == "data" else Path(k).name
        if name in ("__init__.py", "export_exchange.py", "run.py", "collect.py", "run_daily_pipeline.ps1", "run_daily_pipeline_hidden.vbs"):
            name = "/".join(Path(k).parts[-2:]) if "scripts/" not in k else Path(k).parts[0].replace("VM-SPC_", "") + "/" + name
        out.append({"id": k, "kind": n["kind"], "lines": n["lines"], "doc": n["doc"], "imports": n["imports"], "name": name,
                    "links": [dict(t) for t in {tuple(sorted(l.items())) for l in n["links"]}], "folder": "공유 파일" if n["kind"] == "data" else str(Path(k).parent.as_posix()),
                    "group": g, "area": area, "role": first[:160], "cmd": "", "state": st, "when": sorted(set(when.get(k, []))), "twin": twin.get(k, "")})
    flow = []
    for title, text, ps in FLOW:
        ids = [ps]
        for m in re.finditer(r'"([\w가-힣\\/]+\.py)"', nodes[ps]["src"]) if ps in nodes else ():
            s = m.group(1).replace("\\", "/")
            t = next((l["to"] for l in nodes[ps]["links"] if l["to"].endswith("/" + s) and l["to"] not in ids), None)
            if t:
                ids.append(t)
        flow.append({"title": title, "text": text, "ids": ids, "cmd": ""})
    cross = defaultdict(int)
    for n in out:
        for t in n["imports"] + [l["to"] for l in n["links"] if not l["to"].startswith("data:")]:
            a, b = n["id"].split("/")[0], t.split("/")[0]
            if a != b:
                cross[f"{a} → {b}"] += 1
    tang = {"copies": pairs, "cycles": cycles(nodes), "idle": [n["id"] for n in out if n["state"] == "idle"],
            "hand": [n["id"] for n in out if n["state"] == "hand" and n["kind"] == "py" and not n["id"].endswith("__init__.py")],
            "long": [{"id": n["id"], "lines": n["lines"]} for n in sorted(out, key=lambda n: -n["lines"]) if n["lines"] >= 600 and n["group"] not in ("test", "legacy")],
            "funcs": [{"n": a, "id": b, "name": c, "line": d} for a, b, c, d in sorted(facts["funcs"], reverse=True) if "/research/" not in b and not b.startswith(("KIS_auto", "Golden")) and a >= 150],
            "syntax": facts["syntax"], "cross": dict(cross)}
    payload = {"today": date.today().isoformat(), "groups": [{"id": a, "label": b, "desc": c, "place": d} for a, b, c, d, _ in GROUPS], "nodes": out, "flow": flow,
               "areas": [{"id": a, "label": b, "desc": c, "dirs": d, "first": e} for a, b, c, d, e in AREAS], "tangle": tang}
    html = (HERE / "code_map_template.html").read_text(encoding="utf-8")
    OUT.write_text(html.replace("/*__DATA__*/null", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    return payload


if __name__ == "__main__":
    p = build()
    code = [n for n in p["nodes"] if n["kind"] != "data"]
    cnt = defaultdict(lambda: [0, 0])
    for n in code:
        cnt[n["state"]][0] += 1
        cnt[n["state"]][1] += n["lines"]
    print(f"{OUT.name}: 코드 {len(code)}개 · {sum(n['lines'] for n in code):,}줄 · 예약에서 닿음 {cnt['auto']} · 손으로 {cnt['hand']} · 보관 {cnt['arch']} · 부르는 곳 없음 {cnt['idle']}")
    t = p["tangle"]
    kc = {k: [c for c in t["copies"] if c["kind"] == k] for k in ("copy", "twin", "old")}
    print(f"복사본 {len(kc['copy'])}쌍 · 국내 · 미국 짝 {len(kc['twin'])}쌍(다른 곳 있음 {sum(1 for c in kc['twin'] if c['diff'])}) · 멈춘 원본과 {len(kc['old'])}쌍 · 서로 물린 import {len(t['cycles'])} · 600줄 넘는 파일 {len(t['long'])} · 150줄 넘는 함수 {len(t['funcs'])} · 문법 오류 {len(t['syntax'])}")
