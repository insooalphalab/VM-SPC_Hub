"""비밀값 로더: 환경변수 우선, 없으면 그 역할 폴더의 .streamlit/secrets.toml."""
from __future__ import annotations

import os
import tomllib

from v2_config import ROOT

SECRETS_PATH = ROOT / ".streamlit" / "secrets.toml"

_PLACEHOLDER_MARK = "여기에"


def _load_file() -> dict:
    if not SECRETS_PATH.exists():
        return {}
    with SECRETS_PATH.open("rb") as f:
        return tomllib.load(f)


def get_secret(key: str, required: bool = True) -> str | None:
    val = os.environ.get(key) or _load_file().get(key)
    if val and _PLACEHOLDER_MARK in str(val):  # 템플릿 값 그대로면 미설정 취급
        val = None
    if not val and required:
        raise KeyError(f"비밀값 '{key}' 없음 — 환경변수 또는 {SECRETS_PATH} 에 설정하세요.")
    return val
