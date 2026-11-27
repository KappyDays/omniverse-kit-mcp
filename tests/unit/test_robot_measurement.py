"""Exercise geometry/preflight with real USD outside the global Kit stubs."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_robot_measurement_real_usd(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case = tmp_path / "test_robot_measurement_cases.py"
    shutil.copyfile(root / "tests/fixtures/robot_measurement_cases.py", case)
    source = root / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/robot_service.py"
    env = dict(os.environ, ROBOT_SOURCE=str(source), PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", str(case), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "--basetemp", str(tmp_path / "usd-cases")],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
