"""텔레그램 보내기 — 글 · 사진(요약 카드) · 파일(리포트 HTML). VM-SPC_Core vm_spc/notify_telegram.py의 보내기 부분만 남긴 것(2026-12-24 정리).

토큰은 `.streamlit/secrets.toml`의 TELEGRAM_BOT_TOKEN · TELEGRAM_CHAT_ID. 부르는 곳: build_report.py · alert.py.
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
from secrets_loader import get_secret  # noqa: E402

log = logging.getLogger("vm_spc.notify_telegram")


def _post(method: str, data: dict, file: tuple[str, Path, str] | None = None, timeout: int = 30, tries: int = 3) -> None:
    """연결이 잠깐 끊겨도(2026-10-02 ConnectionResetError로 메시지 누락) 5 · 15초 쉬고 다시 시도."""
    url = f"https://api.telegram.org/bot{get_secret('TELEGRAM_BOT_TOKEN')}/{method}"
    data = {"chat_id": get_secret("TELEGRAM_CHAT_ID"), **data}
    for k in range(tries):
        try:
            if file:
                field, path, mime = file
                with open(path, "rb") as f:
                    r = requests.post(url, data=data, files={field: (path.name, f, mime)}, timeout=timeout)
            else:
                r = requests.post(url, data=data, timeout=timeout)
            r.raise_for_status()
            return
        except requests.exceptions.RequestException:
            if k == tries - 1:
                raise
            log.warning("텔레그램 전송 실패 — %d초 뒤 다시 시도", (5, 15)[k])
            time.sleep((5, 15)[k])


def send_message(text: str) -> None:
    _post("sendMessage", {"text": text}, timeout=15)


def send_photo(path: Path, caption: str = "") -> None:
    """사진 + 설명(텔레그램 한도 1,024자)."""
    _post("sendPhoto", {"caption": caption[:1024]}, ("photo", Path(path), "image/png"))


def send_document(path: Path, caption: str = "") -> None:
    _post("sendDocument", {"caption": caption}, ("document", Path(path), "text/html"))
