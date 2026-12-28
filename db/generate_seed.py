"""
Genera db/seed.sql con datos simulados reproducibles para Profes Nómadas (Issue #9).
Actualizado según revisión QA (qa_seed.md) y ADR-005.
Solo usa la librería estándar de Python (cumple AGENTS.md).
Todos los datos son ficticios y anonimizados; fechas relativas a hoy.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import random

SEED = 42
NUM_TEACHERS = 200
TODAY = date.today()
NOW_UTC = datetime.now(timezone.utc)
ACTIVE_STAFF_IDS = [1, 2]
STALLED_WITHOUT_CONTACT_DAYS = 30
CONTACT_ATTEMPTS_BEFORE_DROPOUT = 3
CONTACT_NOTES = [
    "Resuelta una duda sobre los papeles",
    "Repaso de los siguientes pasos",
    "Enviada la guía de la fase",
    "Acordada fecha para la próxima llamada",
]

# Casos de la demo (#57). Los códigos no cambian al regenerar el seed.
# Tareas entregadas y sin validar: (código, tarea, hace cuántos días la entregó)
DEMO_PENDING_TASKS = [
    ("PN-T3MLW9", "Título y notas", 3),
    ("PN-BHYSQJ", "Solicitud revisada", 2),
    ("PN-PJMNS9", "Garda Vetting", 4),
    ("PN-CLF2VJ", "Primera oferta", 1),
    ("PN-FSPZUH", "C1 oficial", 1),  # última de su fase
]
DEMO_REJECTED_TASK = ("PN-9MSH64", "Guías docentes traducidas", 4)
DEMO_REJECTED_NOTE = "Falta el sello del traductor en la página 2"
# Profes que avanzan para que haya alguien activo en cada fase: código -> orden de la fase a la que llega
DEMO_TARGET_PHASES = {
    "PN-CWDC83": 5,
    "PN-QEH2DA": 6,
    "PN-GHJBXH": 5,
    "PN-PRC3CH": 6,
    "PN-UG28VE": 3,
    "PN-8WH2CB": 4,
    "PN-4UYTD3": 5,
    "PN-C4AU6T": 6,
}
DEMO_DAYS_IN_TARGET_PHASE = 8
# Ya vivían en Irlanda: siguen con el alta sin marcar «Llega a Irlanda» (no obligatoria)
DEMO_ALREADY_IN_IRELAND_TASKS = [
    ("PN-PRC3CH", "Alta en Educación", 3),
    ("PN-C4AU6T", "Alta en Educación", 3),
]


def sql_str(value: str | None) -> str:
    if value is None:
        return "NULL"
    escaped = value.replace("'", "''")
    return f"'{escaped}'"


def sql_bool(value: bool) -> str:
    return "TRUE" if value else "FALSE"


def sql_date(value: date | None) -> str:
    return f"'{value.isoformat()}'" if value else "NULL"


def sql_ts(value: datetime | None) -> str:
    return f"'{value.isoformat(timespec='seconds')}'" if value else "NULL"


CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I para que no se confundan


def new_teacher_code(rng: random.Random, used: set[str]) -> str:
    """Código anónimo y no correlativo del caso (PN- + 6 caracteres), único."""
    while True:
        code = "PN-" + "".join(rng.choice(CODE_CHARS) for _ in range(6))
        if code not in used:
            used.add(code)
            return code


def build_contact_lines(
    rng: random.Random, cases: list[tuple[int, date, date | None, str, str]]
) -> list[str]:
    """Contactos de cada caso: (id, inicio, cierre o None si sigue abierto, escenario, origen)."""
    contact_lines = ["-- 9. CONTACTO"]
    contact_id = 1
    for teacher_id, start_date, closed_on, scenario, case_origin in cases:
        # El histórico no trae contactos: esas profes salen sin ninguno.
        if case_origin == "histórico":
            continue

        last_day = closed_on or TODAY - timedelta(days=1)
        if scenario == "activa_lenta":
            last_day = TODAY - timedelta(days=STALLED_WITHOUT_CONTACT_DAYS + 1)
        if scenario == "abandono":
            contact_count = CONTACT_ATTEMPTS_BEFORE_DROPOUT
        else:
            contact_count = rng.randint(0, 4)

        days_available = (last_day - start_date).days
        contact_dates = sorted(
            start_date + timedelta(days=rng.randint(0, days_available)) for _ in range(contact_count)
        )
        for contact_date in contact_dates:
            channel = rng.choice(["llamada", "whatsapp", "email"])
            # Unos pocos simulan venir del CRM, que no dice quién escribió ni trae nota.
            source = rng.choices(["manual", "crm"], weights=[85, 15], k=1)[0]
            staff_id = rng.choice(ACTIVE_STAFF_IDS) if source == "manual" else None
            note = None
            if source == "manual":
                note = "No contesta" if scenario == "abandono" else rng.choice(CONTACT_NOTES)
            created_at = datetime.combine(contact_date, datetime.min.time(), tzinfo=timezone.utc)
            contact_lines.append(
                "INSERT INTO contacto (id, profesor_id, fecha, canal, registrado_por, nota, origen, creado_en) VALUES "
                f"({contact_id}, {teacher_id}, {sql_date(contact_date)}, {sql_str(channel)}, "
                f"{staff_id if staff_id is not None else 'NULL'}, {sql_str(note)}, {sql_str(source)}, {sql_ts(created_at)});"
            )
            contact_id += 1
    return contact_lines


def demo_progress_line(
    progress_id: int, teacher_id: int, task_id: int, status: str, done_on: date, note: str | None = None
) -> str:
    """Fila de progreso de la demo; si el equipo ya la revisó, fue al día siguiente de la entrega."""
    done_at = datetime.combine(done_on, datetime.min.time(), tzinfo=timezone.utc)
    is_reviewed = status in ("validada", "rechazada")
    return (
        "INSERT INTO progreso (id, profesor_id, tarea_id, estado, fecha_real, fiabilidad, completada_en, validada_por, validada_en, nota, creado_en) VALUES "
        f"({progress_id}, {teacher_id}, {task_id}, {sql_str(status)}, {sql_date(done_on)}, 'alta', {sql_ts(done_at)}, "
        f"{ACTIVE_STAFF_IDS[0] if is_reviewed else 'NULL'}, {sql_ts(done_at + timedelta(days=1) if is_reviewed else None)}, {sql_str(note)}, {sql_ts(done_at)});"
    )


def build_demo_lines(
    first_progress_id: int,
    teachers_by_code: dict[str, tuple[int, int, list[int], date]],
    tasks_by_program: dict[int, list[tuple[int, int, str, bool, bool, bool, bool]]],
    phase_orders: dict[int, int],
    archived_task_id: int,
) -> list[str]:
    """Tareas de la demo. Sin `rng`, para no alterar el resto de datos simulados."""
    rows: list[tuple[int, int, str, date, str | None]] = []
    submitted_tasks = [(*task, "completada", None) for task in DEMO_PENDING_TASKS]
    submitted_tasks.append((*DEMO_REJECTED_TASK, "rechazada", DEMO_REJECTED_NOTE))
    submitted_tasks.extend((*task, "validada", None) for task in DEMO_ALREADY_IN_IRELAND_TASKS)
    for code, task_name, days_ago, status, note in submitted_tasks:
        teacher_id, program_id, _done_ids, _last_done_on = teachers_by_code[code]
        task_id = next(t[0] for t in tasks_by_program[program_id] if t[2] == task_name)
        rows.append((teacher_id, task_id, status, TODAY - timedelta(days=days_ago), note))

    for code, target_phase in DEMO_TARGET_PHASES.items():
        teacher_id, program_id, done_ids, last_done_on = teachers_by_code[code]
        missing_tasks = [
            t
            for t in tasks_by_program[program_id]
            if phase_orders[t[1]] < target_phase and t[0] not in done_ids and t[0] != archived_task_id
        ]
        # Repartidas a partes iguales entre su última tarea y la entrada en la fase nueva.
        days_available = (TODAY - timedelta(days=DEMO_DAYS_IN_TARGET_PHASE) - last_done_on).days
        for position, task in enumerate(missing_tasks, start=1):
            done_on = last_done_on + timedelta(days=days_available * position // len(missing_tasks))
            rows.append((teacher_id, task[0], "validada" if task[5] else "completada", done_on, None))

    return [
        demo_progress_line(progress_id, *row) for progress_id, row in enumerate(rows, start=first_progress_id)
    ]


def main() -> None:
    rng = random.Random(SEED)
    code_rng = random.Random(SEED + 1)  # generador aparte: no cambia el resto de datos simulados
    used_codes: set[str] = set()
    lines: list[str] = [
        "-- Seed generado automáticamente por db/generate_seed.py",
        f"-- Semilla: {SEED} | Profes simuladas: {NUM_TEACHERS} | Fecha base: {TODAY.isoformat()}",
        "BEGIN;",
        "",
    ]

    # 1. PAIS (Irlanda)
    lines.append("-- 1. PAIS")
    lines.append(
        "INSERT INTO pais (id, codigo, nombre, activo, creado_en) VALUES "
        f"(1, 'IE', 'Irlanda', TRUE, {sql_ts(NOW_UTC - timedelta(days=365))});"
    )
    lines.append("")

    # 2. PROGRAMA (Crèche, Primaria, Secundaria)
    programs = [
        (1, 1, "Crèche"),
        (2, 1, "Primaria"),
        (3, 1, "Secundaria"),
    ]
    lines.append("-- 2. PROGRAMA")
    for pid, country_id, name in programs:
        lines.append(
            "INSERT INTO programa (id, pais_id, nombre, activo, creado_en) VALUES "
            f"({pid}, {country_id}, {sql_str(name)}, TRUE, {sql_ts(NOW_UTC - timedelta(days=360))});"
        )
    lines.append("")

    # 2b. PROGRAMA_VERSION (ADR-010): la versión 1 de cada programa está publicada (id = id del programa).
    lines.append("-- 2b. PROGRAMA_VERSION")
    for pid, _country_id, _name in programs:
        lines.append(
            "INSERT INTO programa_version (id, programa_id, numero, estado, publicada_en, creado_en) VALUES "
            f"({pid}, {pid}, 1, 'publicada', {sql_ts(NOW_UTC - timedelta(days=350))}, {sql_ts(NOW_UTC - timedelta(days=355))});"
        )
    lines.append("")

    # 3. FASE y 4. TAREA por programa: las 6 fases de docs/Customer_Journey.md.
    # Formato de tarea: (nombre, es_hito, obligatoria, requiere_validacion, es_final)
    final_task = ("Empieza a trabajar", True, True, True, True)
    primary_phases = [
        (
            "Papeles",
            [
                ("Empieza con nosotras", True, True, False, False),
                ("Título y notas", False, True, True, False),
                ("Guías docentes traducidas", False, True, True, False),
                ("C1 oficial", False, True, True, False),
            ],
        ),
        (
            "Solicitud",
            [
                ("Solicitud revisada", False, True, True, False),
                ("Envía la solicitud al Teaching Council", True, True, True, False),
            ],
        ),
        (
            "Espera y número",
            [
                ("Garda Vetting", False, True, True, False),
                ("Recibe su número del Teaching Council", True, True, True, False),
            ],
        ),
        (
            "CV y formulario",
            [
                ("CV, carta y formulario redactados", False, True, False, False),
                ("CV, carta y formulario corregidos", False, True, True, False),
            ],
        ),
        (
            "Búsqueda",
            [
                ("Candidaturas enviadas", False, True, False, False),
                ("Primera entrevista", True, True, False, False),
                ("Primera oferta", True, True, True, False),
            ],
        ),
        (
            "Mudanza y alta",
            [
                ("Llega a Irlanda", True, False, True, False),
                ("Alta en Educación", False, True, True, False),
                final_task,
            ],
        ),
    ]
    secondary_phases = [
        (primary_phases[0][0], primary_phases[0][1] + [("Elegir asignaturas", False, True, True, False)]),
        *primary_phases[1:],
    ]
    program_templates = {
        1: [
            (
                "Conoce el proceso",
                [
                    ("Empieza con nosotras", True, True, False, False),
                    ("Ver cómo funciona una crèche y el proceso", False, True, False, False),
                ],
            ),
            (
                "CV y carta",
                [
                    ("Redactar CV y carta al estilo irlandés", False, True, False, False),
                    ("CV y carta corregidos", False, True, True, False),
                ],
            ),
            (
                "Búsqueda",
                [
                    ("Primer contacto con crèches", True, True, False, False),
                    ("Ensayo de entrevista", False, True, False, False),
                    ("Primera entrevista", True, True, False, False),
                ],
            ),
            (
                "Oferta y papeles",
                [
                    ("Primera oferta", True, True, True, False),
                    ("Oferta revisada con el equipo", False, True, True, False),
                    ("Garda Vetting", False, True, True, False),
                ],
            ),
            (
                "Mudanza",
                [
                    ("Piso revisado con el equipo", False, True, True, False),
                    ("Llega a Irlanda", True, False, True, False),
                ],
            ),
            (
                "Llegada",
                [
                    ("PPS", False, True, False, False),
                    ("Cuenta bancaria", False, True, False, False),
                    ("Contrato firmado", False, True, True, False),
                    final_task,
                ],
            ),
        ],
        2: primary_phases,
        3: secondary_phases,
    }

    phases_rows = []
    tasks_rows = []
    tasks_by_program: dict[int, list[tuple[int, int, str, bool, bool, bool, bool]]] = {
        1: [],
        2: [],
        3: [],
    }
    phase_id = 1
    task_id = 1

    for prog_id, phases in program_templates.items():
        for phase_order, (phase_name, tasks) in enumerate(phases, start=1):
            phases_rows.append((phase_id, prog_id, phase_name, phase_order))
            for task_order, (t_name, is_milestone, is_required, req_val, is_final) in enumerate(
                tasks, start=1
            ):
                tasks_rows.append(
                    (
                        task_id,
                        phase_id,
                        t_name,
                        f"Pasos para completar: {t_name}",
                        task_order,
                        is_milestone,
                        is_required,
                        req_val,
                        is_final,
                    )
                )
                tasks_by_program[prog_id].append(
                    (task_id, phase_id, t_name, is_milestone, is_required, req_val, is_final)
                )
                task_id += 1
            phase_id += 1

    lines.append("-- 3. FASE")
    for fid, pid, name, order in phases_rows:
        lines.append(
            "INSERT INTO fase (id, programa_version_id, nombre, orden, creado_en) VALUES "
            f"({fid}, {pid}, {sql_str(name)}, {order}, {sql_ts(NOW_UTC - timedelta(days=350))});"
        )
    lines.append("")

    lines.append("-- 4. TAREA")
    for tid, fid, name, desc, order, is_m, is_req, req_v, is_final in tasks_rows:
        lines.append(
            "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, es_final, creado_en) VALUES "
            f"({tid}, {fid}, {sql_str(name)}, {sql_str(desc)}, {order}, {sql_bool(is_m)}, {sql_bool(is_req)}, {sql_bool(req_v)}, {sql_bool(is_final)}, {sql_ts(NOW_UTC - timedelta(days=350))});"
        )
    lines.append("")

    # 5. USUARIO (2 staff activos + 1 usuario técnico 'Carga histórico' inactivo + 200 profes)
    lines.append("-- 5. USUARIO (staff + carga histórico + 200 profes ficticias)")
    staff_users = [
        (1, "staff_1@example.test", "Staff Demo 1", "staff", True),
        (2, "staff_2@example.test", "Staff Demo 2", "staff", True),
        (3, "carga_historico@example.test", "Carga histórico", "staff", False),
    ]
    staff_created = NOW_UTC - timedelta(days=360)
    for uid, email, name, role, active in staff_users:
        lines.append(
            "INSERT INTO usuario (id, email, nombre, rol, activo, consentimiento_en, creado_en) VALUES "
            f"({uid}, {sql_str(email)}, {sql_str(name)}, {sql_str(role)}, {sql_bool(active)}, NULL, {sql_ts(staff_created)});"
        )

    # 6. PROFESOR y 7. PROGRESO
    cities = ["Dublin", "Cork", "Galway", "Limerick", "Waterford"]
    prof_lines = ["-- 6. PROFESOR"]
    progress_lines = ["-- 7. PROGRESO"]
    contact_cases: list[tuple[int, date, date | None, str, str]] = []
    prof_id = 1
    progress_id = 1
    # (profesor_id, programa_id, estado, ids de las tareas que ha hecho) para los casos de ejemplo del ADR-010
    teacher_records: list[tuple[int, int, str, list[int]]] = []
    # código -> (profesor_id, programa_id, ids de las tareas que ha hecho, fecha de la última) para la demo
    teachers_by_code: dict[str, tuple[int, int, list[int], date]] = {}

    # Reparto de los 200 escenarios (ADR-005: 'llegó' pasa a 'trabajando'):
    # 100 activas (normal), 40 activas (lentas/paradas), 30 trabajando, 20 abandono, 10 pausada/casos sucios
    scenarios = (
        ["activa_normal"] * 100
        + ["activa_lenta"] * 40
        + ["trabajando"] * 30
        + ["abandono"] * 20
        + ["pausada_sucia"] * 10
    )
    rng.shuffle(scenarios)

    for idx in range(1, NUM_TEACHERS + 1):
        user_id = idx + 3  # 1, 2, 3 son staff / carga histórico
        scenario = scenarios[idx - 1]
        prog_id = rng.choices([1, 2, 3], weights=[45, 35, 20], k=1)[0]
        origin = rng.choices(["app", "histórico"], weights=[60, 40], k=1)[0]
        hist_code = f"HIST_{idx:04d}" if origin == "histórico" else None

        email = f"profe_{idx:04d}@example.test"
        name = f"Profe Simulada {idx:04d}"
        user_active = origin == "app" and scenario != "abandono"

        if scenario == "trabajando":
            status = "trabajando"
            # 16 tareas como mucho x 12 días = 192 días: le da tiempo a terminar antes de hoy.
            days_ago = rng.randint(200, 360)
            city = rng.choice(cities)
        elif scenario == "abandono":
            status = "abandono"
            days_ago = rng.randint(60, 220)
            city = None
        elif scenario == "pausada_sucia":
            status = "pausada"
            # Incluye pausas largas para probar las reglas del ADR-005
            days_ago = rng.randint(90, 210)
            city = None
        elif scenario == "activa_lenta":
            status = "activa"
            days_ago = rng.randint(80, 190)
            city = None
        else:
            status = "activa"
            days_ago = rng.randint(10, 90)
            city = None

        start_date = TODAY - timedelta(days=days_ago)
        created_at = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
        consent_at = created_at if origin == "app" else None

        lines.append(
            "INSERT INTO usuario (id, email, nombre, rol, activo, consentimiento_en, creado_en) VALUES "
            f"({user_id}, {sql_str(email)}, {sql_str(name)}, 'profe', {sql_bool(user_active)}, {sql_ts(consent_at)}, {sql_ts(created_at)});"
        )

        prog_tasks = tasks_by_program[prog_id]
        if scenario == "trabajando":
            max_tasks = len(prog_tasks)
        elif scenario in ("abandono", "pausada_sucia", "activa_lenta"):
            max_tasks = rng.randint(1, len(prog_tasks) - 2)
        else:
            max_tasks = rng.randint(1, len(prog_tasks) - 1)

        # Generar fechas SIN recortar a "ayer": si el siguiente paso alcanza o supera hoy, nos paramos
        current_date = start_date
        task_dates: list[date] = []
        for t_idx in range(max_tasks):
            if scenario == "activa_lenta":
                step_days = rng.randint(25, 50)
            elif scenario == "trabajando":
                step_days = rng.randint(5, 12)
            else:
                step_days = rng.randint(4, 18)

            candidate_date = current_date + timedelta(days=step_days)
            if candidate_date >= TODAY:
                if scenario == "trabajando" and t_idx == max_tasks - 1:
                    # Garantizar que 'trabajando' complete la tarea final antes de hoy
                    candidate_date = TODAY - timedelta(days=1)
                else:
                    break
            current_date = candidate_date
            task_dates.append(current_date)

        # Al menos 1 tarea si aplica
        if not task_dates:
            task_dates.append(start_date)

        estado_desde = task_dates[-1] if status in ("trabajando", "abandono", "pausada") else start_date
        estado_desde_ts = datetime.combine(estado_desde, datetime.min.time(), tzinfo=timezone.utc)

        current_prof_id = prof_id
        teacher_code = new_teacher_code(code_rng, used_codes)
        prof_id += 1
        closed_on = None if status == "activa" else estado_desde
        contact_cases.append((current_prof_id, start_date, closed_on, scenario, origin))
        prof_lines.append(
            "INSERT INTO profesor (id, codigo, usuario_id, programa_id, programa_version_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
            f"({current_prof_id}, {sql_str(teacher_code)}, {user_id}, {prog_id}, {prog_id}, {sql_date(start_date)}, {sql_str(status)}, {sql_ts(estado_desde_ts)}, {sql_str(origin)}, {sql_str(hist_code)}, {sql_str(city)}, {sql_ts(created_at)});"
        )

        for t_idx, base_task_date in enumerate(task_dates):
            t_id, _fid, _tname, _is_milestone, _is_req, req_val, _is_final = prog_tasks[t_idx]
            reliability = (
                "alta"
                if origin == "app"
                else rng.choices(["alta", "media", "baja"], weights=[60, 25, 15], k=1)[0]
            )
            task_date = base_task_date
            note = None

            # Caso sucio real: fecha anterior a start_date (corregida la fórmula max() del punto 4)
            if scenario == "pausada_sucia" and t_idx == len(task_dates) - 1:
                reliability = "baja"
                task_date = start_date - timedelta(days=rng.randint(1, 5))
                note = "Fecha histórica anterior al inicio (caso simulado)"

            if req_val:
                if scenario == "pausada_sucia" and t_idx == 0:
                    p_status = "rechazada"
                    validator = 3 if origin == "histórico" else rng.choice([1, 2])
                    validated_at = datetime.combine(
                        task_date, datetime.min.time(), tzinfo=timezone.utc
                    ) + timedelta(days=1)
                    note = "Documento incompleto (caso simulado)"
                else:
                    p_status = "validada"
                    validator = 3 if origin == "histórico" else rng.choice([1, 2])
                    validated_at = datetime.combine(
                        task_date, datetime.min.time(), tzinfo=timezone.utc
                    ) + timedelta(days=1)
            else:
                p_status = "completada"
                validator = None
                validated_at = None

            # ADR-005: fecha_real es NOT NULL en todas las filas
            real_date = task_date
            # En histórico nunca pasó por la app -> completada_en = NULL
            completed_at = (
                datetime.combine(task_date, datetime.min.time(), tzinfo=timezone.utc)
                if origin == "app"
                else None
            )
            prog_created_at = datetime.combine(task_date, datetime.min.time(), tzinfo=timezone.utc)

            progress_lines.append(
                "INSERT INTO progreso (id, profesor_id, tarea_id, estado, fecha_real, fiabilidad, completada_en, validada_por, validada_en, nota, creado_en) VALUES "
                f"({progress_id}, {current_prof_id}, {t_id}, {sql_str(p_status)}, {sql_date(real_date)}, {sql_str(reliability)}, {sql_ts(completed_at)}, "
                f"{validator if validator is not None else 'NULL'}, {sql_ts(validated_at)}, {sql_str(note)}, {sql_ts(prog_created_at)});"
            )
            progress_id += 1

        done_task_ids = [prog_tasks[i][0] for i in range(len(task_dates))]
        teacher_records.append((current_prof_id, prog_id, status, done_task_ids))
        teachers_by_code[teacher_code] = (current_prof_id, prog_id, done_task_ids, task_dates[-1])

    # Caso extra (punto 7): una profe con cambio de programa (inscripción cerrada en Crèche + nueva activa en Primaria)
    extra_user_id = NUM_TEACHERS + 4
    extra_start_old = TODAY - timedelta(days=180)
    extra_start_new = TODAY - timedelta(days=45)
    extra_old_ts = datetime.combine(extra_start_old, datetime.min.time(), tzinfo=timezone.utc)
    extra_new_ts = datetime.combine(extra_start_new, datetime.min.time(), tzinfo=timezone.utc)

    lines.append(
        "INSERT INTO usuario (id, email, nombre, rol, activo, consentimiento_en, creado_en) VALUES "
        f"({extra_user_id}, 'profe_cambio_programa@example.test', 'Profe Cambio Programa', 'profe', TRUE, {sql_ts(extra_old_ts)}, {sql_ts(extra_old_ts)});"
    )
    # Inscripción anterior (abandono en Crèche)
    prof_lines.append(
        "INSERT INTO profesor (id, codigo, usuario_id, programa_id, programa_version_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
        f"({prof_id}, {sql_str(new_teacher_code(code_rng, used_codes))}, {extra_user_id}, 1, 1, {sql_date(extra_start_old)}, 'abandono', {sql_ts(extra_new_ts)}, 'app', NULL, NULL, {sql_ts(extra_old_ts)});"
    )
    contact_cases.append((prof_id, extra_start_old, extra_start_new, "abandono", "app"))
    prof_id += 1
    # Nueva inscripción (activa en Primaria)
    prof_lines.append(
        "INSERT INTO profesor (id, codigo, usuario_id, programa_id, programa_version_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
        f"({prof_id}, {sql_str(new_teacher_code(code_rng, used_codes))}, {extra_user_id}, 2, 2, {sql_date(extra_start_new)}, 'activa', {sql_ts(extra_new_ts)}, 'app', NULL, NULL, {sql_ts(extra_new_ts)});"
    )
    contact_cases.append((prof_id, extra_start_new, None, "activa_normal", "app"))
    prof_id += 1

    lines.append("")
    lines.extend(prof_lines)
    lines.append("")
    lines.extend(progress_lines)
    lines.append("")

    # 8. MATERIAL (ejemplo por tarea)
    lines.append("-- 8. MATERIAL")
    mat_id = 1
    for tid, _fid, tname, *_ in tasks_rows:
        mat_type = rng.choice(["video", "pdf", "imagen"])
        ext = {"video": "mp4", "pdf": "pdf", "imagen": "png"}[mat_type]
        # Hasta que se decida GCS, la ruta guarda un enlace (ADR-010).
        ruta = f"https://example.test/materiales/tareas/{tid}/guia.{ext}"
        lines.append(
            "INSERT INTO material (id, tarea_id, titulo, tipo, ruta_gcs, subido_por, creado_en) VALUES "
            f"({mat_id}, {tid}, {sql_str(f'Guía de {tname}')}, {sql_str(mat_type)}, {sql_str(ruta)}, 1, {sql_ts(NOW_UTC - timedelta(days=340))});"
        )
        mat_id += 1

    # 8b. Casos de ejemplo del ADR-010: borrador, tarea archivada, tareas extraordinarias y novedades
    lines.append("")
    lines.append("-- 8b. ADR-010: borrador de Crèche v2 (copia de v1 con origen_id y una tarea nueva)")
    draft_version_id = len(programs) + 1
    lines.append(
        "INSERT INTO programa_version (id, programa_id, numero, estado, publicada_en, creado_en) VALUES "
        f"({draft_version_id}, 1, 2, 'borrador', NULL, {sql_ts(NOW_UTC - timedelta(days=5))});"
    )
    next_phase_id = phase_id
    next_task_id = task_id
    for fid, pid, name, order in phases_rows:
        if pid != 1:
            continue
        lines.append(
            "INSERT INTO fase (id, programa_version_id, nombre, orden, creado_en) VALUES "
            f"({next_phase_id}, {draft_version_id}, {sql_str(name)}, {order}, {sql_ts(NOW_UTC - timedelta(days=5))});"
        )
        last_order = 0
        for tid, t_fid, t_name, desc, t_order, is_m, is_req, req_v, is_final in tasks_rows:
            if t_fid != fid:
                continue
            lines.append(
                "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, es_final, origen_id, creado_en) VALUES "
                f"({next_task_id}, {next_phase_id}, {sql_str(t_name)}, {sql_str(desc)}, {t_order}, {sql_bool(is_m)}, {sql_bool(is_req)}, {sql_bool(req_v)}, {sql_bool(is_final)}, {tid}, {sql_ts(NOW_UTC - timedelta(days=5))});"
            )
            next_task_id += 1
            last_order = t_order
        if name == "Llegada":
            lines.append(
                "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, es_final, creado_en) VALUES "
                f"({next_task_id}, {next_phase_id}, 'Seguro médico privado', 'Tarea nueva del borrador (simulada)', {last_order + 1}, FALSE, TRUE, FALSE, FALSE, {sql_ts(NOW_UTC - timedelta(days=5))});"
            )
            next_task_id += 1
        next_phase_id += 1

    novedad_lines: list[str] = []
    novedad_id = 1

    # Tarea archivada en Primaria v1: quien la hizo la conserva; quien no ha llegado recibe la novedad.
    archived_task_id = next(t[0] for t in tasks_rows if t[2] == "Guías docentes traducidas")
    archived_at = NOW_UTC - timedelta(days=10)
    read_at = archived_at + timedelta(days=2)  # una de cada tres profes ya pulsó «Entendido»
    lines.append("")
    lines.append("-- 8c. ADR-010: tarea archivada con motivo")
    lines.append(
        f"UPDATE tarea SET archivado_en = {sql_ts(archived_at)}, motivo_archivo = 'El Teaching Council ya no las pide (simulado)' "
        f"WHERE id = {archived_task_id};"
    )
    for t_prof_id, t_prog_id, t_status, done_ids in teacher_records:
        if t_prog_id == 2 and t_status == "activa" and archived_task_id not in done_ids:
            novedad_lines.append(
                "INSERT INTO novedad (id, profesor_id, fase_id, tarea_id, tipo, mensaje, creada_por, creado_en, leida_en) VALUES "
                f"({novedad_id}, {t_prof_id}, NULL, {archived_task_id}, 'archivo', "
                f"'Ya no hace falta traducir las guías docentes: el Teaching Council ha dejado de pedirlas.', 1, {sql_ts(archived_at)}, {sql_ts(read_at if novedad_id % 3 == 0 else None)});"
            )
            novedad_id += 1

    # Tareas extraordinarias: 3 profes activas reciben un pedido de su centro en su fase actual.
    lines.append("")
    lines.append("-- 8d. ADR-010: tareas extraordinarias de un solo caso")
    extra_at = NOW_UTC - timedelta(days=3)
    task_phase = {t[0]: t[1] for t in tasks_rows}
    extra_count = 0
    for t_prof_id, t_prog_id, t_status, done_ids in teacher_records:
        if extra_count == 3:
            break
        prog_task_ids = [t[0] for t in tasks_by_program[t_prog_id]]
        if t_status != "activa" or len(done_ids) >= len(prog_task_ids):
            continue
        current_phase = task_phase[prog_task_ids[len(done_ids)]]
        lines.append(
            "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, es_final, profesor_id, creado_en) VALUES "
            f"({next_task_id}, {current_phase}, 'Certificado médico', 'Pedido adicional de su centro (simulado)', 100, FALSE, TRUE, TRUE, FALSE, {t_prof_id}, {sql_ts(extra_at)});"
        )
        novedad_lines.append(
            "INSERT INTO novedad (id, profesor_id, fase_id, tarea_id, tipo, mensaje, creada_por, creado_en) VALUES "
            f"({novedad_id}, {t_prof_id}, NULL, {next_task_id}, 'extraordinaria', "
            f"'Tu centro nos ha pedido un certificado médico. Lo hemos añadido a tu fase actual; no cambia tu avance.', 1, {sql_ts(extra_at)});"
        )
        novedad_id += 1
        next_task_id += 1
        extra_count += 1

    lines.append("")
    lines.append("-- 8e. NOVEDAD")
    lines.extend(novedad_lines)

    lines.append("")
    lines.append("-- 8f. DEMO (#57): 5 tareas por validar, 1 rechazada y 8 profes que avanzan de fase (2 ya vivían en Irlanda)")
    phase_orders = {phase[0]: phase[3] for phase in phases_rows}
    demo_lines = build_demo_lines(
        progress_id, teachers_by_code, tasks_by_program, phase_orders, archived_task_id
    )
    lines.extend(demo_lines)
    progress_id += len(demo_lines)

    # 9. CONTACTO (después de todo lo demás para no alterar los datos aleatorios anteriores)
    lines.append("")
    lines.extend(build_contact_lines(rng, contact_cases))

    # 10. Reajustar secuencias de PostgreSQL (punto 2)
    lines.append("")
    lines.append("-- 10. Reajuste de secuencias tras insertar IDs explícitos")
    for table in ["pais", "programa", "programa_version", "fase", "tarea", "usuario", "profesor", "progreso", "material", "novedad", "contacto"]:
        lines.append(
            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1), true);"
        )

    lines.append("")
    lines.append("COMMIT;")

    output_path = Path(__file__).parent / "seed.sql"
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"OK: generado {output_path} con {NUM_TEACHERS} profes (+1 caso cambio de programa) y {progress_id - 1} filas de progreso."
    )


if __name__ == "__main__":
    main()
