"""파일끼리 어긋나지 않는지 — 예약 스크립트가 부르는 코드, 문서 속 경로, 두 저장소의 짝 코드, 커밋하면 안 되는 파일.
옆 폴더(VM-SPC_Core · VM-SPC_Global)가 없는 PC에서는 그 부분만 건너뛴다."""
import hashlib
import re
import subprocess
import unittest
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent
CORE, GLOBAL = HUB.parent / "VM-SPC_Core", HUB.parent / "VM-SPC_Global"
ROLES = [d for d in sorted(HUB.iterdir()) if d.is_dir() and d.name[:1].isdigit()]
# 국내 · 미국 엔진에서 일부러 다르게 둔 파일(거래소 · 판정 기준 · 화면 문구 — 2026-12-24 사용자: 기준을 다르게 두려고 나눈 것). 여기 없는 같은 이름 파일은 두 저장소가 똑같아야 한다.
DIFFER = {"core/kis_client.py", "core/v2_config.py", "vm_spc/build_index.py", "vm_spc/gate_decision.py", "vm_spc/labeling.py", "vm_spc/notify_telegram.py",
          "vm_predict/dash_champion.py", "vm_predict/v2_compute_engine.py", "vm_predict/v2_data_collector.py", "vm_predict/v2_etf_extras.py",
          "vm_predict/v2_render_dashboard.py", "vm_predict/v2_run.py", "pair_spc/pair_representativeness.py", "pair_spc/run_pair_spc.py"}


class Scripts(unittest.TestCase):
    def test_scheduled_targets_exist(self):
        for ps in sorted((HUB / "scripts").glob("hub_*.ps1")):
            raw = ps.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"{ps.name}: UTF-8 BOM 없음(한글 경로가 깨짐)")
            for ln in raw.decode("utf-8-sig").splitlines():
                m = re.search(r'"([\w\\]+\.py)"', ln)
                if not m or ln.lstrip().startswith("#") or "Run-Step" not in ln:
                    continue
                role = re.search(r'\$hub "(\w+)"', ln)
                base = HUB / role.group(1) if role else CORE
                if base.exists():
                    self.assertTrue((base / m.group(1).replace("\\", "/")).exists(), f"{ps.name}: {m.group(1)}")

    def test_doc_paths_exist(self):
        if not CORE.exists():
            self.skipTest("VM-SPC_Core 없음")
        bad = []
        for md in [HUB / "README.md", *(r / "README.md" for r in ROLES)]:
            for tok in re.findall(r"`((?:\.\.[\\/])*[\w가-힣.\-]+(?:[\\/][\w가-힣.\-]+)+\.(?:py|ps1|json|toml|html))`", md.read_text(encoding="utf-8")):
                t = tok.replace("\\", "/")
                if not any((b / t).exists() for b in (md.parent, HUB, CORE, *ROLES)):
                    bad.append(f"{md.parent.name}/{md.name}: {tok}")
        self.assertEqual(bad, [])


class Repo(unittest.TestCase):
    def test_no_secret_or_data_tracked(self):
        out = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(HUB), "ls-files"], capture_output=True).stdout.decode("utf-8").splitlines()
        self.assertGreater(len(out), 50)
        bad = [f for f in out if re.search(r"(^|/)(secrets\.toml|\.env|scenario_targets\.json|basket_watchlist\.json)$|\.session$|(^|/)(data|results|state|logs)/", f)
               or (f.startswith("exchange/") and not f.endswith("README.md"))]
        self.assertEqual(bad, [])

    def test_no_role_copies_of_shared_code(self):
        """KIS 접속 · 비밀 읽기는 common/ 한 벌."""
        names = {p.name for p in (HUB / "common").glob("*.py")}
        self.assertEqual([str(p.relative_to(HUB)) for r in ROLES for p in r.rglob("*.py") if p.name in names], [])


class Twins(unittest.TestCase):
    def test_core_and_global_engines_match(self):
        """국내(Core) · 미국(Global) 예측 엔진은 같은 코드 두 벌 — 한쪽만 고치면 여기서 걸린다. 일부러 다르게 할 때는 DIFFER에 적는다."""
        if not (CORE.exists() and GLOBAL.exists()):
            self.skipTest("옆 저장소 없음")
        h = lambda p: hashlib.sha1(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        both = [f"{d}/{p.name}" for d in ("core", "vm_predict", "vm_spc", "pair_spc") for p in (CORE / d).glob("*.py") if (GLOBAL / d / p.name).exists()]
        self.assertGreater(len(both), 20)
        self.assertEqual([f for f in both if f not in DIFFER and h(CORE / f) != h(GLOBAL / f)], [])


if __name__ == "__main__":
    unittest.main()
