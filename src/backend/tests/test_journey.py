from dataclasses import replace
from datetime import date

import pytest
from pydantic import ValidationError

from app.journey import TeacherCase, build_journey
from app.schemas import JourneyPhase, JourneyTask, ReviewRequest

CASE_START = date(2026, 9, 1)
TODAY = date(2026, 12, 26)
CASE = TeacherCase(
    id=1,
    code="PN-TEST23",
    program_id=1,
    program="Primaria",
    country="IE",
    country_name="Irlanda",
    status="activa",
    status_since=CASE_START,
    start_date=CASE_START,
    version_id=1,
)


def make_task(
    task_id: int, status: str | None = None, on: date | None = None, **flags
) -> JourneyTask:
    defaults = {
        "is_required": True,
        "is_milestone": False,
        "requires_validation": False,
        "is_final": False,
        "is_extra": False,
        "is_archived": False,
    }
    return JourneyTask(
        id=task_id,
        name=f"Tarea {task_id}",
        description=None,
        order=task_id,
        progress_id=task_id if status else None,
        progress_status=status,
        completed_at=on,
        note=None,
        **(defaults | flags),
    )


def make_phase(
    phase_id: int,
    tasks: list[JourneyTask],
    is_archived: bool = False,
    archived_on: date | None = None,
) -> JourneyPhase:
    return JourneyPhase(
        id=phase_id,
        name=f"Fase {phase_id}",
        order=phase_id,
        is_archived=is_archived,
        archived_on=archived_on,
        tasks=tasks,
    )


def states(journey) -> list[str]:
    return [phase.state for phase in journey.phases]


def test_first_incomplete_phase_is_current_and_counts_days_from_case_start() -> None:
    journey = build_journey(
        CASE, [make_phase(1, [make_task(1)]), make_phase(2, [make_task(2)])], TODAY
    )

    assert states(journey) == ["current", "next"]
    assert journey.current_phase_id == 1
    assert journey.phases[0].started_at == CASE_START
    assert journey.days_in_current_phase == (TODAY - CASE_START).days


def test_completed_task_counts_as_done_before_validation_and_next_phase_starts_on_last_date() -> (
    None
):
    phases = [
        make_phase(
            1,
            [
                make_task(1, "validada", date(2026, 9, 10)),
                make_task(2, "completada", date(2026, 10, 5)),
            ],
        ),
        make_phase(2, [make_task(3)]),
    ]

    journey = build_journey(CASE, phases, TODAY)

    assert states(journey) == ["done", "current"]
    assert journey.phases[0].completed_at == date(2026, 10, 5)
    assert journey.phases[1].started_at == date(2026, 10, 5)
    assert journey.days_in_current_phase == 82


def test_rejected_task_is_not_done() -> None:
    journey = build_journey(
        CASE, [make_phase(1, [make_task(1, "rechazada", date(2026, 9, 5))])], TODAY
    )

    assert journey.current_phase_id == 1


def test_final_task_only_counts_once_the_team_validates_it() -> None:
    final_pending = make_task(
        1, "completada", date(2026, 12, 1), is_final=True, requires_validation=True
    )
    final_validated = final_pending.model_copy(update={"progress_status": "validada"})

    pending = build_journey(CASE, [make_phase(1, [final_pending])], TODAY)
    validated = build_journey(CASE, [make_phase(1, [final_validated])], TODAY)

    assert pending.current_phase_id == 1
    assert validated.current_phase_id is None
    assert validated.days_in_current_phase is None
    assert states(validated) == ["done"]


def test_optional_extra_and_archived_tasks_do_not_hold_a_phase_back() -> None:
    phase = make_phase(
        1,
        [
            make_task(1, "completada", date(2026, 9, 5)),
            make_task(2, is_required=False),
            make_task(3, is_extra=True),
            make_task(4, "completada", date(2026, 9, 3), is_archived=True),
        ],
    )

    journey = build_journey(CASE, [phase, make_phase(2, [make_task(5)])], TODAY)

    assert states(journey) == ["done", "current"]


def test_archived_phase_is_skipped_when_finding_the_current_phase() -> None:
    archived = make_phase(
        1, [make_task(1, "completada", date(2026, 9, 2))], is_archived=True
    )

    journey = build_journey(CASE, [archived, make_phase(2, [make_task(2)])], TODAY)

    assert states(journey) == ["archived", "current"]
    assert journey.phases[1].started_at == date(2026, 9, 2)


def test_next_phase_starts_the_day_the_pending_task_was_archived() -> None:
    phase = make_phase(
        1,
        [
            make_task(1, "completada", date(2026, 9, 5)),
            make_task(2, is_archived=True, archived_on=date(2026, 12, 1)),
        ],
    )

    journey = build_journey(CASE, [phase, make_phase(2, [make_task(3)])], TODAY)

    assert states(journey) == ["done", "current"]
    assert journey.phases[1].started_at == date(2026, 12, 1)


def test_work_archived_before_she_got_there_does_not_change_her_dates() -> None:
    done = make_phase(1, [make_task(1, "completada", date(2026, 11, 1))])
    archived_early = make_phase(
        2, [make_task(2)], is_archived=True, archived_on=date(2026, 10, 1)
    )

    journey = build_journey(
        CASE, [done, archived_early, make_phase(3, [make_task(3)])], TODAY
    )

    assert states(journey) == ["done", "current"]
    assert journey.phases[1].started_at == date(2026, 11, 1)


def test_archived_work_is_visible_only_if_she_had_done_it() -> None:
    archived_task = {"is_archived": True, "archived_on": date(2026, 12, 1)}
    phase = make_phase(
        1,
        [
            make_task(1, "completada", date(2026, 9, 5), **archived_task),
            make_task(2, **archived_task),
            make_task(3, "rechazada", date(2026, 9, 6), **archived_task),
            make_task(4),
        ],
    )

    journey = build_journey(CASE, [phase], TODAY)

    assert [task.id for task in journey.phases[0].tasks] == [1, 4]


def test_final_task_chosen_later_does_not_reopen_the_journey_of_who_already_works() -> (
    None
):
    done = make_phase(1, [make_task(1, "validada", date(2026, 9, 5))])
    new_final = make_phase(2, [make_task(2, is_final=True, requires_validation=True)])

    open_case = build_journey(CASE, [done, new_final], TODAY)
    working = build_journey(
        replace(CASE, status="trabajando"), [done, new_final], TODAY
    )

    assert open_case.current_phase_id == 2
    assert working.current_phase_id is None
    assert working.progress_percent == 100


def test_recovered_work_does_not_show_up_for_who_already_works() -> None:
    phase = make_phase(
        1,
        [
            make_task(1, "validada", date(2026, 9, 5)),
            make_task(2),
            make_task(3, is_required=False),
        ],
    )
    recovered = make_phase(2, [make_task(4)])

    working = build_journey(
        replace(CASE, status="trabajando"), [phase, recovered], TODAY
    )

    assert [[task.id for task in phase.tasks] for phase in working.phases] == [[1]]
    assert working.current_phase_id is None
    assert working.progress_percent == 100


def test_next_phase_starts_the_day_her_last_pending_task_was_archived() -> None:
    archived = make_task(2, is_archived=True, archived_on=date(2026, 11, 20))
    phase = make_phase(1, [make_task(1, "completada", date(2026, 9, 5)), archived])

    journey = build_journey(CASE, [phase, make_phase(2, [make_task(3)])], TODAY)

    assert journey.phases[0].completed_at == date(2026, 11, 20)
    assert journey.phases[1].started_at == date(2026, 11, 20)
    assert [task.id for task in journey.phases[0].tasks] == [1]


def test_work_archived_before_she_got_there_does_not_move_the_dates() -> None:
    archived = make_task(2, is_archived=True, archived_on=date(2026, 8, 1))

    journey = build_journey(
        CASE, [make_phase(1, [archived]), make_phase(2, [make_task(3)])], TODAY
    )

    assert [phase.id for phase in journey.phases] == [2]
    assert journey.phases[0].started_at == CASE_START


def test_next_phase_starts_the_day_her_unfinished_phase_was_archived() -> None:
    archived = make_phase(1, [make_task(1)], is_archived=True).model_copy(
        update={"archived_on": date(2026, 11, 20)}
    )

    journey = build_journey(CASE, [archived, make_phase(2, [make_task(2)])], TODAY)

    assert [phase.id for phase in journey.phases] == [2]
    assert journey.phases[0].started_at == date(2026, 11, 20)


def test_progress_percent_counts_only_required_journey_tasks() -> None:
    phase = make_phase(
        1,
        [
            make_task(1, "completada", date(2026, 9, 5)),
            make_task(2),
            make_task(3, "completada", date(2026, 9, 5), is_required=False),
            make_task(4, "completada", date(2026, 9, 5), is_extra=True),
        ],
    )

    assert build_journey(CASE, [phase], TODAY).progress_percent == 50


def test_days_in_phase_never_negative_with_out_of_order_history() -> None:
    phases = [
        make_phase(1, [make_task(1, "completada", date(2027, 1, 15))]),
        make_phase(2, [make_task(2)]),
    ]

    assert build_journey(CASE, phases, TODAY).days_in_current_phase == 0


def test_rejecting_needs_a_note() -> None:
    with pytest.raises(ValidationError, match="nota"):
        ReviewRequest(decision="rechazada", note="   ")

    assert (
        ReviewRequest(decision="rechazada", note="Falta la firma").note
        == "Falta la firma"
    )
    assert ReviewRequest(decision="validada").note is None
