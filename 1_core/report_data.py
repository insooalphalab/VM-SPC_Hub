"""리포트 자료 — exchange 정리본(2 국내 · 3 해외 · 4 매크로 · 5 뉴스)을 읽어 리포트 하나에 쓸 값 묶음 r(dict)을 만든다. 문장 · 화면은 만들지 않는다."""
from __future__ import annotations

import html
import json
from datetime import date as _date, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXCHANGE = ROOT.parent / "exchange"
RESULTS = ROOT / "results"
KST = timezone(timedelta(hours=9))
ROLES = ("2_kr_market", "3_us_market", "4_macro", "5_news")
ROLE_NAME = {"2_kr_market": "국내 시장", "3_us_market": "해외 시장", "4_macro": "매크로", "5_news": "뉴스"}


# ── 정리본 읽기 ──────────────────────────────────────────────────────────

def _dates(role: str) -> list[str]:
    d = EXCHANGE / role
    if not d.exists():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_dir() and len(p.name) == 10 and p.name[4] == "-")


def _summary_file(folder: Path, slot: str) -> Path | None:
    for name in (f"summary_{slot}.json", "summary_pm.json", "summary_am.json", "summary.json"):
        if (folder / name).exists():
            return folder / name
    return None


def _next_day(d: str) -> str:
    return (_date.fromisoformat(d) + timedelta(days=1)).isoformat()


def role_cutoff(role: str, target: str, slot: str, send: str | None = None) -> tuple[str, bool]:
    """역할별로 쓸 수 있는 가장 늦은 날짜(포함 여부)를 돌려준다.

    pm(국내 마감, 기준일 D = 한국 거래일): 국내 · 뉴스 · 매크로는 D 이하, 해외는 D 미만
      (D 날짜 미국 마감은 D 밤에 끝남).
    am(글로벌 아침, 기준일 D = 미국 현지 거래일): 해외는 D 이하, 국내는 D 이하(어제 국내 마감),
      뉴스 · 매크로는 리포트를 보내는 한국 날짜(send — 평소 D 다음 날, 주말판은 월요일) 이하.
    """
    if slot == "pm":
        return target, role != "3_us_market"
    if role in ("5_news", "4_macro"):
        return send or _next_day(target), True
    return target, True


def load_role(role: str, target: str, slot: str, send: str | None = None) -> dict | None:
    """기준일에 맞는 정리본을 고른다(role_cutoff 이하 가장 최근 날짜).
    맞는 날짜가 없으면 latest.json을 쓰되 `late`(기준일보다 늦은 자료) 표시를 붙인다.
    """
    ds = _dates(role)
    if not ds:
        return None
    cut, incl = role_cutoff(role, target, slot, send)
    ok = [d for d in ds if (d <= cut if incl else d < cut)]
    late = False
    if ok:
        pick = ok[-1]
    else:
        lj = EXCHANGE / role / "latest.json"
        pick = json.loads(lj.read_text(encoding="utf-8"))["date"] if lj.exists() else ds[-1]
        late = True
    f = _summary_file(EXCHANGE / role / pick, slot)
    if f is None:
        return None
    s = json.loads(f.read_text(encoding="utf-8"))
    s["_file"] = f
    s["_late"] = late
    s["_items"] = {it["key"]: it for it in s.get("items", [])}
    return s


def _side(s: dict, name: str):
    p = s["_file"].parent / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ── 문구 만들기 ──────────────────────────────────────────────────────────

def _r(t: str) -> str:
    return (t or "").replace("~", "–")      # 범위는 "–"로(공통 지침)


def _md(d: str) -> str:
    return d[5:].replace("-", "/") if d and len(d) >= 10 else d


TITLE = {"pm": "국내 마감 리포트", "am": "글로벌 아침 리포트"}

ETF_MIN_HIT = 0.60   # VM-SPC Core 텔레그램 요약과 같은 문턱 — 이 이상이면서 평소 비율보다 높을 때만 한 줄


def data_warning(r: dict) -> str:
    """맨 위 ⚠ 한 줄(없으면 "") — 예약 스크립트가 넘긴 실패 단계 + 기준일과 다른 정리본(2026-10-11: 실패해도 정상처럼 나가지 않게)."""
    W = []
    exp = ({"2_kr_market": r["date"], "5_news": r["date"]} if r["slot"] == "pm"
           else {"3_us_market": r["date"], "2_kr_market": None})
    for role, want in exp.items():
        s = r["srcs"].get(role)
        if s is None:
            W.append(f"{ROLE_NAME[role]} 정리본 없음")
        elif want and s["date"] != want:
            W.append(f"{ROLE_NAME[role]} {_md(s['date'])} 기준")
    t = r.get("themes") or {}
    if r.get("regime") is not None and not t.get("groups"):
        W.append("테마 표 없음")
    if r["slot"] == "pm":                      # 정리본이 적어 둔 문제(멈춘 일봉 등)와 채점이 멈춘 신호도 드러낸다(2026-12-25)
        W += ((r["srcs"].get("2_kr_market") or {}).get("problems") or [])[:3]
        W += [f"실전 채점 멈춤({k})" for k in r.get("stuck") or []]
    msg = []
    if r.get("warn"):
        msg.append(f"오늘 실패: {r['warn']}")
    if W:
        msg.append(" · ".join(W))
    return ("⚠ " + " — ".join(msg) + " (일부 내용이 전날 기준일 수 있음)") if msg else ""


def _asset_mix(target: str) -> dict:
    """4등분 · 코스피 보유 비교(4_macro asset_mix.json). 그날 계산한 값이 아니면 싣지 않는다."""
    f = EXCHANGE / "4_macro" / "asset_mix.json"
    m = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return m if m.get("date") == target else {}


def build(target: str, slot: str, weekend: bool = False, send: str | None = None) -> dict:
    """weekend = 월요일 주말 정리판 — send(발송일, 기본 오늘)까지의 뉴스 · 매크로를 읽는다."""
    send = send or (_date.today().isoformat() if weekend else (_next_day(target) if slot == "am" else target))
    kr = load_role("2_kr_market", target, slot)
    us = load_role("3_us_market", target, slot)
    mc = load_role("4_macro", target, slot, send)
    nw = load_role("5_news", target, slot, send)
    srcs = {"2_kr_market": kr, "3_us_market": us, "4_macro": mc, "5_news": nw}

    out: dict = {"date": target, "slot": slot, "srcs": srcs, "weekend": weekend, "send": send}

    # 1. 장세 · 전략(판단 문장은 여기서만)
    if kr is None:
        out["regime"] = None
    else:
        reg = kr["_items"].get("regime", {})
        rv = reg.get("value") or {}
        mr = kr["_items"].get("mass_recovery", {})
        mv = mr.get("value") or {}
        cand = _side(kr, "candidates.json") or {}
        out["regime"] = {
            "state": rv.get("state", "?"), "days": rv.get("days"),
            "strategy": cand.get("strategy") or rv.get("favor", ""),
            "favor": _r(rv.get("favor", "")), "nums": _r(rv.get("nums", "")),
            "text": reg.get("text", ""), "why": _r(cand.get("why", "")),
            "mass_today": bool(mv.get("today")), "mass_text": mr.get("text", ""), "mass_ref": mr.get("ref", ""),
        }
        out["candidates"] = cand.get("candidates", [])
        hold_codes = {h.get("code") for h in (_side(kr, "holdings.json") or {}).get("holdings", []) if h.get("hold")}
        out["observe"] = [o for o in cand.get("observe", []) if o.get("code") not in hold_codes]   # 보유와 관찰에 두 번 나오지 않게
        hj = _side(kr, "holdings.json") or {}
        hs = hj.get("holdings", [])
        out["holdings"] = [h for h in hs if h.get("hold")]
        out["watch"] = [h for h in hs if not h.get("hold")]
        out["hold_groups"] = hj.get("groups", [])
        out["basket"] = hj.get("basket")
        fl = kr["_items"].get("flows")
        out["flows"] = fl["text"] if fl else ""
    out["asset_mix"] = _asset_mix(target) if slot == "pm" else {}
    # 테마 흐름(참고) — 가격은 2 국내 themes.json, 뉴스 언급은 5 뉴스 theme_news
    out["themes"] = (_side(kr, "themes.json") or {}) if kr else {}
    out["money_map"] = (_side(kr, "money_map.json") or {}) if kr else {}       # 거래대금 지도(2026-11-30)
    out["theme_news"] = {x["theme"]: x for x in ((nw["_items"].get("theme_news") or {}).get("value") or [])} if nw else {}

    # 3. 참고
    ref: list[dict] = []
    if us:
        uc = us["_items"].get("us_close", {})
        uv = uc.get("value") or {}
        idx = " · ".join(f"{k.split('(')[-1].rstrip(')')} {v:+.2f}%" for k, v in uv.items() if "(" in k)
        # ETF 다음 날 방향 예측은 본문에서 뺌(2026-10-10 사용자: "만들다 만 거의 의미 없는 데이터") — 접힌 칸에 한 줄만
        etf = us["_items"].get("etf_forecast", {}).get("value") or []
        good = [e for e in etf if e.get("hit_rate") is not None and e["hit_rate"] >= ETF_MIN_HIT
                and e["hit_rate"] > (e.get("usual") or 0)]
        out["etf_note"] = ("ETF 예측(VM-SPC Global): " + (" · ".join(
            f"{e['etf']} {e['pred']}(적중 {e['hit_rate']:.0%} · 평소 {e['usual']:.0%})" for e in good) if good else "의미 있는 신호 없음"))
        out["us_themes"] = _side(us, "us_themes.json") or {}
        out["us_close"] = uv
        sec = us["_items"].get("us_sectors", {}).get("text", "")
        mov = us["_items"].get("us_movers", {}).get("text", "")
        ref.append({"k": "해외", "d": us["date"], "late": us["_late"],
                    "t": f"미국 {_md(us['date'])} 마감 {idx}", "t2": f"섹터: {sec}" if sec else "",
                    "t3": f"큰 움직임: {mov}" if mov else "", "full": uc.get("text", "")})
    if mc:
        out["quarter"] = (mc["_items"].get("quarter") or {}).get("value") or {}
        out["macro"] = {k: v for it in mc.get("items", []) if it.get("key") != "quarter" and isinstance(it.get("value"), dict)
                        for k, v in it["value"].items()}
        ref.append({"k": "매크로", "d": mc["date"], "late": mc["_late"], "t": mc.get("headline", ""), "t2": "", "full": ""})
        out["checklist"] = _side(mc, "checklist.json") if "checklist" in mc["_items"] else None
        out["foreign_view"] = _side(mc, "foreign_view.json") if "foreign_view" in mc["_items"] else None
        out["liquidity"] = _side(mc, "liquidity_monitor.json") if "liquidity" in mc["_items"] else None
    if nw:
        it = nw["_items"]
        iss = (it.get("issues", {}).get("value") or [])[:3]
        ub = it.get("us_brief")
        # 아침: 모닝 시황은 발송일(D+1) 아침 정리본에 있을 때만 — 토요일 · 늦게 올라온 날 전날 시황이 실리지 않게
        if slot == "am" and not (nw["date"] == send and nw["_file"].name == "summary_am.json"):
            ub = None
        if ub and not ub.get("text"):                       # 5_news는 시황이 없어도 빈 항목을 낸다 — 빈칸 대신 "아직 없음"
            ub = None
        out["issues_all"] = it.get("issues", {}).get("value") or []          # 주말판 "주말 뉴스" 칸(상위 10)
        out["holdings_news"] = it.get("holdings_news", {}).get("value") or []
        out["reports"] = it.get("reports", {})
        ref.append({"k": "뉴스", "d": nw["date"], "late": nw["_late"],
                    "t": "이슈 " + " · ".join(f"{x['issue']}({x['channels']})" for x in iss),
                    "t2": "", "issues": iss,
                    "us_brief": ub, "kr_close": it.get("kr_close"),
                    "reports": it.get("reports", {}).get("text", ""),
                    "holdings_news": it.get("holdings_news", {}).get("text", "")})
    out["ref"] = ref
    nf = (us["_items"].get("night_futures") if us else None) or (nw["_items"].get("night_futures") if nw else None)
    out["night_futures"] = nf["text"] if nf else ""
    return out


STRONG_DOWN_TAIL = "이후 20일 시장보다 조금 뒤처지는 경향(참고 · 약함)"


def holding_state(h: dict) -> dict:
    """보유 종목 하나의 지금 상태(2026-12-24 — "손절선 닿음 → 정리"가 닿은 날짜 없이 50번 되풀이되던 것을 고침).

    exit    기준일에 새로 닿은 청산 사건 "손절선 닿음"(→ 정리). 그날 리포트에서만 크게 보인다. 없으면 ""
    past    그 뒤로는 보유 칸에 작게 남기는 말 "10/13 손절선 닿음". 없으면 ""
    verdict 추세 판단 "되돌림 주의 · PBR 상단", 판단이 없으면 ""
    note    약함 등급의 추세 판단은 판단이 아니라 참고 줄로만 — "하락장 강한 종목 · 이후 …"(9.363). 없으면 ""
    grade   verdict의 등급 — exit · past에는 붙이지 않는다
    rank    "추세 강도 상위 14%" · track 매수 셋업 추적값(손절 · 목표 · 며칠째) 또는 None"""
    head, d = _r(h.get("head", "")), h.get("detail")
    if d:
        t = d.get("track") or {}
        ev, new = t.get("event") or "", t.get("event_ago") == 0
        v = "" if d["trend_verdict"] == "판단 없음" else _r(d["trend_verdict"])
        note = f"{v} · {STRONG_DOWN_TAIL}" if v and d["trend_grade"] == "약함" else ""
        v = "" if note else v
        return {"exit": ev if new else "", "past": f"{_md(t['event_date'])} {ev}" if ev and not new else "",
                "verdict": v, "note": note, "grade": d["trend_grade"] if v else "", "rank": d["rank"], "track": d.get("track")}
    # 2026-12-23까지의 정리본(자세한 값 없음) — 머리 문구에서 읽는다. 날짜를 모르므로 새 사건으로 보지 않음
    rank, _, body = head.partition("→")
    body = body.replace("(검증됨)", "").strip()
    ended = body.endswith("정리")
    v = "" if ended or "판단 없음" in body else body
    return {"exit": "", "past": body.split("→")[0].strip() if ended else "", "verdict": v, "note": "", "grade": h.get("verdict", "") if v else "",
            "rank": rank.replace("보유 ·", "").strip(), "track": None}


def _holding_split(r: dict) -> tuple[list, list]:
    """보유 종목을 (판단이 있는 것, 판단 없음)으로 나눈다 — [(이름, 판단 문구, 등급)]."""
    acts, rest = [], []
    for h in r.get("holdings", []):
        s = holding_state(h)
        if s["exit"]:
            acts.append((h["name"], f"{s['exit']} → 정리({_md(s['track']['event_date'])} 종가)", ""))
        elif s["verdict"]:
            acts.append((h["name"], s["verdict"], s["grade"]))
        else:
            rest.append((h["name"], "판단 없음", ""))
    return acts, rest


def absorb_note(h: dict) -> tuple[str, bool]:
    """하락장 이탈일 외인 · 기관 수급(Core 9.269 · 9.271 검증됨) — (문구, 경고인가). 해당 없으면 ("", False)."""
    a = (h.get("detail") or {}).get("absorb")
    if not a:
        return "", False
    if a["side"] == "매도":
        return f"{_md(a['date'])} 이탈일 외인 · 기관 매도 — 받아 준 경우보다 이후 약함", True
    return f"{_md(a['date'])} 이탈일 외인 · 기관이 받아 줌 — 판 경우보다 이후 나음", False


# ── 보유 · 관심 수급 경고(VM-SPC Core 9.322 · 9.325 · 9.326, 2026-10-14 사용자 승인) ──────────────────────
# 연기금 연속 순매수 5일+ = 경고(상장폐지 종목을 넣은 9.359에서 60일 검증됨 유지 · 빼기 20일은 약함 경계). 기관합계 20일 중 15일+ 순매수 = 참고
# (9.358에서 검증됨 → 약함, 2026-12-25 사용자 승인으로 낮춤). 공매도 비중 상위 10% = 참고(9.325 약함).
# 장세별 신호(2026-12-25 사용자 승인) — 상승장(9.362): 거래대금 큰 쪽 ∧ 1년 최저가 뒤 얼마 안 됨 = 경고(60일). 하락장(9.361): 밤사이 오름 ∧ 개인 매도 = 경고(20일), 1년 고가에서 많이 빠짐 ∧ 기관 매도 = 참고(60일 덜 빠짐, 오른다는 뜻 아님).
# 두 가지가 겹친 종목은 10년 동안 95건뿐이라 말하지 않는다. flow.regime은 상승장 · 하락장인 날만 있다(2_kr regime_flags.py).
# 값은 2_kr holdings.json 종목별 flow(flow_flags.py). 투자자별 기준일이 리포트 기준일과 다르면 쓰지 않음.
FLOW_WARN_TAIL = "이후 시장보다 약한 경향"


KIND_WORD = {"night": "밤사이 상승·개인 매도", "low": "1년 바닥 뒤 얼마 안 됨"}
DEEP_TAIL = "하락장에서 60일 동안 시장보다 덜 빠지는 경향(오른다는 뜻 아님)"


def regime_kind(h: dict) -> str:
    """장세별 신호 — "low"(상승장 피하기) · "night"(하락장 피하기) · "deep"(하락장 덜 빠짐) · ""(없음이거나 겹침)."""
    b = (h.get("flow") or {}).get("regime") or {}
    if b.get("low_hit"):
        return "low"
    n, d = bool(b.get("night_hit")), bool(b.get("deep_hit"))
    return "" if n == d else "night" if n else "deep"


def flow_warn(h: dict, day: str) -> tuple[list[str], list[str]]:
    """(경고 문구, 참고 문구) — 해당 없으면 빈 목록."""
    f = h.get("flow") or {}
    W, R = [], []
    if f.get("flow_date") == day:
        if f.get("pension_flag"):
            W.append(f"연기금 {f['pension_streak']}일 연속 순매수")
        if f.get("inst_flag"):
            R.append(f"기관 20일 중 {f['inst_days20']}일 순매수")
        if (k := regime_kind(h)) == "night":
            W.append(f"밤사이 20일 {f['regime']['night20'] * 100:+.0f}% · 개인 순매도")
        elif k == "low":
            W.append(f"1년 최저가 뒤 {f['regime']['lowdays']}거래일 · 거래대금 큰 종목")
        elif k == "deep":
            R.append(f"1년 고가 대비 {f['regime']['far'] * 100:.0f}% · 기관 순매도 — {DEEP_TAIL}")
    if f.get("short_flag"):
        R.append(f"공매도 비중 상위 {max(1, round((1 - f['short_rank']) * 100))}%")
    if f.get("overhang_flag"):
        R.append(f"현재가 바로 위 매물대 두꺼움(지난 1년 거래량 {f['overhang']:.0%})")
    return W, R


FAR_HIGH = -50.0


def far_high_note(h: dict, r: dict) -> str:
    """상승장에서 이미 "약세" 판단인 종목이 1년 고가 대비 −50% 이하 — 참고 문구, 아니면 "".
    약세가 아닌 종목에서는 검증되지 않았고 테마 묶음 안에서는 약하다(9.360) — 추세 판단이 없는 관심 종목에는 붙이지 않고, 경고로도 올리지 않는다."""
    dd = (h.get("facts") or {}).get("dd250h")
    if dd is None or dd > FAR_HIGH or (r.get("regime") or {}).get("state") != "상승장" or "약세" not in holding_state(h)["verdict"]:
        return ""
    return f"1년 고가 대비 {dd:.0f}% — 상승장에서는 이후 뒤처지는 경향"


def _flow_kind(h: dict, day: str) -> str:
    """텔레그램용 단어(숫자 없음)."""
    f = h.get("flow") or {}
    if f.get("flow_date") != day:
        return ""
    return " · ".join(x for x in ("연기금 연속 매수" if f.get("pension_flag") else "", KIND_WORD.get(regime_kind(h), "")) if x)


def _names(xs: list, k: str = "theme", n: int = 3) -> str:
    return " · ".join(x[k] for x in xs[:n])


def _josa(word: str, a: str, b: str) -> str:
    """받침 있으면 a, 없으면 b(이/가 · 은/는). 한글이 아니면 b."""
    c = word.rstrip()[-1:] if word else ""
    return a if c and "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 else b


def _e(s) -> str:
    return html.escape(str(s if s is not None else ""))
