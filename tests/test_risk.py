"""흔들림 폭 · 실전 채점 자료 시험 — 만든 값으로만(2026-12-25)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

HUB = Path(__file__).resolve().parent.parent
os.environ.setdefault("HUB_ROLE", "1_core")
for d in ("2_kr_market", "1_core"):
    sys.path.insert(0, str(HUB / d))

import holding_risk as hr  # noqa: E402
import report_data as rd  # noqa: E402
import signal_log  # noqa: E402
import themes  # noqa: E402

IDX = pd.bdate_range("2024-01-01", periods=600)


class Risk(unittest.TestCase):
    def test_n_eff_counts_real_spread(self):
        rng = np.random.default_rng(0)
        own = pd.DataFrame(rng.normal(0, .02, (600, 5)), index=IDX)
        same = pd.DataFrame({i: own[0] for i in range(5)})
        self.assertGreater(hr.basket(own)["n_eff"], 3.5)         # 서로 무관 → 종목 수에 가까움
        self.assertEqual(hr.basket(same)["n_eff"], 1.0)          # 똑같이 움직임 → 한 종목
        self.assertIsNone(hr.basket(own[[0]]))

    def test_month_range_covers_about_8_of_10(self):
        rng = np.random.default_rng(1)
        hit = []
        for _ in range(300):
            c = pd.Series(100 * np.exp(rng.normal(0, .02, 320).cumsum()))
            lo, hi = hr.month_range(c.iloc[:300])
            hit.append(lo <= c.iloc[299 + hr.H] <= hi)
        self.assertTrue(.70 < np.mean(hit) < .88, np.mean(hit))
        self.assertIsNone(hr.month_range(pd.Series(np.arange(1, 100.))))

    def test_split_does_not_blow_up_range(self):
        c = pd.Series(100 * np.exp(np.random.default_rng(2).normal(0, .02, 400).cumsum()))
        s = c.copy()
        s.iloc[:380] *= 50                                       # 20일 전 액면분할이 반영 안 된 자료
        w = lambda x: np.log(x[1] / x[0])
        self.assertAlmostEqual(w(hr.month_range(c)), w(hr.month_range(s)), delta=.03)


class StaleData(unittest.TestCase):
    def test_price_file_takes_latest_bar(self):
        keep = themes.DATA
        try:
            with tempfile.TemporaryDirectory() as td:
                themes.DATA = Path(td)
                b = themes.GROUPS[0][1][0]
                for d, day in ((b, "20260928"), ("_scenario", "20261224")):
                    (Path(td) / d).mkdir()
                    (Path(td) / d / "111111.csv").write_text(f"date,open,high,low,close,volume\n{day},1,1,1,1,1\n", encoding="utf-8")
                self.assertEqual(themes.price_file("111111", [b]).parent.name, "_scenario")
        finally:
            themes.DATA = keep

    def test_unscored_signal_is_reported(self):
        keep = signal_log.LOG
        try:
            with tempfile.TemporaryDirectory() as td:
                signal_log.LOG = Path(td) / "x.json"
                row = lambda k, made: {"kind": k, "made": made, "res": None, "id": k}
                signal_log.LOG.write_text(json.dumps([row("soxx", "2026-10-13"), row("chase", "2026-12-24"), row("q_oil", "2026-10-31")]), encoding="utf-8")
                self.assertEqual(signal_log.stuck("2026-12-25"), ["SOXX → 지수 갭"])
        finally:
            signal_log.LOG = keep

    def test_warning_line_shows_problems(self):
        src = {"date": "2026-12-24", "problems": ["KODEX 200 일봉이 기준일보다 오래됨"]}
        r = {"slot": "pm", "date": "2026-12-24", "srcs": {"2_kr_market": src, "5_news": {"date": "2026-12-24"}}, "stuck": ["SOXX → 지수 갭"]}
        w = rd.data_warning(r)
        self.assertIn("KODEX 200", w)
        self.assertIn("실전 채점 멈춤", w)


if __name__ == "__main__":
    unittest.main()
