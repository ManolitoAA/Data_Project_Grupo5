from app.schemas import Journey, JourneyPhase, PendingValidation
from app.team import build_overview, count_by_pace, phase_distribution, team_row

PROGRAM_IDS = {"Crèche": 1, "Primaria": 2, "Secundaria": 3}


def make_journey(
    code: str, program: str, current_order: int | None, pace: str | None = None
) -> Journey:
    phases = [
        JourneyPhase(
            id=order,
            name=f"Fase {order}",
            order=order,
            is_archived=False,
            state="current" if order == current_order else "next",
            tasks=[],
        )
        for order in (1, 2)
    ]
    return Journey(
        teacher_code=code,
        program_id=PROGRAM_IDS[program],
        program=program,
        country="IE",
        country_name="Irlanda",
        status="activa",
        progress_percent=40,
        days_in_current_phase=10 if current_order else None,
        pace=pace,
        current_phase_id=current_order,
        phases=phases,
    )


PUBLISHED = [
    {
        "program_id": 2,
        "program": "Primaria",
        "country": "IE",
        "order": 1,
        "phase_name": "Papeles",
    },
    {
        "program_id": 2,
        "program": "Primaria",
        "country": "IE",
        "order": 2,
        "phase_name": "Solicitud",
    },
]


def test_count_by_pace_has_every_value_and_ignores_missing_pace() -> None:
    assert count_by_pace(["slow", None, "slow", "stalled"]) == {
        "on_track": 0,
        "slow": 2,
        "stalled": 1,
    }


def test_team_row_takes_the_current_phase() -> None:
    row = team_row(make_journey("PN-AAAAA2", "Primaria", current_order=2))

    assert (row.phase_id, row.phase_name, row.phase_order) == (2, "Fase 2", 2)
    assert row.days_in_phase == 10
    assert row.progress_percent == 40


def test_team_row_without_current_phase_has_no_phase() -> None:
    row = team_row(make_journey("PN-AAAAA2", "Primaria", current_order=None))

    assert (row.phase_id, row.phase_name, row.days_in_phase) == (None, None, None)


def test_distribution_shows_empty_published_phases_with_zero() -> None:
    rows = [
        team_row(make_journey("PN-AAAAA2", "Primaria", current_order=1, pace="slow"))
    ]

    distribution = phase_distribution(PUBLISHED, rows)

    assert [(item.phase_name, item.teachers) for item in distribution] == [
        ("Papeles", 1),
        ("Solicitud", 0),
    ]
    assert distribution[0].counts == {"on_track": 0, "slow": 1, "stalled": 0}


def test_distribution_keeps_teachers_on_a_phase_the_published_version_lacks() -> None:
    old_version = make_journey("PN-AAAAA2", "Primaria", current_order=2)
    old_version.phases.append(
        JourneyPhase(
            id=7,
            name="Fase antigua",
            order=3,
            is_archived=False,
            state="current",
            tasks=[],
        )
    )
    old_version.phases[1] = old_version.phases[1].model_copy(update={"state": "done"})

    distribution = phase_distribution(PUBLISHED, [team_row(old_version)])

    assert [(item.order, item.phase_name, item.teachers) for item in distribution] == [
        (1, "Papeles", 0),
        (2, "Solicitud", 0),
        (3, "Fase antigua", 1),
    ]


def test_overview_adds_up_the_rows_and_passes_the_queue_through() -> None:
    journeys = [
        make_journey("PN-AAAAA2", "Primaria", current_order=1, pace="on_track"),
        make_journey("PN-BBBBB3", "Primaria", current_order=2, pace="stalled"),
    ]
    pending = [
        PendingValidation(
            progress_id=5,
            teacher_code="PN-AAAAA2",
            program_id=2,
            program="Primaria",
            country="IE",
            phase_name="Papeles",
            task_name="Título",
            submitted_at="2026-12-20",
        )
    ]

    overview = build_overview(journeys, PUBLISHED, pending)

    assert overview.counts == {"on_track": 1, "slow": 0, "stalled": 1}
    assert [row.teacher_code for row in overview.teachers] == ["PN-AAAAA2", "PN-BBBBB3"]
    assert sum(item.teachers for item in overview.distribution) == 2
    assert overview.pending_validations == pending


def test_distribution_keeps_same_named_programs_of_different_countries_apart() -> None:
    finnish_primaria = {
        "program_id": 9,
        "program": "Primaria",
        "country": "FI",
        "order": 1,
        "phase_name": "Idioma finés",
    }
    irish_teacher = team_row(make_journey("PN-AAAAA2", "Primaria", current_order=1))

    distribution = phase_distribution([*PUBLISHED, finnish_primaria], [irish_teacher])

    first_phases = [
        (item.country, item.phase_name, item.teachers)
        for item in distribution
        if item.order == 1
    ]
    assert first_phases == [("FI", "Idioma finés", 0), ("IE", "Papeles", 1)]
