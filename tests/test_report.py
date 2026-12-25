"""리포트 · 정리본 계산 시험 — 만든 값으로만. 마지막 묶음만 이 PC의 exchange/가 있으면 실제 정리본으로 화면까지 만들어 본다(보내지 않음)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

HUB = Path(__file__).resolve().parent.parent
os.environ.setdefault("HUB_ROLE", "1_core")
for d in ("4_macro", "1_core"):
    sys.path.insert(0, str(HUB / d))

import checklist as ck  # noqa: E402
import foreign_story as fs  # noqa: E402
import signal_log  # noqa: E402


class Common(unittest.TestCase):
    def test_each_role_finds_its_own_folder(self):
        """비밀 · 토큰이 다른 역할 폴더 것과 섞이지 않게."""
        env = {k: v for k, v in os.environ.items() if k not in ("HUB_ROLE", "V2_DATA_DIR", "V2_RESULTS_DIR")}
        code = "import sys; sys.path[:0] = [sys.argv[1]]; import v2_config as c; from secrets_loader import SECRETS_PATH as s; print(c.ROOT.name, s.relative_to(c.HUB).as_posix())"
        for role in ("1_core", "2_kr_market", "5_news"):
            r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(HUB / "common")], cwd=HUB / role, env=env, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.stdout.split(), [role, f"{role}/.streamlit/secrets.toml"], r.stderr[-300:])


class SignalLog(unittest.TestCase):
    def test_broken_log_does_not_stop_report(self):
        keep = signal_log.LOG
        try:
            with tempfile.TemporaryDirectory() as td:
                signal_log.LOG = Path(td) / "x.json"
                signal_log.LOG.write_text('[{"kind": 1}]', encoding="utf-8")
                self.assertEqual(signal_log.live_stats(), [])
        finally:
            signal_log.LOG = keep


class Checklist(unittest.TestCase):
    def setUp(self):
        self.idx = pd.bdate_range("2015-01-01", "2026-12-01")

    def test_level_signal_direction(self):
        up = pd.DataFrame({"x": np.linspace(1, 5, len(self.idx))}, index=self.idx)
        t = self.idx[-1]
        hi = ck.signal(up, ck.lvl("x"), "d", 1, "L5", None, t)
        lo = ck.signal(up, ck.lvl("x"), "d", -1, "L5", None, t)
        hi, lo = (v[0] if isinstance(v, tuple) else v for v in (hi, lo))
        self.assertGreater(hi, .9)                      # 5년 중 가장 높음, 클수록 부담 → 부담 최대
        self.assertAlmostEqual(hi, -lo)

    def test_every_check_has_a_spec(self):
        labels = [c[0] for card in ck.CARDS + ck.REF_CARDS for c in card[3]]
        self.assertEqual([x for x in labels if x not in ck.SPEC], [])
        self.assertEqual(len({c[0] for c in ck.CARDS + ck.REF_CARDS}), len(ck.CARDS + ck.REF_CARDS))

    def test_credit_alert_needs_two(self):
        k = lambda sig: [{"no": "16", "checks": [{"label": x, "signal": s} for x, s in zip(ck.CREDIT_KEYS, sig)]}]
        self.assertFalse(ck.credit_alert(k([.9, .1, .1, .1, .1]))["on"])
        self.assertTrue(ck.credit_alert(k([.9, .9, .1, .1, .1]))["on"])


class ForeignStory(unittest.TestCase):
    """외국인이 많이 팔 때 원화가 버티는지 · 밀리는지에 따라 다른 말이 나와야 한다."""

    def make(self, rank, won_own):
        idx = pd.bdate_range("2024-01-01", "2026-12-01")
        rng = np.random.default_rng(0)
        df = pd.DataFrame({c: np.linspace(100, 100 * m, len(idx)) for c, m in {**{c: 1.2 for c in fs.IDX}, **{c: 1.2 for c in fs.USD_ETF}}.items()}, index=idx)
        lv = pd.DataFrame({"krw": 7 + rng.normal(0, .002, len(idx)).cumsum(), "dxy": 4.6 + rng.normal(0, .002, len(idx)).cumsum()}, index=idx)
        lv.loc[idx[-10]:, ["krw", "dxy"]] = lv.loc[idx[-10], ["krw", "dxy"]].to_numpy()      # 마지막 2주는 움직임 없음
        sp = {k: {"won": won_own, "won_own": won_own, "dollar": 0.0} for k in ("1개월", "3개월")}
        out = {"foreign": {"flows": {"20일": {"usd_m": -9000 if rank < .2 else 100, "rank3y": rank}}, "streak": -4, "date": "2026-12-01"},
               "groups": {"외국인": {"usd_m": -9000}, "개인": {"usd_m": 8000}, "기관": {"usd_m": 500}, "기타법인": {"usd_m": 100}}, "fx_split": {"split": sp}}
        return fs.story(df, out, lv, 1.0)["steps"]

    def test_branches(self):
        s = self.make(.05, 3.0)
        self.assertIn("번지지 않았다", s[2]["verdict"])
        self.assertEqual((s[1]["verdict"], s[3]["warn"]), ("외국인이 대량으로 팔고 개인이 받았다", False))
        s = self.make(.05, -3.0)
        self.assertEqual((s[2]["verdict"], s[3]["warn"], s[3]["no"]), ("원화 약세로 번졌다", True, 4))
        self.assertIn("영향 줄 규모의 매매는 아니다", self.make(.5, 0.0)[2]["verdict"])


@unittest.skipUnless((HUB / "exchange/2_kr_market/latest.json").exists(), "이 PC에 정리본(exchange/) 없음")
class RealReport(unittest.TestCase):
    def test_latest_reports_render(self):
        import board
        import full_report
        import report_data as D
        import report_words as W
        kr, us = D._dates("2_kr_market")[-1], D._dates("3_us_market")[-1]
        for args, kw in (((kr, "pm"), {}), ((us, "am"), {}), ((us, "am"), {"weekend": True})):
            r = D.build(*args, **kw)
            r["warn"] = ""
            tg = W._trim_html(W.telegram_text(r))
            for name, h in (("보내는 화면", board.render_board(r, "00:00")), ("전체 자료", full_report.render_html(r, tg))):
                with self.subTest(name=name, args=args, **kw):
                    self.assertGreater(len(h), 5000)
                    self.assertNotRegex(h, r">\s*(None|nan)\b|\{[a-z_]+\}<")
                    self.assertEqual(h.count("<details"), h.count("</details>"))


class AssetMix(unittest.TestCase):
    def test_yearly_rebalance_and_one_day_lag(self):
        import asset_mix as A
        d = pd.to_datetime(["2025-12-29", "2025-12-30", "2026-01-02", "2026-01-05"])
        p = pd.DataFrame({"kr": [1, 2, 2, 4.0], "us": [1, 1, 1, 1.0], "bond": [1, 1, 1, 1.0], "gold": [1, 1, 1, 1.0]}, d)
        # 2025년 +25%, 다시 맞춘 뒤 코스피가 두 배 → 또 +25% (맞추지 않았다면 1.75)
        self.assertAlmostEqual(A.mix(p).iloc[-1], 1.25 ** 2)
        us = pd.DataFrame({"us": [1, 2.0], "bond": [1, 1.0], "gold": [1, 1.0]}, d[2:])
        t = A.table(pd.Series([1, 1.0], pd.to_datetime(["2026-01-05", "2026-01-06"])), us, pd.Series([1000, 1000.0], d[2:]))
        self.assertEqual(t["us"].tolist(), [1000, 2000])       # 1/5 미국 종가는 1/6에 안다

    def test_old_value_is_left_out(self):
        import board_parts
        import report_data as D
        self.assertEqual(D._asset_mix("1999-01-04"), {})
        self.assertEqual(board_parts.mix_compare({}), "")


class FarHigh(unittest.TestCase):
    def test_note_only_in_uptrend_and_below_half(self):
        from report_data import far_high_note
        h = lambda v, verdict="약세": {"facts": {"dd250h": v}, "detail": {"trend_verdict": verdict, "trend_grade": "", "rank": ""}}
        up, dn = {"regime": {"state": "상승장"}}, {"regime": {"state": "하락장"}}
        self.assertIn("-59%", far_high_note(h(-59.4), up))
        for a, r in ((h(-49.9), up), (h(-59.4), dn), ({"facts": {}}, up), ({}, up), (h(-59.4), {"regime": None}), (h(-59.4, "판단 없음"), up), ({"facts": {"dd250h": -59.4}}, up)):
            self.assertEqual(far_high_note(a, r), "")

    def test_institution_flag_is_reference_not_warning(self):
        from report_data import flow_warn
        f = {"flow": {"flow_date": "2026-12-24", "inst_flag": True, "inst_days20": 16}}
        self.assertEqual(flow_warn(f, "2026-12-24"), ([], ["기관 20일 중 16일 순매수"]))


class RegimeFlags(unittest.TestCase):
    def test_overlap_and_missing_say_nothing(self):
        from report_data import flow_warn, holding_state
        h = lambda n, d: {"flow": {"flow_date": "2026-12-24", "regime": {"night20": 0.12, "far": -0.6, "night_hit": n, "deep_hit": d}}}
        self.assertEqual(flow_warn(h(True, False), "2026-12-24"), (["밤사이 20일 +12% · 개인 순매도"], []))
        W, R = flow_warn(h(False, True), "2026-12-24")
        self.assertEqual((W, len(R)), ([], 1))
        self.assertIn("오른다는 뜻 아님", R[0])
        for x in (h(True, True), h(False, False), {"flow": {"flow_date": "2026-12-24"}}):
            self.assertEqual(flow_warn(x, "2026-12-24"), ([], []))
        self.assertEqual(flow_warn(h(True, False), "2026-12-25"), ([], []))
        weak = h(True, False) | {"detail": {"trend_verdict": "하락장 강한 종목", "trend_grade": "약함", "rank": ""}}
        self.assertEqual(len(flow_warn(weak, "2026-12-24")[0]), 1)       # 검증된 경고는 약함 참고에 가리지 않음(9.363)
        s = holding_state(weak)
        self.assertEqual(s["verdict"], "")                               # 약함은 판단 · 텔레그램이 아니라 참고 줄로만
        self.assertIn("참고 · 약함", s["note"])
        up = {"flow": {"flow_date": "2026-12-24", "regime": {"lowdays": 40, "low_hit": True}}}
        self.assertEqual(flow_warn(up, "2026-12-24"), (["1년 최저가 뒤 40거래일 · 거래대금 큰 종목"], []))


if __name__ == "__main__":
    unittest.main()
