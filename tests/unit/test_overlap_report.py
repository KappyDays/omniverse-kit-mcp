"""Real USD discovery plus a substituted native binding; not live PhysX proof."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import httpx

from omniverse_kit_mcp.modules.base import make_meta
from omniverse_kit_mcp.modules.physics_module import PhysicsModule
from omniverse_kit_mcp.types.common import ModuleName
from omniverse_kit_mcp.types.physics import PhysicsOverlapReportRequest
from tests.conftest import MockIsaacRestClient


def test_overlap_report_real_usd(tmp_path):
    root = Path(__file__).resolve().parents[2]
    case = tmp_path / "test_overlap_cases.py"
    shutil.copyfile(root / "tests/fixtures/overlap_report_cases.py", case)
    source = root / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services"
    env = dict(os.environ, OVERLAP_SERVICE_DIR=str(source), PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", str(case), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "--basetemp", str(tmp_path / "usd-cases")],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.asyncio
async def test_incomplete_report_is_not_success_and_evidence_survives():
    client = MockIsaacRestClient()
    result = await PhysicsModule(client).overlap_report(make_meta(ModuleName.PHYSICS),
                                                       PhysicsOverlapReportRequest("/Subject", ("/Target",)))
    assert not result.ok and result.error_code == "PHYSICS_OVERLAP_INCOMPLETE"
    assert result.data.overlap_detected is None
    assert result.data.report["failure_codes"] == ["OVERLAP_INSPECTION_INCOMPLETE"]


@pytest.mark.asyncio
@pytest.mark.parametrize("overlap", [False, True])
async def test_completed_inspection_is_not_no_overlap_assertion(overlap):
    client = MockIsaacRestClient()
    client.responses["physics_overlap_report"] = {"ok": True, "complete": True,
                                                "source": "physx_scene_query", "overlap_detected": overlap}
    result = await PhysicsModule(client).overlap_report(make_meta(ModuleName.PHYSICS),
                                                       PhysicsOverlapReportRequest("/Subject", ("/Target",), 22))
    assert result.ok and result.data.overlap_detected is overlap
    assert client.calls[0][1]["max_hits"] == 22


@pytest.mark.asyncio
@pytest.mark.parametrize("raw", [{}, {"ok": True, "complete": True, "overlap_detected": False},
                                {"ok": True, "complete": True, "source": "physx_scene_query", "overlap_detected": None}])
async def test_legacy_or_malformed_responses_fail(raw):
    client = MockIsaacRestClient()
    client.responses["physics_overlap_report"] = raw
    result = await PhysicsModule(client).overlap_report(make_meta(ModuleName.PHYSICS),
                                                       PhysicsOverlapReportRequest("/Subject", ("/Target",)))
    assert not result.ok and result.error_code == "PHYSICS_OVERLAP_ERROR"


@pytest.mark.asyncio
async def test_empty_timeout_message_keeps_no_verdict_and_explains_failure():
    class TimeoutClient:
        async def physics_overlap_report(self, request):
            raise httpx.ReadTimeout("")

    result = await PhysicsModule(TimeoutClient()).overlap_report(make_meta(ModuleName.PHYSICS),
                                                               PhysicsOverlapReportRequest("/Subject", ("/Target",)))
    assert not result.ok and result.data is None
    assert "ReadTimeout" in result.message and "no verdict" in result.message
