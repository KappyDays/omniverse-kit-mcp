"""ProcessModule multi-app isolation tests (subprocess mocked).

All launch / kill / alive probes are monkeypatched so these tests run
without live Isaac Sim or USD Composer. Live end-to-end smoke lives in
scripts/verify_multi_app.py (Phase 7).
"""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.modules import process_module
from omniverse_kit_mcp.modules.process_module import ProcessModule, _prepare_launch_env


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    """Isolate from project-level .env so profile defaults apply cleanly.

    Chdir to tmp_path so pydantic-settings env_file=".env" doesn't find the
    project's .env (which sets Isaac-specific ISAAC_SIM_EXTRA_EXT_IDS that
    would leak into usd-composer cmd).
    """
    monkeypatch.chdir(tmp_path)
    # The original cases exercise Windows CIM/taskkill and DLL lookup.
    monkeypatch.setattr(process_module, "sys", SimpleNamespace(platform="win32"))
    for key in (
        "ISAAC_SIM_EXTRA_EXT_IDS",
        "ISAAC_SIM_BASE_URL",
        "ISAAC_SIM_KIT_EXE",
        "ISAAC_SIM_KIT_FILE",
        "ISAAC_MCP_APP_PROFILE",
        "ISAAC_MCP_INSTANCE_ID",
    ):
        monkeypatch.delenv(key, raising=False)


def _module_for(profile: str, instance: int) -> ProcessModule:
    os.environ["ISAAC_MCP_APP_PROFILE"] = profile
    os.environ["ISAAC_MCP_INSTANCE_ID"] = str(instance)
    try:
        cfg = AppConfig()
    finally:
        os.environ.pop("ISAAC_MCP_APP_PROFILE", None)
        os.environ.pop("ISAAC_MCP_INSTANCE_ID", None)
    return ProcessModule(cfg.isaac_sim_process)


async def _async_none():
    return None


async def _async_true():
    return True


async def _async_false():
    return False


# --- Port flag injection --------------------------------------------------


@pytest.mark.asyncio
async def test_isaac_instance_1_cmd_has_port_8111_and_ext_folder(monkeypatch):
    module = _module_for("isaac-sim", 1)
    captured: list[list[str]] = []

    def fake_popen(cmd, **kwargs):
        captured.append(cmd)
        fake = MagicMock()
        fake.pid = int("11111")
        return fake

    async def fake_alive(self):
        return False

    async def fake_health(self):
        return True

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", fake_alive)
    monkeypatch.setattr(ProcessModule, "_check_health", fake_health)
    monkeypatch.setattr(ProcessModule, "_resolve_port_process_info", lambda self: _async_none())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    await module.start()

    cmd = captured[0]
    assert any("port=8111" in arg for arg in cmd), f"port flag missing: {cmd}"
    assert any("host=127.0.0.1" in arg for arg in cmd), f"loopback host guard missing: {cmd}"
    assert "--ext-folder" in cmd, f"--ext-folder missing: {cmd}"
    assert "omni.mycompany.validation_api" in cmd, f"--enable validation_api missing: {cmd}"


@pytest.mark.asyncio
async def test_usd_composer_instance_1_cmd_has_port_8114(monkeypatch):
    module = _module_for("usd-composer", 1)
    captured: list[list[str]] = []

    def fake_popen(cmd, **kwargs):
        captured.append(cmd)
        fake = MagicMock()
        fake.pid = int("22221")
        return fake

    async def fake_alive(self):
        return False

    async def fake_health(self):
        return True

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", fake_alive)
    monkeypatch.setattr(ProcessModule, "_check_health", fake_health)
    monkeypatch.setattr(ProcessModule, "_resolve_port_process_info", lambda self: _async_none())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    await module.start()

    cmd = captured[0]
    assert any("port=8114" in arg for arg in cmd)
    assert any("host=127.0.0.1" in arg for arg in cmd)
    assert any("kkr_usd_composer.kit" in arg for arg in cmd), (
        f"USD Composer kit file missing: {cmd}"
    )
    assert not any("omni.anim.graph.bundle" in arg for arg in cmd), (
        f"Isaac anim.graph leaked into usd-composer cmd: {cmd}"
    )


# --- ROS env only for isaac profile ---------------------------------------


@pytest.mark.asyncio
async def test_isaac_profile_sets_ros_env(monkeypatch):
    module = _module_for("isaac-sim", 1)
    captured_env: dict = {}

    def fake_popen(cmd, env=None, **kwargs):
        captured_env.update(env or {})
        fake = MagicMock()
        fake.pid = int("11112")
        return fake

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", lambda self: _async_false())
    monkeypatch.setattr(ProcessModule, "_check_health", lambda self: _async_true())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    await module.start()
    assert captured_env.get("ROS_DISTRO") == "humble"
    assert captured_env.get("RMW_IMPLEMENTATION") == "rmw_fastrtps_cpp"


@pytest.mark.asyncio
async def test_isaac_profile_prefers_ros2_core_lib_for_isaac_6(monkeypatch, tmp_path):
    root = tmp_path / "isaac-sim-6"
    kit_exe = root / "kit" / "kit.exe"
    kit_file = root / "apps" / "isaacsim.exp.full.kit"
    ros_core_lib = root / "exts" / "isaacsim.ros2.core" / "humble" / "lib"
    ros_bridge_lib = root / "exts" / "isaacsim.ros2.bridge" / "humble" / "lib"
    kit_exe.parent.mkdir(parents=True)
    kit_file.parent.mkdir(parents=True)
    ros_core_lib.mkdir(parents=True)
    ros_bridge_lib.mkdir(parents=True)
    kit_exe.write_text("", encoding="utf-8")
    kit_file.write_text("", encoding="utf-8")

    monkeypatch.setenv("ISAAC_SIM_KIT_EXE", kit_exe.as_posix())
    monkeypatch.setenv("ISAAC_SIM_KIT_FILE", kit_file.as_posix())

    module = _module_for("isaac-sim", 1)
    captured_env: dict = {}

    def fake_popen(cmd, env=None, **kwargs):
        captured_env.update(env or {})
        fake = MagicMock()
        fake.pid = int("11113")
        return fake

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", lambda self: _async_false())
    monkeypatch.setattr(ProcessModule, "_check_health", lambda self: _async_true())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    await module.start()
    path_parts = captured_env.get("PATH", "").split(os.pathsep)
    assert str(ros_core_lib) in path_parts
    assert str(ros_bridge_lib) not in path_parts


@pytest.mark.skipif(os.name != "nt", reason="Windows ROS DLL search order")
def test_bundled_windows_ros_precedes_unrelated_dlls_and_preserves_overlay(monkeypatch, tmp_path):
    root = tmp_path / "isaac"
    lib = root / "exts" / "isaacsim.ros2.core" / "humble" / "lib"
    lib.mkdir(parents=True)
    monkeypatch.delenv("ROS_DISTRO", raising=False)
    monkeypatch.setenv("ISAAC_SIM_KIT_EXE", str(root / "kit/kit.exe"))
    monkeypatch.setenv("PATH", f"other-dlls{os.pathsep}{lib}")
    monkeypatch.setenv("AMENT_PREFIX_PATH", f"overlay{os.pathsep}")
    env = _prepare_launch_env(AppConfig().isaac_sim_process)
    assert env["PATH"].split(os.pathsep) == [str(lib), "other-dlls"]
    assert env["AMENT_PREFIX_PATH"].split(os.pathsep) == ["overlay", str(lib.parent)]


@pytest.mark.parametrize("extension", ["isaacsim.ros2.core", "isaacsim.ros2.bridge"])
def test_relative_install_ros_path_survives_checker_working_directory(monkeypatch, tmp_path, extension):
    root = tmp_path / "install"
    library = root / "exts" / extension / "jazzy" / "lib"
    checker_cwd = root / "exts" / extension / "bin"
    library.mkdir(parents=True)
    checker_cwd.mkdir(parents=True)
    monkeypatch.setenv("ISAAC_SIM_KIT_EXE", "install/kit/kit.exe")
    monkeypatch.setenv("ROS_DISTRO", "jazzy")
    monkeypatch.setenv("RMW_IMPLEMENTATION", "rmw_zenoh_cpp")
    monkeypatch.setenv("PATH", "existing-path")

    env = _prepare_launch_env(AppConfig().isaac_sim_process)
    monkeypatch.chdir(checker_cwd)
    added_path = Path(env["PATH"].split(os.pathsep)[-1])
    assert added_path.is_absolute() and added_path == library and added_path.is_dir()
    assert env["ROS_DISTRO"] == "jazzy"
    assert env["RMW_IMPLEMENTATION"] == "rmw_zenoh_cpp"
    assert env["PATH"].startswith("existing-path" + os.pathsep)
    assert os.environ["PATH"] == "existing-path"


@pytest.mark.asyncio
async def test_usd_composer_profile_skips_ros_env(monkeypatch):
    monkeypatch.delenv("ROS_DISTRO", raising=False)
    monkeypatch.delenv("RMW_IMPLEMENTATION", raising=False)

    module = _module_for("usd-composer", 1)
    captured_env: dict = {}

    def fake_popen(cmd, env=None, **kwargs):
        captured_env.update(env or {})
        fake = MagicMock()
        fake.pid = int("22224")
        return fake

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", lambda self: _async_false())
    monkeypatch.setattr(ProcessModule, "_check_health", lambda self: _async_true())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    await module.start()
    assert "ROS_DISTRO" not in captured_env, (
        f"usd-composer should not set ROS_DISTRO (got {captured_env.get('ROS_DISTRO')!r})"
    )


# --- PID + CommandLine scoping -------------------------------------------


@pytest.mark.asyncio
async def test_resolve_instance_pid_matches_port_string(monkeypatch):
    module = _module_for("isaac-sim", 2)
    isaac_cmd = (
        "C:/IsaacSim/kit/kit.exe "
        "C:/IsaacSim/apps/isaacsim.exp.full.kit "
        "--/exts/omni.services.transport.server.http/port=8112"
    )

    def fake_run(cmd, **kwargs):
        r = MagicMock()
        r.stdout = (
            '{"ProcessId":33344,"CommandLine":"'
            + isaac_cmd.replace("\\", "\\\\").replace('"', '\\"')
            + '"}'
        )
        r.returncode = 0
        return r

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", fake_run)
    pid = await module._resolve_instance_pid()
    assert pid == 33344


@pytest.mark.asyncio
async def test_usd_composer_does_not_attach_to_isaac_process_on_same_port(monkeypatch):
    module = _module_for("usd-composer", 2)
    isaac_cmd = (
        "C:/IsaacSim/kit/kit.exe "
        "C:/IsaacSim/apps/isaacsim.exp.full.kit "
        "--/exts/omni.services.transport.server.http/port=8115"
    )
    runs: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        runs.append(cmd)
        r = MagicMock()
        r.returncode = 0
        joined = " ".join(cmd)
        if "ConvertTo-Json" in joined:
            r.stdout = (
                '{"ProcessId":44455,"CommandLine":"'
                + isaac_cmd.replace("\\", "\\\\").replace('"', '\\"')
                + '"}'
            )
        else:
            r.stdout = ""
        return r

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", fake_run)
    monkeypatch.setattr(ProcessModule, "_check_health", lambda self: _async_true())
    monkeypatch.setattr(
        "omniverse_kit_mcp.modules.process_module.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("must not spawn on app profile mismatch"),
    )

    result = await module.start()

    assert result["ok"] is False
    assert result["status"] == "app_profile_mismatch"
    assert result["error_code"] == "APP_PROFILE_MISMATCH"
    assert result["pid"] == 44455
    assert "isaacsim.exp.full.kit" in result["actual_kit_file"]


@pytest.mark.asyncio
async def test_resolve_instance_pid_returns_none_when_empty(monkeypatch):
    module = _module_for("isaac-sim", 2)

    def fake_run(cmd, **kwargs):
        r = MagicMock()
        r.stdout = ""
        r.returncode = 0
        return r

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", fake_run)
    pid = await module._resolve_instance_pid()
    assert pid is None


@pytest.mark.asyncio
async def test_list_kit_instances_requires_matching_profile_for_this_instance(monkeypatch):
    module = _module_for("usd-composer", 2)
    payload = (
        '[{"ProcessId":44455,"CommandLine":"'
        "C:/IsaacSim/kit/kit.exe C:/IsaacSim/apps/isaacsim.exp.full.kit "
        '--/exts/omni.services.transport.server.http/port=8115",'
        '"StartTimeUtc":"2026-06-17T00:00:00.0000000Z"},'
        '{"ProcessId":44456,"CommandLine":"'
        "C:/USDComposer/kit/kit.exe C:/USDComposer/apps/kkr_usd_composer.kit "
        '--/exts/omni.services.transport.server.http/port=8115",'
        '"StartTimeUtc":"2026-06-17T00:00:01.0000000Z"}]'
    )

    def fake_run(cmd, **kwargs):
        r = MagicMock()
        r.returncode = 0
        r.stdout = payload
        return r

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", fake_run)

    result = await module.list_kit_instances()

    assert result["ok"] is True
    by_pid = {item["pid"]: item for item in result["instances"]}
    assert by_pid[44455]["is_this_mcp_instance"] is False
    assert by_pid[44455]["profile_matches"] is False
    assert by_pid[44456]["is_this_mcp_instance"] is True
    assert by_pid[44456]["profile_matches"] is True


@pytest.mark.asyncio
async def test_stop_uses_pid_not_imagename(monkeypatch):
    module = _module_for("isaac-sim", 2)
    module._process = MagicMock()
    module._process.pid = int("55512")
    captured: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        captured.append(cmd)
        r = MagicMock()
        r.stdout = ""
        r.returncode = 0
        return r

    call_count = {"alive": 0}

    async def fake_alive(self):
        call_count["alive"] += 1
        return call_count["alive"] == 1

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", fake_run)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", fake_alive)
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    result = await module.stop()
    assert result["ok"] is True
    assert result.get("pid") == 55512

    pid_kills = [c for c in captured if "/PID" in c and "55512" in c]
    assert pid_kills, f"expected taskkill /PID 55512; got {captured}"

    image_kills = [c for c in captured if "/IM" in c and "kit.exe" in c]
    assert not image_kills, (
        f"must not taskkill /IM kit.exe (would kill other instances); got {captured}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("processes", ["kit", "hub", "kit hub", ""])
async def test_hub_cleanup_preserves_running_processes_and_their_files(monkeypatch, processes):
    module = _module_for("usd-composer", 1)
    cleanup = MagicMock()

    def list_processes(cmd, **kwargs):
        assert cmd[0] == "powershell.exe"
        assert "'kit','hub'" in cmd[-1]
        assert kwargs["check"]
        return MagicMock(stdout="".join(f"{i}\n" for i, _ in enumerate(processes.split(), 1)))

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", list_processes)
    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module._cleanup_hub_temp_files", cleanup)
    await module._cleanup_orphan_hub()
    assert cleanup.call_count == (0 if processes else 1)


@pytest.mark.asyncio
async def test_hub_cleanup_preserves_files_if_process_query_fails(monkeypatch):
    import subprocess

    module = _module_for("isaac-sim", 1)
    query = MagicMock(side_effect=subprocess.CalledProcessError(1, "powershell.exe"))
    cleanup = MagicMock()
    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.run", query)
    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module._cleanup_hub_temp_files", cleanup)
    await module._cleanup_orphan_hub()
    query.assert_called_once()
    cleanup.assert_not_called()


# --- Response payload includes profile + instance identifiers ------------


@pytest.mark.asyncio
async def test_start_response_includes_profile_and_instance(monkeypatch):
    module = _module_for("usd-composer", 2)

    def fake_popen(cmd, **kwargs):
        fake = MagicMock()
        fake.pid = int("77777")
        return fake

    monkeypatch.setattr("omniverse_kit_mcp.modules.process_module.subprocess.Popen", fake_popen)
    monkeypatch.setattr(ProcessModule, "_is_process_alive", lambda self: _async_false())
    monkeypatch.setattr(ProcessModule, "_check_health", lambda self: _async_true())
    monkeypatch.setattr(ProcessModule, "_cleanup_orphan_hub", lambda self: _async_none())

    result = await module.start()
    assert result["ok"] is True
    assert result["app_profile"] == "usd-composer"
    assert result["instance_id"] == 2
    assert result["ext_port"] == 8115
    assert result["pid"] == 77777



def test_linux_ros_keeps_existing_loader_path_and_does_not_change_path(monkeypatch, tmp_path):
    monkeypatch.setattr(process_module.sys, "platform", "linux")
    monkeypatch.setenv("ROS_DISTRO", "jazzy")
    monkeypatch.setenv("RMW_IMPLEMENTATION", "rmw_custom")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/test/preinstalled")
    monkeypatch.setenv("PATH", "/test/bin")
    kit_exe = tmp_path / "kit" / "kit"
    ros_dir = tmp_path / "exts" / "isaacsim.ros2.core" / "jazzy" / "lib"
    ros_dir.mkdir(parents=True)
    monkeypatch.setenv("ISAAC_SIM_KIT_EXE", str(kit_exe))
    config = AppConfig().isaac_sim_process

    env = _prepare_launch_env(config)

    assert env["PATH"] == "/test/bin"
    assert env["LD_LIBRARY_PATH"].split(os.pathsep) == ["/test/preinstalled", str(ros_dir)]
    assert env["RMW_IMPLEMENTATION"] == "rmw_custom"
    monkeypatch.setenv("LD_LIBRARY_PATH", env["LD_LIBRARY_PATH"])
    assert _prepare_launch_env(config)["LD_LIBRARY_PATH"] == env["LD_LIBRARY_PATH"]


@pytest.mark.asyncio
async def test_linux_recovers_only_matching_kit_identity_and_stops_owned_process(monkeypatch):
    monkeypatch.setattr(process_module.sys, "platform", "linux")
    module = _module_for("isaac-sim", 2)
    port_flag = "--/exts/omni.services.transport.server.http/port=8112"
    expected = module._expected_kit_file_name()
    wrong_arg = {"ProcessId": 301, "Argv": ["kit", expected, "--other-port=8112"]}
    right = {"ProcessId": 302, "Argv": ["kit", "/path with spaces/" + expected, port_flag]}
    other_profile = {"ProcessId": 303, "Argv": ["kit", "another.kit", port_flag]}
    rows = [wrong_arg, right]
    monkeypatch.setattr(module, "_query_kit_process_rows", lambda **kwargs: rows)

    assert await module._resolve_instance_pid() == 302
    rows[:] = [wrong_arg, other_profile]
    assert await module._resolve_instance_pid() is None
    rows[:] = [{"ProcessId": 304, "Argv": ["kit", "--load", expected, port_flag]}]
    assert await module._resolve_instance_pid() is None
    rows[:] = [{"ProcessId": 305, "Argv": ["kit", expected, port_flag, port_flag + "0"]}]
    assert await module._resolve_instance_pid() is None

    proc = MagicMock()
    proc.pid = right["ProcessId"]
    proc.poll.side_effect = [None, 0]
    module._process = proc
    monkeypatch.setattr(process_module.asyncio, "sleep", lambda *_: _async_none())
    result = await module.stop()
    assert result["ok"] and result["pid"] == 302 and result["status"] == "stopped"
    proc.terminate.assert_called_once_with()


@pytest.mark.skipif(sys.platform != "linux", reason="requires procfs and Linux pidfds")
def test_linux_recovered_stop_rechecks_identity_before_signalling(monkeypatch, tmp_path):
    monkeypatch.setattr(process_module.sys, "platform", "linux")
    executable = tmp_path / "kit"
    shutil.copy2(sys.executable, executable)
    experience = tmp_path / "scratch experience.kit"
    experience.write_text("import time\nprint('ready', flush=True)\ntime.sleep(60)\n", encoding="utf-8")
    with subprocess.Popen([
        executable, experience, "--/exts/omni.services.transport.server.http/port=8112",
    ], stdout=subprocess.PIPE) as child:
        try:
            # The exec transition can briefly expose an empty /proc/<pid>/cmdline.
            assert child.stdout is not None
            assert select.select([child.stdout], [], [], 10)[0]
            assert child.stdout.readline() == b"ready\n"
            with pytest.raises(ProcessLookupError):
                process_module._terminate_linux_kit(child.pid, "other.kit", 8112)
            with pytest.raises(ProcessLookupError):
                process_module._terminate_linux_kit(child.pid, experience.name, 8111)
            assert child.poll() is None
            process_module._terminate_linux_kit(child.pid, experience.name, 8112)
            assert child.wait(timeout=5) == -process_module.signal.SIGTERM
        finally:
            child.kill()



@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("http_status", "body", "expected"),
    [
        (200, '{"app_ready": false}', False),
        (200, '{"app_ready": null}', False),
        (200, '{"app_ready": 1}', False),
        (200, '{"app_ready": true}', True),
        (200, '{"ok": true}', True),
        (200, "legacy health check", True),
        (503, '{"app_ready": true}', False),
    ],
)
async def test_health_waits_for_native_app_when_reported(monkeypatch, http_status, body, expected):
    module = _module_for("isaac-sim", 2)
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(http_status, text=body))
    monkeypatch.setattr(
        process_module.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    assert await module._check_health() is expected
