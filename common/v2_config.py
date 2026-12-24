"""역할 폴더 공용 설정 — 지금 도는 역할의 폴더를 찾아 비밀 · data · results · state 위치를 돌려준다.

2026-12-24: 역할마다 `core/`에 복사해 두던 VM-SPC_Core의 kis_auth · kis_client · secrets_loader · v2_config를 여기 한 벌로 모았다.
비밀과 토큰은 지금처럼 역할 폴더마다 따로 둔다(`.streamlit/secrets.toml` · `state/`) — 코드만 같이 쓴다.
이름을 v2_config로 둔 것은 Core에서 옮겨 온 코드(5_news/reports 등)의 import를 그대로 쓰려는 것.
"""
from __future__ import annotations

import os
import sys
from datetime import timedelta, timezone
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))


def role_root() -> Path:
    """지금 도는 역할 폴더(예: VM-Hub/2_kr_market). 실행한 파일 → import 경로 → 작업 폴더 순으로 찾는다. HUB_ROLE 환경변수로 정할 수도 있다."""
    if os.environ.get("HUB_ROLE"):
        return HUB / os.environ["HUB_ROLE"]
    main = getattr(sys.modules.get("__main__"), "__file__", None)
    for p in [main, *sys.path, os.getcwd()]:
        try:
            top = Path(p).resolve().relative_to(HUB).parts[0] if p else ""
        except (ValueError, IndexError, OSError):
            continue
        if top[:1].isdigit() and (HUB / top).is_dir():
            return HUB / top
    raise RuntimeError("어느 역할 폴더에서 도는지 알 수 없음 — 환경변수 HUB_ROLE(예: 2_kr_market)을 정해 주세요")


ROOT = role_root()


def _dir(env: str, name: str) -> Path:
    d = Path(os.environ.get(env) or ROOT / name)
    d.mkdir(parents=True, exist_ok=True)
    return d


def data_dir() -> Path:
    return _dir("V2_DATA_DIR", "data")


def results_dir() -> Path:
    return _dir("V2_RESULTS_DIR", "results")


def state_dir() -> Path:
    """접근토큰 캐시 등 실행 사이에 남기는 것."""
    return _dir("", "state")
