"""VM-SPC_Global 결과 읽기 — Global의 build_index · v2_datastore · v2_config에서 정리본에 쓰는 부분만 남긴 것(2026-12-24).

위치는 환경변수 V2_RESULTS_DIR · V2_DATA_DIR(hub_am.ps1이 VM-SPC_Global로 정함). 부르는 곳: export_exchange.py.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import timedelta, timezone
from pathlib import Path

import pandas as pd

log = logging.getLogger("global_results")
KST = timezone(timedelta(hours=9))
GLOBAL = Path(__file__).resolve().parent.parent.parent / "VM-SPC_Global"
BASKET_PATH = GLOBAL / "basket_watchlist.json"


def data_dir() -> Path:
    return Path(os.environ.get("V2_DATA_DIR") or GLOBAL / "data")


def results_dir() -> Path:
    return Path(os.environ.get("V2_RESULTS_DIR") or GLOBAL / "results")


def _derive_baskets(raw: dict) -> list[dict]:
    """stocks(종목마다 theme 태그) + themes(테마별 target ETF) → 내부 바스켓 리스트.

    같은 theme 이 붙은 stocks 전부가 그 테마 바스켓의 센서가 된다. themes 에 target 이 없는
    테마는 바스켓을 만들지 않는다 — 아직 예측 대상 ETF를 못 정한 섹터를 에러 없이 방치할 수 있게.
    """
    sensors_by_theme: dict[str, dict[str, dict]] = {}
    for s in raw.get("stocks", []):
        theme = s.get("theme")
        if not theme:
            continue
        code = str(s["code"]).strip().upper()   # 해외판: 티커 그대로(국내판의 6자리 zfill 없음)
        sensor = {"code": code, "name": s["name"], "excd": s.get("excd")}
        if s.get("weight") is not None:           # 타겟 ETF 내 비중(%) — PAIR-SPC Stage0 용, 선택
            sensor["weight"] = float(s["weight"])
        sensors_by_theme.setdefault(theme, {})[code] = sensor

    baskets = []
    for theme, meta in (raw.get("themes") or {}).items():
        meta = meta or {}
        target = meta.get("target")
        sensors = list(sensors_by_theme.get(theme, {}).values())
        if not target or not target.get("code"):
            if sensors:
                log.info("테마 '%s': target 미지정 — 바스켓 생성 생략 (종목 %d개 대기 중)", theme, len(sensors))
            continue
        if not sensors:
            log.warning("테마 '%s': target 은 있는데 stocks 에 해당 theme 종목이 없음 — 바스켓 생성 생략", theme)
            continue
        target = {**target, "code": str(target["code"]).strip().upper()}
        baskets.append({"name": meta.get("basket_name") or theme, "target": target, "sensors": sensors,
                        "weights_asof": meta.get("weights_asof"),
                        # 센서(미국 상장분)가 ETF 비중의 몇 %를 대변하는지 — 해외 현지 상장 비중이 큰 ETF 에만 적어
                        # "센서 커버율 낮음"을 화면에 표시한다(LIT·BOTZ·HERO, 사용자 결정 2026-09-28)
                        "sensor_coverage": meta.get("sensor_coverage")})
    return baskets


def load_baskets(path: Path | None = None) -> list[dict]:
    path = path or BASKET_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"{path} 없음 — basket_watchlist.example.json 을 basket_watchlist.json 으로 복사해 "
            f"실제 종목·타겟 ETF로 고치세요.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    baskets = _derive_baskets(raw)
    if not baskets:
        raise ValueError(
            "바스켓이 하나도 안 만들어졌습니다 — themes.<테마명>.target 에 예측 대상 ETF가 지정된 "
            "테마가 있는지, stocks 의 theme 태그가 themes 의 키와 정확히 일치하는지 확인하세요.")
    return baskets


BAR_COLS = ["open", "high", "low", "close", "volume"]


def bars_path(basket_name: str, code: str) -> Path:
    # KIS 해외 티커에는 주식 클래스 구분자 "/" 가 들어갈 수 있다(BRK/B) — 파일명에서만 "_" 로 바꾼다
    return data_dir() / basket_name / f"{code.replace('/', '_')}.csv"


def load_bars(basket_name: str, code: str) -> pd.DataFrame | None:
    path = bars_path(basket_name, code)
    if not path.exists():
        return None
    df = pd.read_csv(path, dtype={"date": str})
    if df.empty:
        return None
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    df = df.drop_duplicates("date", keep="last").set_index("date").sort_index()[BAR_COLS].astype(float)
    return df[(df["close"] > 0) & (df["high"] >= df["low"])]


def _load_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _etf_prediction(summary: dict, extras: dict | None = None) -> dict | None:
    """Panel 1(예측모델/Legacy)의 '내일(T+1) 예측'을 그대로 재현 — ETF 자기 자신의 방향 예측.
    대시보드 헤더 JS(오늘 기준 실시간 예측 카드, v2_render_dashboard.py TEMPLATE)와 로직을 맞췄다.
    괴리율 조건이 검증을 통과해 있으면(extras["premium"]) 과거 같은 조건에서의 적중률을 쓴다."""
    br, cm, p = summary["breadth_series"], summary["confusion_matrix"], summary["params"]
    vals = br["breadth"]
    i = len(vals) - 1
    while i >= 0 and vals[i] is None:
        i -= 1
    if i < 0:
        return None
    val = vals[i]
    pred_up = val >= p["breadth_threshold"]
    npv = (cm["tn"] / (cm["tn"] + cm["fn"])) if (cm["tn"] + cm["fn"]) else None
    hit_rate = cm["precision"] if pred_up else npv
    base = cm.get("base_rate")
    usual = None if base is None else (base if pred_up else 1 - base)
    premium = None
    if extras and extras.get("date") == br["dates"][i] and extras.get("pred_up") == pred_up:
        premium = extras.get("premium")
        if premium and premium.get("conditional", True) and premium.get("hit_rate") is not None:
            hit_rate = premium["hit_rate"]
    return {"date": br["dates"][i], "pred_up": pred_up, "hit_rate": hit_rate, "usual": usual, "premium": premium}


def _validated_extras(root: Path, basket_name: str) -> dict | None:
    """v2_render_dashboard.validated_etf_extras 와 같은 규칙(전 바스켓 풀링 검증을 통과한 항목만)을
    임의의 results 폴더에 적용한다 — 국내판 결과 폴더도 같은 규칙으로 읽기 위함."""
    extras, validation = _load_json(root / basket_name / "etf_extras.json"), _load_json(root / "etf_extras_validation.json")
    if not extras or validation is None:
        return None
    for key in ("premium", "reliability"):
        if not validation.get(key, {}).get("validated"):
            extras[key] = None
    return extras


def _top_sensor_signal(vm: dict) -> tuple[dict, float, bool] | None:
    """그 바스켓의 오늘 시나리오(구성 센서종목들) 중 |P-0.5| 가 가장 큰(가장 확신이 강한) 종목
    하나 — 어디까지나 '바스켓 내 다른 종목 대비 상대적 우열'이지 ETF 자체 예측이 아니다.

    챔피언이 있으면(p_champion) 검증된 확률을, 게이트 미달(REJECTED)이라 챔피언이 없으면 Baseline
    의 원값을 대신 쓴다 — 계산 자체가 안 된 것(vm_spc 데이터 없음)과, 계산은 됐는데 기준을 못
    넘은 것을 구분해서 빈칸 대신 "미검증"이라고 명시하고 보여주는 쪽이 아예 안 보여주는 것보다
    낫다는 판단(2026-09-27 사용자 피드백).

    반환: (종목, 확률, validated) — validated=False 면 게이트 미달 참고치."""
    best, best_gap, validated = None, -1.0, False
    for s in vm.get("scenario", []):
        p = s.get("p_champion")
        if p is not None:
            gap = abs(p - 0.5)
            if gap > best_gap:
                best, best_gap, validated = s, gap, True
    if best is not None:
        return best, best["p_champion"], True
    # 챔피언 없음(REJECTED) — Baseline 원값으로 대체(참고용, 미검증 표시)
    for s in vm.get("scenario", []):
        p = s.get("p_baseline")
        if p is None:
            continue
        gap = abs(p - 0.5)
        if gap > best_gap:
            best, best_gap = s, gap
    return (best, best["p_baseline"], False) if best is not None else None


def collect_rows(root: Path | None = None, baskets: list[dict] | None = None) -> list[dict]:
    """root/baskets 생략 시 이 프로젝트(Global). 국내판을 읽을 때는 국내판 results·바스켓 목록을 넘긴다."""
    root = root or results_dir()
    rows = []
    for basket in (baskets if baskets is not None else load_baskets()):
        name = basket["name"]
        bdir = root / name
        summary = _load_json(bdir / "v2_summary_metrics.json")
        if summary is None:
            continue  # Stage1/2 도 아직 안 돈 바스켓 — 표시할 게 없음
        target = summary["basket"]["target"]
        dash_path = bdir / "dashboard_v2.html"
        row = {
            "basket": name, "etf_name": target["name"], "etf_code": target["code"],
            "n_sensors": len(summary["basket"]["sensors"]),
            "coverage": summary["basket"].get("sensor_coverage"),
            "has_dashboard": dash_path.exists(),
            "etf_pred": _etf_prediction(summary, _validated_extras(root, name)),
            "champion": None, "top": None, "top_p": None, "top_validated": False, "gap": -1.0,
        }
        vm = _load_json(bdir / "vm_spc" / "vm_spc_dashboard_data.json")
        if vm is not None:
            row["champion"] = vm["decision"]["champion"]
            res = _top_sensor_signal(vm)
            if res is not None:
                row["top"], row["top_p"], row["top_validated"] = res
                row["gap"] = abs(row["top_p"] - 0.5)
        rows.append(row)
    # 정렬: 1차 목표는 'ETF 자체 예측'이므로 그 과거 적중률이 높은 순으로 먼저 정렬하고
    # (적중률 없는 바스켓은 맨 뒤로), 같은 적중률이면 센서 종목 신호 확신이 강한 순으로 보조 정렬한다.
    def _sort_key(r):
        ep = r["etf_pred"]
        hit = ep["hit_rate"] if ep and ep["hit_rate"] is not None else -1.0
        return (-hit, -r["gap"], r["basket"])
    rows.sort(key=_sort_key)
    return rows
