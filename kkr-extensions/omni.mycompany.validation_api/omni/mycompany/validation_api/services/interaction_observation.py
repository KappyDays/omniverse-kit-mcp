"""MCP job adapter for the independent PhysX interaction observer."""
from .stage_service import _run_stage_read
from .interaction_core import InteractionObservation, _observe_on_main


def start_observation(request, jobs):
    # Reject invalid numeric options before allocating a job.
    InteractionObservation(request)

    async def run(progress):
        return await _run_stage_read(_observe_on_main(request, progress))

    return {"job_id": jobs.start_job(run), "status": "pending"}


