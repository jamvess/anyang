"""Self-review fixes of PR #169 (specs/features/exam-prep/ingestion-retry.md §2.3): a step retry
always starts a fresh run, the reset never leaves a step that nothing runs, and a failed stars
step is visible (so S11 offers "ลองใหม่") even when it is not shown as its own row."""

import asyncio

from app.services.ingestion import IngestionRunner, ingestion_view
from tests.unit.test_ingestion_pipeline import THAI_PAGE, World, demo_world
from tests.unit.test_ingestion_retry_runner import steps


async def test_CM07_retry_steps_waits_for_a_run_that_is_finishing_and_starts_a_new_one():
    world = demo_world()
    await world.run()
    world.store.add_job(world.prep, "topics", "failed")
    world.store.add_job(world.prep, "stars", "queued")
    runner = IngestionRunner(world.deps)
    gate = asyncio.Event()

    async def finishing() -> None:
        await gate.wait()

    old = asyncio.create_task(finishing())
    runner._tasks[world.prep] = old

    retry = asyncio.create_task(runner.retry_steps(world.prep))
    await asyncio.sleep(0.01)
    assert not retry.done()  # waits for the finishing run before resetting
    gate.set()
    await asyncio.wait_for(retry, timeout=5)

    assert steps(world) == {"topics": "queued", "stars": "queued"}
    new = runner._tasks[world.prep]
    assert new is not old
    new.cancel()
    await asyncio.gather(new, return_exceptions=True)


async def test_CM07_the_reset_writes_stars_before_topics():
    world = demo_world()
    await world.run()
    world.store.add_job(world.prep, "topics", "failed")
    world.store.add_job(world.prep, "stars", "failed")
    order: list[str] = []
    real = world.store.set_job

    def spy(**kwargs):
        order.append(kwargs["stage"])
        return real(**kwargs)

    world.store.set_job = spy  # type: ignore[method-assign]
    await IngestionRunner(world.deps)._restart_steps(world.prep)

    assert order == ["stars", "topics"]


def test_CM07_with_no_past_exam_a_failed_stars_step_shows_on_the_topics_step():
    world = World({})
    world.add("sheet-01.pdf", "sheet", [THAI_PAGE], status="ready")
    world.store.add_job(world.prep, "topics", "done")
    world.store.add_job(world.prep, "stars", "failed")
    snapshot = world.store.reader_for(world.store.prep_tenant(world.prep)).snapshot(world.prep)

    view = ingestion_view(snapshot)

    assert len(view.steps) == 2  # notes and topics: no past exam, so no stars row
    assert view.steps[1].status == "failed"
    assert view.scope_ready is False
