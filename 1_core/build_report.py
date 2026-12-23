"""exchange 정리본(2 국내 · 3 해외 · 4 매크로 · 5 뉴스)을 읽어 코어 리포트 한 편(HTML + 텔레그램 문안)을 만든다.

판단 문장 = 장세 줄 · 보유 판단 · 검증된 참고 신호 줄(VM-SPC Core 검증 규칙만).
검증 전 자료(해외 · 매크로 · 뉴스 · 테마 숫자)는 아래 "자세히"에 서술로만 둔다.

  python build_report.py --date 2026-10-08 --slot pm          # HTML · 텔레그램 문안 만들기(전송 없음)
  python build_report.py --date 2026-10-08 --slot pm --send   # 만든 뒤 텔레그램 전송(시범본 확인 뒤에만)
  python build_report.py --slot am [--send]                   # 글로벌 아침 리포트 — 기준일 = 3_us latest(미국 현지 거래일)
  python build_report.py --slot am --weekend [--send]         # 월요일 주말 정리판(2026-10-12) — 금요일 미국 마감 + 토 – 월 아침 뉴스 묶음

  ... --warn "core: screen candidates · 2_kr_market export"   # 예약 스크립트가 실패한 단계를 넘김 → 맨 위 ⚠ 줄

--send는 전송이 실패해도 0으로 끝난다(예약 스크립트가 멈추지 않게 · 실패는 stderr와 exchange 정리본에 남김).
--send 때 나간 참고 신호를 signal_log.py로 기록하고, 앞선 신호의 결과를 채워 접힌 칸 "참고 신호 근거"에 실전 성과를 붙인다.

결과: results/report_{date}_{slot}.html · results/report_{date}_{slot}.txt
      ../exchange/1_core/{date}/summary_{slot}.json(+ .md) · ../exchange/1_core/latest.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date as _date, datetime
from pathlib import Path

from report_data import EXCHANGE, KST, RESULTS, ROLES, TITLE, build
from report_words import _trim_html, telegram_text
from full_report import render_html

# ── 실행 ────────────────────────────────────────────────────────────────

def write_exchange(r: dict, html_path: Path, sent: str) -> None:
    d = EXCHANGE / "1_core" / r["date"]
    d.mkdir(parents=True, exist_ok=True)
    srcs = r["srcs"]
    status = "ok" if all(srcs.get(k) and srcs[k].get("status") == "ok" for k in ROLES) else "partial"
    g = r.get("regime") or {}
    head = f"코스피 {g.get('state', '?')} {g.get('days', '')}일째 — {g.get('strategy', '')}" if g else "국내 정리본 없음"
    if r["slot"] == "am":
        us = srcs.get("3_us_market")
        head = (us.get("headline", "") if us else "해외 정리본 없음") + " | 어제 국내: " + head
    s = {
        "role": "1_core", "date": r["date"], "slot": r["slot"],
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"), "status": status,
        "sources": [f"{k}/{v['date']}/{v['_file'].name}" for k, v in srcs.items() if v],
        "headline": head,
        "items": [{"key": "report", "title": "최종 리포트", "text": head,
                   "value": {"html": str(html_path), "telegram": sent}, "grade": "서술", "ref": "", "link": ""}],
        "notes": "; ".join(f"{k} 기준일 뒤 자료({v['date']})" for k, v in srcs.items() if v and v["_late"]),
    }
    name = r["slot"] + ("_weekend" if r.get("weekend") else "")     # 주말판이 토요일 아침판(같은 미국 기준일)을 덮지 않게
    # 이미 보낸 날을 --send 없이 다시 만들면(확인용) 전송 기록은 그대로 둔다 — "보내지 않음(시범본)"으로 덮이지 않게
    old = d / f"summary_{name}.json"
    if not sent.endswith("보냄") and old.exists():
        try:
            prev = json.loads(old.read_text(encoding="utf-8"))["items"][0]["value"]["telegram"]
            if str(prev).endswith("보냄"):
                sent = prev
                s["items"][0]["value"]["telegram"] = prev
        except (ValueError, KeyError, IndexError, TypeError):
            pass
    (d / f"summary_{name}.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / f"summary_{name}.md").write_text(
        f"# 코어 리포트 {r['date']} {r['slot']}\n\n- {head}\n- HTML: {html_path}\n- 텔레그램: {sent}\n- status: {status}\n"
        + (f"- 비고: {s['notes']}\n" if s["notes"] else ""), encoding="utf-8")
    (EXCHANGE / "1_core" / "latest.json").write_text(json.dumps({"date": r["date"], "slot": r["slot"]}), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="기준일 YYYY-MM-DD — pm은 한국 거래일(없으면 2_kr latest), am은 미국 현지 거래일(없으면 3_us latest)")
    ap.add_argument("--slot", choices=["am", "pm"], default="pm")
    ap.add_argument("--send", action="store_true", help="텔레그램 전송(문안 + HTML 파일)")
    ap.add_argument("--warn", default="", help="예약 스크립트가 넘기는 실패 단계(맨 위 ⚠ 줄)")
    ap.add_argument("--weekend", action="store_true", help="월요일 주말 정리판(--slot am과 함께) — 뉴스 · 매크로는 오늘(월)까지")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    target = args.date
    if not target:
        lj = EXCHANGE / ("3_us_market" if args.slot == "am" else "2_kr_market") / "latest.json"
        target = json.loads(lj.read_text(encoding="utf-8"))["date"] if lj.exists() else _date.today().isoformat()

    if args.send:
        try:   # 앞서 나간 참고 신호의 결과 채우기(이미 있는 일봉만 읽음) — 접힌 칸 실전 기록에 쓰임
            import signal_log
            print(f"[build_report] 실전 기록 결과 채움 {signal_log.evaluate()}건")
        except Exception as ex:  # noqa: BLE001
            print(f"[build_report] 실전 기록 채우기 실패: {ex}", file=sys.stderr)
    r = build(target, args.slot, weekend=args.weekend)
    r["warn"] = args.warn.strip()
    tg = _trim_html(telegram_text(r))      # 텔레그램도 지금 기준만 — 검증 번호 · 이력 꼬리 뺌
    RESULTS.mkdir(exist_ok=True)
    stem = f"report_{target}_{args.slot}" + ("_weekend" if args.weekend else "")
    html_path = RESULTS / f"{stem}.html"
    html_path.write_text(render_html(r, tg), encoding="utf-8")
    (RESULTS / f"{stem}.txt").write_text(tg, encoding="utf-8")

    sent = "보내지 않음(시범본)"
    if args.send:
        # 전송이 실패해도 예약 스크립트가 멈추지 않게 — 로그만 남기고 0으로 끝낸다(HTML · 문안은 이미 저장됨)
        try:
            from vm_spc.notify_telegram import send_document, send_message
            send_message(tg)
            send_document(html_path, caption=("주말 정리" if args.weekend else TITLE[args.slot]) + f" {target}")
            sent = datetime.now(KST).strftime("%Y-%m-%d %H:%M 보냄")
            try:
                import signal_log
                print(f"[build_report] 참고 신호 기록 {signal_log.record(r)}건")
            except Exception as ex2:  # noqa: BLE001
                print(f"[build_report] 참고 신호 기록 실패: {ex2}", file=sys.stderr)
        except Exception as ex:  # noqa: BLE001
            msg = re.sub(r"/bot[^/\s]+/", "/bot***/", str(ex))   # 오류 URL에 봇 토큰이 들어 있음 — 로그 · 정리본에 남기지 않음
            sent = f"전송 실패: {type(ex).__name__}: {msg}"
            print(f"[build_report] 텔레그램 {sent}", file=sys.stderr)
    write_exchange(r, html_path, sent)
    print(tg)
    print(f"\nHTML: {html_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
