"""Isolate real USD from global Kit mocks in the main test process."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_placement_apply_real_usd(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case = tmp_path / "test_placement_apply_cases.py"
    shutil.copyfile(root / "tests/fixtures/placement_apply_cases.py", case)
    source = root / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/stage_service.py"
    env = dict(os.environ, PLACEMENT_SOURCE=str(source))
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run([sys.executable, "-m", "pytest", str(case), "-q", "-p", "no:cacheprovider",
                             "--confcutdir", str(tmp_path), "--basetemp", str(tmp_path / "usd-cases")], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
