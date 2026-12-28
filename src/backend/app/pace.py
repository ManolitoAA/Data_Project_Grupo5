"""Traffic light rule (ADR-012): how long each pending task is taking compared with past teachers.

Pure functions over already-loaded data. The phase and the journey take the pace of their worst task.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from statistics import quantiles

from app.journey import (
    counts_towards_phase,
    days_since,
    is_task_done,
    with_phase_states,
)
from app.schemas import Journey, JourneyPhase, JourneyTask, Pace

# "3 out of 4 teachers finish it sooner" and "9 out of 10 finish it sooner".
SLOW_PERCENTILE = 75
STALLED_PERCENTILE = 90
# ADR-005: with fewer finished cases the percentiles are not reliable, so there is no colour.
MIN_FINISHED_CASES = 20

SEVERITY: list[Pace] = ["on_track", "slow", "stalled"]


@dataclass(frozen=True)
class PaceThresholds:
    slow_after_days: float
    stalled_after_days: float


def finished_task_days(
    phases: list[JourneyPhase], case_start: date
) -> Iterator[tuple[JourneyTask, int]]:
    """Days from the start of its phase to each finished task. Dates out of order are skipped."""
    for phase in with_phase_states(phases, case_start):
        if phase.started_at is None:
            continue
        for task in phase.tasks:
            if not (counts_towards_phase(task) and is_task_done(task)):
                continue
            days = (task.completed_at - phase.started_at).days
            if days >= 0:
                yield task, days


def pace_thresholds(finished_days: list[int]) -> PaceThresholds | None:
    if len(finished_days) < MIN_FINISHED_CASES:
        return None
    # "inclusive" gives the same result as percentile_cont in PostgreSQL.
    percentiles = quantiles(finished_days, n=100, method="inclusive")
    return PaceThresholds(
        slow_after_days=percentiles[SLOW_PERCENTILE - 1],
        stalled_after_days=percentiles[STALLED_PERCENTILE - 1],
    )


def pace_for(days: int, thresholds: PaceThresholds | None) -> Pace | None:
    if thresholds is None:
        return None
    if days > thresholds.stalled_after_days:
        return "stalled"
    if days > thresholds.slow_after_days:
        return "slow"
    return "on_track"


def is_waiting_for_teacher(task: JourneyTask) -> bool:
    # A task she has already handed in waits for the team, so it never makes her look slow.
    return counts_towards_phase(task) and task.progress_status in (None, "rechazada")


def days_with_teacher(task: JourneyTask, phase_started_at: date, today: date) -> int:
    """Days since the phase started, minus those a rejected task spent waiting for the review."""
    days = days_since(phase_started_at, today)
    if task.progress_status != "rechazada" or task.reviewed_at is None:
        return days
    # Handed in before the phase started: only the wait inside the phase was being counted.
    handed_in_at = max(task.completed_at, phase_started_at)
    return max(0, days - days_since(handed_in_at, task.reviewed_at))


def with_task_paces(
    phase: JourneyPhase, thresholds: dict[int, PaceThresholds | None], today: date
) -> JourneyPhase:
    tasks = [
        task.model_copy(
            update={
                "pace": pace_for(
                    days_with_teacher(task, phase.started_at, today),
                    thresholds.get(task.id),
                )
            }
        )
        if is_waiting_for_teacher(task)
        else task
        for task in phase.tasks
    ]
    return phase.model_copy(update={"tasks": tasks})


def phase_pace(phase: JourneyPhase) -> Pace | None:
    waiting = [task for task in phase.tasks if is_waiting_for_teacher(task)]
    if not waiting:
        return "on_track"
    paces = [task.pace for task in waiting if task.pace is not None]
    return max(paces, key=SEVERITY.index, default=None)


def with_pace(
    journey: Journey, thresholds: dict[int, PaceThresholds | None], today: date
) -> Journey:
    """Only active cases have a pace (ADR-005), and only the current phase counts."""
    if journey.status != "activa" or journey.current_phase_id is None:
        return journey
    phases = [
        with_task_paces(phase, thresholds, today)
        if phase.id == journey.current_phase_id
        else phase
        for phase in journey.phases
    ]
    current = next(phase for phase in phases if phase.id == journey.current_phase_id)
    return journey.model_copy(update={"phases": phases, "pace": phase_pace(current)})


def slow_task_name(journey: Journey) -> str | None:
    """The task the team should ask about: the first one with the journey's slow or stalled pace."""
    if journey.pace not in ("slow", "stalled"):
        return None
    slow_tasks = (
        task.name
        for phase in journey.phases
        for task in phase.tasks
        if task.pace == journey.pace
    )
    return next(slow_tasks, None)
