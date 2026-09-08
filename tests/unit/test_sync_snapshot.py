"""scripts/sync_testbed_snapshot.py 단위 테스트."""
from __future__ import annotations

from pathlib import Path

import pytest

from scripts import sync_testbed_snapshot as sync_mod


def test_readme_meta_contains_required_fields(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "file_a.md").write_text("A", encoding="utf-8")

    dst = tmp_path / "dst"

    sync_mod.sync(src=src, dst=dst)

    readme = dst / "README.md"
    assert readme.exists()
    content = readme.read_text(encoding="utf-8")
    assert "원본" in content
    assert sync_mod.REDACTED_SOURCE_LABEL in content
    assert src.as_posix() not in content
    assert "복사 일시" in content
    assert "파일 개수" in content
    assert "sync_testbed_snapshot.py --src <testbed-docs-reference-dir>" in content
    assert sync_mod.SOURCE_ENV_VAR in content
    assert "읽기 전용" in content


def test_sync_replaces_destination_completely(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "new.md").write_text("new", encoding="utf-8")

    dst = tmp_path / "dst"
    dst.mkdir()
    (dst / "stale.md").write_text("stale", encoding="utf-8")

    sync_mod.sync(src=src, dst=dst)

    assert (dst / "new.md").exists()
    assert not (dst / "stale.md").exists(), "기존 파일은 삭제되어야 함"


def test_sync_preserves_subdirectories(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "sub" / "deep.md").write_text("deep", encoding="utf-8")

    dst = tmp_path / "dst"

    sync_mod.sync(src=src, dst=dst)

    assert (dst / "sub" / "deep.md").read_text(encoding="utf-8") == "deep"


def test_sync_requires_explicit_source_without_env(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv(sync_mod.SOURCE_ENV_VAR, raising=False)

    with pytest.raises(FileNotFoundError, match=sync_mod.SOURCE_ENV_VAR):
        sync_mod.sync(dst=tmp_path / "dst")


def test_sync_uses_env_source_when_src_is_omitted(tmp_path: Path, monkeypatch) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "from_env.md").write_text("env", encoding="utf-8")
    dst = tmp_path / "dst"
    monkeypatch.setenv(sync_mod.SOURCE_ENV_VAR, str(src))

    sync_mod.sync(dst=dst)

    assert (dst / "from_env.md").exists()


def test_sync_snapshot_script_docs_require_source_configuration() -> None:
    docs_path = Path(__file__).resolve().parents[2] / "scripts" / "CLAUDE.md"
    docs = docs_path.read_text(encoding="utf-8")

    assert "sync_testbed_snapshot.py --src <dir>" in docs
    assert sync_mod.SOURCE_ENV_VAR in docs
    assert "testbed-snapshot/" in docs
