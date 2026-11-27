"""Canceled Kit-loop work may publish diagnostics after the REST task finishes."""
import asyncio
from contextlib import suppress

import pytest

from omni.mycompany.validation_api.services.job_service import JobService


@pytest.mark.asyncio
async def test_late_cross_thread_partial_result_preserves_canceled_verdict():
    jobs = JobService()
    callbacks = []

    async def run(progress):
        callbacks.append(progress)
        progress(0.25)
        await asyncio.Event().wait()

    job_id = jobs.start_job(run)
    task = jobs._tasks[job_id]
    try:
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        jobs.cancel(job_id)
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)
        assert job_id not in jobs._tasks
        assert jobs.get_status(job_id)["result"] is None
        report = {"samples": [{"z": 0.1}], "passed": True, "subscriptions_released": True}
        await asyncio.to_thread(callbacks[0].publish_partial_result, report)
        report["samples"][0]["z"] = 999
        await asyncio.to_thread(callbacks[0], 1.0)
        await asyncio.sleep(0)
        state = jobs.get_status(job_id)
        assert state["status"] == "canceled" and state["progress"] == 0.25
        assert state["result"]["partial"] and not state["result"]["passed"]
        assert state["result"]["samples"] == [{"z": 0.1}]
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        jobs._cleanup_task.cancel()
        await jobs._cleanup_task


@pytest.mark.asyncio
async def test_late_partial_publication_cannot_overwrite_completed_result():
    jobs = JobService()
    callbacks = []

    async def run(progress):
        callbacks.append(progress)
        return {"final": True}

    job_id = jobs.start_job(run)
    task = jobs._tasks[job_id]
    try:
        await task
        callbacks[0].publish_partial_result({"old": True})
        callbacks[0](0.1)
        await asyncio.sleep(0)
        state = jobs.get_status(job_id)
        assert state["status"] == "done" and state["progress"] == 1.0
        assert state["result"] == {"final": True}
        assert job_id not in jobs._tasks
    finally:
        jobs._cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await jobs._cleanup_task
