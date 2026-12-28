"""Journey rules: which phase a teacher is in, since when, and how far she has got.

Pure functions over already-loaded data, so every rule lives here once and is tested without a database.
"""

from dataclasses import dataclass
from datetime import date

from app.schemas import Journey, JourneyPhase, JourneyTask

DONE_STATUSES = {"completada", "validada"}
OPEN_CASE_STATUSES = {"activa", "pausada"}


@dataclass(frozen=True)
class TeacherCase:
    id: int
    code: str
    program_id: int
    program: str
    country: str
    country_name: str
    status: str
    status_since: date
    start_date: date
    version_id: int

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_CASE_STATUSES


def get_today() -> date:
    """FastAPI dependency, so tests can fix the date."""
    return date.today()


def is_task_done(task: JourneyTask) -> bool:
    # ADR-005: the case only reaches 'trabajando' when the team validates the final task.
    if task.is_final:
        return task.progress_status == "validada"
    return task.progress_status in DONE_STATUSES


def counts_towards_phase(task: JourneyTask) -> bool:
    # ADR-010: an extra task never sends a teacher back, and archived work is no longer needed.
    return task.is_required and not task.is_extra and not task.is_archived


def resolved_on(task: JourneyTask, phase: JourneyPhase) -> date | None:
    """When the task stopped holding her back: the day she did it or the day it was archived."""
    if is_task_done(task):
        return task.completed_at
    return min(
        (day for day in (task.archived_on, phase.archived_on) if day is not None),
        default=None,
    )


def is_phase_complete(phase: JourneyPhase) -> bool:
    return all(is_task_done(task) for task in phase.tasks if counts_towards_phase(task))


def phase_completion_date(phase: JourneyPhase, started_at: date) -> date:
    required = [task for task in phase.tasks if task.is_required and not task.is_extra]
    done = [task.completed_at for task in required if is_task_done(task)]
    archived = [resolved_on(task, phase) for task in required if not is_task_done(task)]
    # What was archived before she got here does not move the date back.
    after_start = [day for day in archived if day is not None and day > started_at]
    return max(done + after_start, default=started_at)


def with_phase_states(
    phases: list[JourneyPhase], case_start: date
) -> list[JourneyPhase]:
    """Done phases up to the first incomplete one, which is current; the rest are next."""
    result = []
    started_at = case_start
    has_current = False
    for phase in phases:
        if phase.is_archived:
            result.append(phase.model_copy(update={"state": "archived"}))
            if not has_current:
                started_at = max(started_at, phase_completion_date(phase, started_at))
        elif has_current:
            result.append(phase.model_copy(update={"state": "next"}))
        elif is_phase_complete(phase):
            completed_at = phase_completion_date(phase, started_at)
            update = {
                "state": "done",
                "started_at": started_at,
                "completed_at": completed_at,
            }
            result.append(phase.model_copy(update=update))
            started_at = completed_at
        else:
            has_current = True
            update = {"state": "current", "started_at": started_at}
            result.append(phase.model_copy(update=update))
    return result


def progress_percent(phases: list[JourneyPhase]) -> int:
    counted = [
        task for phase in phases for task in phase.tasks if counts_towards_phase(task)
    ]
    if not counted:
        return 0
    done = sum(1 for task in counted if is_task_done(task))
    return round(done * 100 / len(counted))


def without_pending_tasks(phases: list[JourneyPhase]) -> list[JourneyPhase]:
    """She already works: nothing recovered, nor a final task chosen later, reopens her journey."""
    return [
        phase.model_copy(update={"tasks": [t for t in phase.tasks if is_task_done(t)]})
        for phase in phases
    ]


def visible_phases(phases: list[JourneyPhase]) -> list[JourneyPhase]:
    """What she sees: archived work only if she had done it; a phase left empty disappears."""
    visible = []
    for phase in phases:
        tasks = [
            task
            for task in phase.tasks
            if is_task_done(task) or not (task.is_archived or phase.is_archived)
        ]
        if tasks:
            visible.append(phase.model_copy(update={"tasks": tasks}))
    return visible


def days_since(start: date, today: date) -> int:
    # Dates loaded out of order (history) must not give a negative count.
    return max(0, (today - start).days)


def build_journey(
    case: TeacherCase, phases: list[JourneyPhase], today: date
) -> Journey:
    if case.status == "trabajando":
        phases = without_pending_tasks(phases)
    phases = with_phase_states(phases, case.start_date)
    current_phase = next((phase for phase in phases if phase.state == "current"), None)
    return Journey(
        teacher_code=case.code,
        program_id=case.program_id,
        program=case.program,
        country=case.country,
        country_name=case.country_name,
        status=case.status,
        progress_percent=progress_percent(phases),
        days_in_current_phase=days_since(current_phase.started_at, today)
        if current_phase
        else None,
        current_phase_id=current_phase.id if current_phase else None,
        phases=visible_phases(phases),
    )
