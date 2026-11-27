"""Run real USD math/composition tests outside the suite's Kit/pxr stubs."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_camera_service_with_real_usd(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case_file = tmp_path / "test_camera_cases.py"
    shutil.copyfile(root / "tests/fixtures/viewport_camera_cases.py", case_file)
    env = dict(os.environ)
    env["CAMERA_SERVICE_SOURCE"] = str(
        root / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api"
        / "services/viewport_render_service.py"
    )
    # This child must not import tests/conftest.py's fake pxr modules.
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(case_file), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "-o", "asyncio_mode=auto"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
