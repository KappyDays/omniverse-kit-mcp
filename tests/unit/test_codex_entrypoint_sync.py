"""Codex-only instruction, skill, setup and workspace drift guards."""
import re
import tomllib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKSPACES = sorted((REPO / "workspaces").glob("*/instance-*"))
INVARIANTS = sorted((REPO / "docs/invariants").glob("*.md"))


def test_root_agents_owns_routing_and_path_walk():
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    plain = re.sub(r"\s+", " ", text.replace("`", ""))
    assert "Canonical instructions" in text
    assert "repo root to each target path" in plain
    assert "multiple paths, follow the union" in plain
    assert "Required pull-docs before work" in text
    assert "docs/runbooks/" in text
    assert all(path.name in text for path in INVARIANTS)
    assert not (REPO / "CLAUDE.md").exists()


def test_directory_instruction_owners_exist():
    expected = [
        "docs", "docs/references", "scripts", "setup", "tests", "scenarios",
        "kkr-extensions", "src/omniverse_kit_mcp", "src/omniverse_kit_mcp/tools",
        "src/omniverse_kit_mcp/modules", "src/omniverse_kit_mcp/scenario",
        "workspaces/isaac", "workspaces/usd-composer",
    ]
    for directory in expected:
        assert (REPO / directory / "AGENTS.md").is_file()
        assert not (REPO / directory / "CLAUDE.md").exists()


def test_agents_preserves_hard_rules_and_reporting():
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    for phrase in (
        "uv", "dataclass", "Pydantic", "stdin=subprocess.DEVNULL",
        "ISAAC_MCP_INSTANCE_ID", "Quiet Parent Contract", "explicitly asked",
        "files changed", "AGENTS.md files read", "pull-docs read", "runbooks read",
        "tests/checks run", "commands not run", "remaining risks",
    ):
        assert phrase in text, phrase


def test_workspace_configs_have_one_native_entry_and_no_legacy_launcher():
    assert len(WORKSPACES) == 4
    for workspace in WORKSPACES:
        config = tomllib.loads((workspace / ".codex/config.toml").read_text(encoding="utf-8"))
        assert len(config["mcp_servers"]) == 1
        assert "project_doc_fallback_filenames" not in config
        assert not (workspace / ".mcp.json").exists()
        assert not (workspace / "launch-codex.bat").exists()


def test_skills_have_one_owner_and_keep_explicit_invocation_policy():
    names = {
        "omniverse-asset-inventory-sync", "omniverse-docs-sweep",
        "omniverse-kit-extension-catalog-sync", "omniverse-mcp-tool-upgrade",
    }
    actual = {p.parent.name for p in (REPO / ".agents/skills").glob("*/SKILL.md")}
    assert actual == names
    for name in names:
        base = REPO / ".agents/skills" / name
        text = (base / "SKILL.md").read_text(encoding="utf-8")
        metadata = yaml.safe_load(text.split("---", 2)[1])
        assert metadata["name"] == name
        assert "CLAUDE.md" not in text and ".claude/" not in text
        assert "explicitly requests" in text
        policy = yaml.safe_load((base / "agents/openai.yaml").read_text(encoding="utf-8"))
        assert policy["policy"]["allow_implicit_invocation"] is False
        assert not (REPO / ".claude/skills" / name / "SKILL.md").exists()


def test_setup_preserves_user_configuration():
    text = (REPO / "setup/setup_omniverse_kit_mcp.ps1").read_text(encoding="utf-8")
    assert ".claude.json" not in text
    assert "Save-JsonFile" not in text
    assert r".codex\config.toml" in text
    assert "Never rewrite user/global agent configuration" in text
