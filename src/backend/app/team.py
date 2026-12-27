"""Team overview rules: one row per open case and how many teachers are in each phase.

Pure functions over journeys already built by app/journey.py, so the current phase is decided in
one place for both the teacher and the team views.
"""

from app.schemas import (
    Journey,
    PendingValidation,
    PhaseDistribution,
    TeamOverview,
    TeamTeacher,
)

# Values of the traffic light (#39). Until its rule exists every pace is None and counts stay at 0.
PACE_VALUES = ("on_track", "slow", "stalled")


def count_by_pace(paces: list[str | None]) -> dict[str, int]:
    counts = dict.fromkeys(PACE_VALUES, 0)
    for pace in paces:
        if pace in counts:
            counts[pace] += 1
    return counts


def team_row(journey: Journey) -> TeamTeacher:
    current = next(
        (phase for phase in journey.phases if phase.state == "current"), None
    )
    return TeamTeacher(
        teacher_code=journey.teacher_code,
        program=journey.program,
        status=journey.status,
        phase_id=current.id if current else None,
        phase_name=current.name if current else None,
        phase_order=current.order if current else None,
        days_in_phase=journey.days_in_current_phase,
        progress_percent=journey.progress_percent,
        pace=journey.pace,
    )


def phase_distribution(
    published_phases: list[dict], rows: list[TeamTeacher]
) -> list[PhaseDistribution]:
    """Teachers per phase of each program, grouped by the phase's position in the journey.

    Phases come from each program's published version, so empty phases show up with 0. A teacher
    who follows an older version is counted by the position of her current phase.
    """
    names = {
        (phase["program"], phase["order"]): phase["phase_name"]
        for phase in published_phases
    }
    for row in rows:
        if row.phase_order is not None:
            names.setdefault((row.program, row.phase_order), row.phase_name)
    distribution = []
    for (program, order), phase_name in sorted(names.items()):
        in_phase = [
            row for row in rows if (row.program, row.phase_order) == (program, order)
        ]
        distribution.append(
            PhaseDistribution(
                program=program,
                order=order,
                phase_name=phase_name,
                teachers=len(in_phase),
                counts=count_by_pace([row.pace for row in in_phase]),
            )
        )
    return distribution


def build_overview(
    journeys: list[Journey],
    published_phases: list[dict],
    pending: list[PendingValidation],
) -> TeamOverview:
    rows = [team_row(journey) for journey in journeys]
    return TeamOverview(
        counts=count_by_pace([row.pace for row in rows]),
        teachers=rows,
        distribution=phase_distribution(published_phases, rows),
        pending_validations=pending,
    )
