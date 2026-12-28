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
    program: str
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


def is_phase_complete(phase: JourneyPhase) -> bool:
    return all(is_task_done(task) for task in phase.tasks if counts_towards_phase(task))


def pending_work_archived_on(phase: JourneyPhase) -> list[date]:
    """Days on which required work she had not done was archived, with its task or its phase."""
    return [
        min(archive_dates)
        for task in phase.tasks
        if task.is_required
        and not task.is_extra
        and not is_task_done(task)
        and (archive_dates := [d for d in (task.archived_at, phase.archived_at) if d])
    ]


def phase_completion_date(phase: JourneyPhase, started_at: date) -> date:
    completed = [
        task.completed_at
        for task in phase.tasks
        if counts_towards_phase(task) and task.completed_at is not None
    ]
    # Work archived before she got to the phase never held her back.
    archived = [day for day in pending_work_archived_on(phase) if day > started_at]
    return max(completed + archived, default=started_at)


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
            # If she was still in it, the next phase starts the day it was archived.
            started_at = max([started_at, *pending_work_archived_on(phase)])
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


def without_unseen_archived_work(phases: list[JourneyPhase]) -> list[JourneyPhase]:
    """She only sees archived work if she had already done it ("ya no es necesaria")."""
    visible = [
        phase.model_copy(
            update={
                "tasks": [
                    task
                    for task in phase.tasks
                    if task.progress_id is not None
                    or not (phase.is_archived or task.is_archived)
                ]
            }
        )
        for phase in phases
    ]
    return [phase for phase in visible if phase.tasks]


def progress_percent(phases: list[JourneyPhase]) -> int:
    counted = [
        task for phase in phases for task in phase.tasks if counts_towards_phase(task)
    ]
    if not counted:
        return 0
    done = sum(1 for task in counted if is_task_done(task))
    return round(done * 100 / len(counted))


def days_since(start: date, today: date) -> int:
    # Dates loaded out of order (history) must not give a negative count.
    return max(0, (today - start).days)


def build_journey(
    case: TeacherCase, phases: list[JourneyPhase], today: date
) -> Journey:
    # Archived work she never did is dropped after dating the phases, which depend on it.
    phases = without_unseen_archived_work(with_phase_states(phases, case.start_date))
    current_phase = next((phase for phase in phases if phase.state == "current"), None)
    return Journey(
        teacher_code=case.code,
        program=case.program,
        status=case.status,
        progress_percent=progress_percent(phases),
        days_in_current_phase=days_since(current_phase.started_at, today)
        if current_phase
        else None,
        current_phase_id=current_phase.id if current_phase else None,
        phases=phases,
    )
