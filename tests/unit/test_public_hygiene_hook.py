"""The installed hook must inspect committed bytes even after worktree cleanup."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_hook_blocks_staged_environment_file_after_worktree_removal(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {**os.environ, "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]}

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=repo, env=env, capture_output=True, text=True,
            check=False, stdin=subprocess.DEVNULL, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

    assert git("init").returncode == 0
    assert git("config", "user.name", "Test User").returncode == 0
    assert git("config", "user.email", "test@example.invalid").returncode == 0
    spec = importlib.util.spec_from_file_location("hook_installer", ROOT / "scripts/install_pre_commit_hook.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    hook = repo / ".git/hooks/pre-commit"
    module.PROJECT_ROOT = repo
    module.HOOK = hook
    assert module.install() == 0
    assert b"\r\n" not in hook.read_bytes()
    (repo / "scripts").mkdir()
    shutil.copyfile(ROOT / "scripts/review_public_hygiene.py", repo / "scripts/review_public_hygiene.py")
    local_env = repo / ".env"
    local_env.write_text("PLACEHOLDER=fixture\n", encoding="utf-8")
    assert git("add", "--", ".env").returncode == 0
    local_env.unlink()
    attempt = git("-c", "commit.gpgsign=false", "commit", "-m", "fixture")
    assert attempt.returncode != 0
    assert "Public-hygiene check failed" in attempt.stdout + attempt.stderr
    assert git("rev-parse", "--verify", "HEAD").returncode != 0

    assert git("rm", "--cached", "--", ".env").returncode == 0
    (repo / "README.md").write_text("Public example\n", encoding="utf-8")
    assert git("add", "--", "README.md").returncode == 0
    clean_commit = git("-c", "commit.gpgsign=false", "commit", "-m", "public fixture")
    assert clean_commit.returncode == 0, clean_commit.stdout + clean_commit.stderr
    assert git("rev-parse", "--verify", "HEAD").returncode == 0
