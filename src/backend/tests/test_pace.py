"""Traffic light rule (ADR-012), without a database."""

from datetime import date, timedelta

import pytest

from app.journey import TeacherCase, build_journey
from app.pace import (
    MIN_FINISHED_CASES,
    PaceThresholds,
    finished_task_days,
    pace_for,
    pace_thresholds,
    slow_task_name,
    with_pace,
)
from app.schemas import Journey, JourneyPhase, JourneyTask

START = date(2026, 1, 1)
USUAL = PaceThresholds(slow_after_days=30, stalled_after_days=60)


def make_task(task_id: int, days: int | None = None, **changes: object) -> JourneyTask:
    """A required task, finished `days` after the start of the case (None: still pending)."""
    fields = {
        "id": task_id,
        "name": f"Tarea {task_id}",
        "description": None,
        "order": task_id,
        "is_required": True,
        "is_milestone": False,
        "requires_validation": False,
        "is_final": False,
        "is_extra": False,
        "is_archived": False,
        "progress_id": None,
        "progress_status": None if days is None else "completada",
        "completed_at": None if days is None else START + timedelta(days=days),
        "note": None,
    }
    return JourneyTask(**(fields | changes))


def make_phase(phase_id: int, *tasks: JourneyTask) -> JourneyPhase:
    return JourneyPhase(
        id=phase_id,
        name=f"Fase {phase_id}",
        order=phase_id,
        is_archived=False,
        tasks=list(tasks),
    )


def journey_after(
    days: int,
    phases: list[JourneyPhase],
    thresholds: dict[int, PaceThresholds | None],
    status: str = "activa",
) -> Journey:
    case = TeacherCase(1, "PN-TEST22", "Primaria", status, START, START, 1)
    today = START + timedelta(days=days)
    return with_pace(build_journey(case, phases, today), thresholds, today)


@pytest.mark.parametrize(
    ("days", "expected"),
    [(30, "on_track"), (31, "slow"), (60, "slow"), (61, "stalled")],
)
def test_pace_changes_only_after_passing_each_threshold(
    days: int, expected: str
) -> None:
    assert pace_for(days, USUAL) == expected


def test_thresholds_are_the_75th_and_90th_percentiles() -> None:
    # Same as percentile_cont(0.75) and percentile_cont(0.90) over 0..20.
    assert pace_thresholds(list(range(21))) == PaceThresholds(15, 18)


def test_too_few_finished_cases_give_no_thresholds() -> None:
    assert pace_thresholds([10] * (MIN_FINISHED_CASES - 1)) is None
    assert pace_thresholds([10] * MIN_FINISHED_CASES) is not None


def test_days_count_from_the_start_of_the_phase_not_from_the_previous_task() -> None:
    phases = [
        make_phase(1, make_task(1, days=10), make_task(2, days=25)),
        make_phase(2, make_task(3, days=40), make_task(4)),
    ]

    days = {task.id: days for task, days in finished_task_days(phases, START)}

    assert days == {1: 10, 2: 25, 3: 15}


def test_tasks_out_of_order_or_of_unstarted_phases_do_not_add_history() -> None:
    phases = [
        make_phase(1, make_task(1, days=-3), make_task(2)),
        make_phase(2, make_task(3, days=40)),
    ]

    assert list(finished_task_days(phases, START)) == []


def test_journey_takes_the_pace_of_its_worst_pending_task() -> None:
    phases = [make_phase(1, make_task(1), make_task(2)), make_phase(2, make_task(3))]
    thresholds = {1: PaceThresholds(90, 120), 2: USUAL, 3: PaceThresholds(1, 2)}

    journey = journey_after(45, phases, thresholds)

    assert [task.pace for task in journey.phases[0].tasks] == ["on_track", "slow"]
    assert journey.phases[1].tasks[0].pace is None
    assert journey.pace == "slow"


def test_task_without_history_has_no_colour_and_does_not_count() -> None:
    phases = [make_phase(1, make_task(1), make_task(2))]

    assert journey_after(70, phases, {1: None, 2: USUAL}).pace == "stalled"
    assert journey_after(70, phases, {1: None}).pace is None


def test_work_handed_in_waits_for_the_team_and_a_rejection_counts_again() -> None:
    handed_in = make_task(1, days=5, is_final=True, requires_validation=True)
    rejected = make_task(2, days=5, progress_status="rechazada")
    thresholds = {1: USUAL, 2: USUAL}

    waiting = journey_after(70, [make_phase(1, handed_in)], thresholds)
    assert (waiting.pace, waiting.phases[0].tasks[0].pace) == ("on_track", None)

    sent_back = journey_after(70, [make_phase(1, rejected)], thresholds)
    assert sent_back.pace == "stalled"


def test_extra_and_optional_tasks_never_raise_the_alert() -> None:
    phases = [
        make_phase(
            1,
            make_task(1),
            make_task(2, is_extra=True),
            make_task(3, is_required=False),
        )
    ]

    journey = journey_after(
        70, phases, {1: PaceThresholds(90, 120), 2: USUAL, 3: USUAL}
    )

    assert journey.pace == "on_track"


@pytest.mark.parametrize("status", ["pausada", "abandono", "trabajando"])
def test_only_active_cases_have_a_pace(status: str) -> None:
    phases = [make_phase(1, make_task(1))]

    assert journey_after(70, phases, {1: USUAL}, status).pace is None


def test_slow_task_name_is_the_worst_pending_task() -> None:
    phases = [make_phase(1, make_task(1), make_task(2), make_task(3))]
    thresholds = {1: PaceThresholds(50, 120), 2: USUAL, 3: USUAL}

    assert slow_task_name(journey_after(70, phases, thresholds)) == "Tarea 2"
    assert slow_task_name(journey_after(40, phases, thresholds)) == "Tarea 2"


def test_there_is_no_slow_task_name_without_an_alert() -> None:
    phases = [make_phase(1, make_task(1))]

    assert slow_task_name(journey_after(10, phases, {1: USUAL})) is None
    assert slow_task_name(journey_after(70, phases, {1: None})) is None
