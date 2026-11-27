"""Isolated real USD authoring and mocked Kit lifecycle checks, not live UI proof."""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_asset_layout_with_real_usd(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case_file = tmp_path / "test_asset_layout_cases.py"
    shutil.copyfile(root / "tests/fixtures/asset_layout_cases.py", case_file)
    env = dict(os.environ)
    env["ASSET_LAYOUT_SOURCE"] = str(
        root / "kkr-extensions/omni.mycompany.asset_layout/omni/mycompany/asset_layout"
    )
    env["WORKFLOW_GENERATOR_SOURCE"] = str(root / "scripts/create_workflow_extension.py")
    env["LAYOUT_PROBE_SOURCE"] = str(root / "scripts/asset_layout_probe.py")
    env["ASSEMBLY_PROBE_SOURCE"] = str(root / "scripts/asset_assembly_probe.py")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(case_file), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "-o", "asyncio_mode=auto"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
