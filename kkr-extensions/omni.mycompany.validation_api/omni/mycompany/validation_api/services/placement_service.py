"""Bounded, fingerprinted authoring of existing prims on measured supports.

All USD work, including rollback, runs without yielding on Kit's main loop.
Bounds are broad-phase evidence, not mesh contact or PhysX validation.
"""
from __future__ import annotations

from typing import Any

from .stage_service import _run_stage_read
from .placement_core import _place


class PlacementService:
    def __init__(self, jobs):
        self._jobs = jobs

    async def place_on_support(self, request: dict[str, Any]) -> dict[str, Any]:
        return await _run_stage_read(self._on_main(request))

    async def _on_main(self, request):
        import omni.timeline
        import omni.usd

        context = omni.usd.get_context()
        stage = context.get_stage()
        if stage is None:
            raise ValueError("No USD stage available")
        if not omni.timeline.get_timeline_interface().is_stopped():
            raise ValueError("Placement requires a stopped timeline; stop it explicitly first")
        if self._jobs.active_job_ids():
            raise ValueError("Placement refused while MCP jobs are pending or running")
        _, loaded, total = context.get_stage_loading_status()
        if total > 0 and loaded < total:
            raise ValueError("Placement refused while assets are loading")
        return _place(stage, request, str(context.get_stage_id()))
