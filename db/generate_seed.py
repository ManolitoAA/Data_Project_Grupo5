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


def main() -> None:
    rng = random.Random(SEED)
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

    # 3. FASE y 4. TAREA por programa (alineadas con los hitos del CSV de Sonia y ADR-005)
    # Formato de tarea: (nombre, es_hito, obligatoria, requiere_validacion, es_final)
    program_templates = {
        1: [
            (
                "Preparación inicial",
                [
                    ("Empieza con nosotras", True, True, False, False),
                    ("CV adaptado", False, True, True, False),
                ],
            ),
            (
                "Busco crèche",
                [
                    ("Primer contacto con crèches", True, True, False, False),
                    ("Primera entrevista", True, True, False, False),
                    ("Primera oferta", True, True, True, False),
                ],
            ),
            (
                "Trámites y llegada",
                [
                    ("PPS y cuenta bancaria", False, True, True, False),
                    ("Llega a Irlanda", True, True, True, False),
                ],
            ),
            (
                "Inicio laboral",
                [
                    ("Empieza a trabajar", True, True, True, True),
                ],
            ),
        ],
        2: [
            (
                "Preparación inicial",
                [
                    ("Empieza con nosotras", True, True, False, False),
                    ("Nivel C1 verificado", True, True, True, False),
                    ("CV adaptado", False, True, True, False),
                ],
            ),
            (
                "Registro Teaching Council",
                [
                    ("Envía la solicitud al Teaching Council", True, True, True, False),
                    ("Recibe su número del Teaching Council", True, True, True, False),
                ],
            ),
            (
                "Búsqueda de colegio",
                [
                    ("Primera entrevista", True, True, False, False),
                    ("Primera oferta", True, True, True, False),
                ],
            ),
            (
                "Llegada e inicio laboral",
                [
                    ("Llega a Irlanda", True, True, True, False),
                    ("Empieza a trabajar", True, True, True, True),
                ],
            ),
        ],
        3: [
            (
                "Preparación inicial",
                [
                    ("Empieza con nosotras", True, True, False, False),
                    ("Nivel C1 verificado", True, True, True, False),
                    ("CV adaptado", False, True, True, False),
                ],
            ),
            (
                "Registro Teaching Council",
                [
                    ("Envía la solicitud al Teaching Council", True, True, True, False),
                    ("Recibe su número del Teaching Council", True, True, True, False),
                ],
            ),
            (
                "Búsqueda de instituto",
                [
                    ("Primera entrevista", True, True, False, False),
                    ("Primera oferta", True, True, True, False),
                ],
            ),
            (
                "Llegada e inicio laboral",
                [
                    ("Llega a Irlanda", True, True, True, False),
                    ("Empieza a trabajar", True, True, True, True),
                ],
            ),
        ],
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
            "INSERT INTO fase (id, programa_id, nombre, orden, activo, creado_en) VALUES "
            f"({fid}, {pid}, {sql_str(name)}, {order}, TRUE, {sql_ts(NOW_UTC - timedelta(days=350))});"
        )
    lines.append("")

    lines.append("-- 4. TAREA")
    for tid, fid, name, desc, order, is_m, is_req, req_v, is_final in tasks_rows:
        lines.append(
            "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, es_final, activo, creado_en) VALUES "
            f"({tid}, {fid}, {sql_str(name)}, {sql_str(desc)}, {order}, {sql_bool(is_m)}, {sql_bool(is_req)}, {sql_bool(req_v)}, {sql_bool(is_final)}, TRUE, {sql_ts(NOW_UTC - timedelta(days=350))});"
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
            days_ago = rng.randint(90, 240)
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
                step_days = rng.randint(5, 16)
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
        prof_id += 1
        closed_on = None if status == "activa" else estado_desde
        contact_cases.append((current_prof_id, start_date, closed_on, scenario, origin))
        prof_lines.append(
            "INSERT INTO profesor (id, usuario_id, programa_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
            f"({current_prof_id}, {user_id}, {prog_id}, {sql_date(start_date)}, {sql_str(status)}, {sql_ts(estado_desde_ts)}, {sql_str(origin)}, {sql_str(hist_code)}, {sql_str(city)}, {sql_ts(created_at)});"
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
        "INSERT INTO profesor (id, usuario_id, programa_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
        f"({prof_id}, {extra_user_id}, 1, {sql_date(extra_start_old)}, 'abandono', {sql_ts(extra_new_ts)}, 'app', NULL, NULL, {sql_ts(extra_old_ts)});"
    )
    contact_cases.append((prof_id, extra_start_old, extra_start_new, "abandono", "app"))
    prof_id += 1
    # Nueva inscripción (activa en Primaria)
    prof_lines.append(
        "INSERT INTO profesor (id, usuario_id, programa_id, fecha_inicio, estado, estado_desde, origen, codigo_historico, ciudad, creado_en) VALUES "
        f"({prof_id}, {extra_user_id}, 2, {sql_date(extra_start_new)}, 'activa', {sql_ts(extra_new_ts)}, 'app', NULL, NULL, {sql_ts(extra_new_ts)});"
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
        ruta = f"gs://profes-nomadas-mock/tareas/{tid}/guia.{ext}"
        lines.append(
            "INSERT INTO material (id, tarea_id, titulo, tipo, ruta_gcs, subido_por, creado_en) VALUES "
            f"({mat_id}, {tid}, {sql_str(f'Guía de {tname}')}, {sql_str(mat_type)}, {sql_str(ruta)}, 1, {sql_ts(NOW_UTC - timedelta(days=340))});"
        )
        mat_id += 1

    # 9. CONTACTO (después de todo lo demás para no alterar los datos aleatorios anteriores)
    lines.append("")
    lines.extend(build_contact_lines(rng, contact_cases))

    # 10. Reajustar secuencias de PostgreSQL (punto 2)
    lines.append("")
    lines.append("-- 10. Reajuste de secuencias tras insertar IDs explícitos")
    for table in ["pais", "programa", "fase", "tarea", "usuario", "profesor", "progreso", "material", "contacto"]:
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
