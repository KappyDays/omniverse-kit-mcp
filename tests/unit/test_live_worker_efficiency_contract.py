"""Drift guards for the bounded root-parent/live-worker operating model."""

from pathlib import Path


REPO = Path(__file__).resolve().parents[2]


def _text(relative_path: str) -> str:
    return (REPO / relative_path).read_text(encoding="utf-8")


def test_live_worker_contract_has_bounded_dispatch_and_result_envelopes():
    text = _text("docs/invariants/live-worker-coordination.md")

    assert "## Bounded dispatch contract" in text
    assert "## Compact completion result" in text
    assert "source revision or dirty-tree boundary" in text
    assert "parent_action_required" in text
    assert "Omit raw logs, full UI trees" in text


def test_live_worker_contract_recovers_fail_closed_after_compaction():
    text = _text("docs/invariants/live-worker-coordination.md")

    assert "## Compaction and tool-exposure recovery" in text
    assert "actual `mcp_runtime_info` call" in text
    assert "stop fail-closed" in text
    assert "shell launch, ad-hoc REST client" in text


def test_ui_contract_prefers_existing_bounded_tools():
    text = _text("docs/invariants/ui-invoke.md")

    assert "## Bounded UI validation" in text
    assert "extension_ui_run_and_wait" in text
    assert "Read `extension_get_ui_tree` once" in text
    assert "Arrange→Act→Assert→Cleanup" in text


def test_active_windows_host_lock_has_safe_static_verification_route():
    text = _text("scripts/CLAUDE.md")

    assert "**Windows active-host lock**" in text
    assert "uv lock --check" in text
    assert "uv run --no-sync <command>" in text
    assert "Do not stop another host" in text


def test_task_gateway_routes_to_recipes_without_embedding_probe_commands():
    gateway = _text("docs/mcp-usage-guide.md")
    scenario = _text("docs/invariants/scenario-validation.md")

    for relative in (
        "references/mcp-workflow-recipes.md",
        "references/scenario-proof-recipes.md",
    ):
        assert f"]({relative}" in gateway
        assert (REPO / "docs" / relative).is_file()
    assert "../references/scenario-proof-recipes.md" in scenario
    assert "--expect-live-diagnostic-field" not in gateway
    assert "--expect-live-diagnostic-field" not in scenario
    # Detailed CLI/selector checks remain in test_doc_references.py against
    # the linked, current recipes; removing those recipes is not a shortcut.
    assert "--expect-live-diagnostic-field" in _text(
        "docs/references/mcp-workflow-recipes.md"
    )


def test_scratch_helper_authority_does_not_imply_product_or_acceptance_edits():
    text = _text("docs/invariants/live-worker-coordination.md")

    assert "omission means no helper-edit authority" in text
    assert "bounded scratch-helper edits at named paths" in text
    for boundary in (
        "product-source edits",
        "shared configuration changes",
        "acceptance-threshold changes",
        "another instance's process control",
        "promotion of diagnostic runs to acceptance",
    ):
        assert boundary in text


def test_visual_gateway_preserves_final_review_without_universal_layout_recipe():
    visual = _text("docs/invariants/visual-validation.md")
    scenario = _text("docs/invariants/scenario-validation.md")
    root = _text("CLAUDE.md")

    assert "inspect each final acceptance image" in root
    assert "[visual validation](visual-validation.md)" in scenario
    assert "inspect each final acceptance PNG" in " ".join(visual.split())
    assert "../references/scene-layout-examples.md" in visual
    assert "ConveyorBelt_A06" not in visual
    assert "_lower_loop_to_target_belt_z" not in visual
    assert "0.40 to 0.70" in _text("docs/references/scene-layout-examples.md")
