#!/usr/bin/env python3
"""
Genera db/seed.sql con datos simulados reproducibles para Profes Nómadas (Issue #9).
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
            f"INSERT INTO programa (id, pais_id, nombre, activo, creado_en) VALUES "
            f"({pid}, {country_id}, {sql_str(name)}, TRUE, {sql_ts(NOW_UTC - timedelta(days=360))});"
        )
    lines.append("")

    # 3. FASE y 4. TAREA por programa
    # Crèche: trabajo primero -> papeles después
    # Primaria / Secundaria: Registration/C1 primero -> trabajo después
    program_templates = {
        1: [
            ("Preparación inicial", [("CV adaptado", False, True, True), ("Entrevista inicial", True, True, False)]),
            ("Busco crèche", [("Enviar candidaturas", False, True, False), ("Primera oferta", True, True, True)]),
            ("Trámites y papeles", [("PPS y cuenta bancaria", True, True, True), ("Contrato firmado", True, True, True)]),
            ("Llegada a Irlanda", [("Llegada confirmada", True, True, True)]),
        ],
        2: [
            ("Preparación inicial", [("Nivel C1 verificado", True, True, True), ("CV adaptado", False, True, True)]),
            ("Registro Teaching Council", [("Envío de documentación", True, True, True), ("Registro aprobado", True, True, True)]),
            ("Búsqueda de colegio", [("Entrevistas en colegios", False, True, False), ("Primera oferta", True, True, True)]),
            ("Llegada a Irlanda", [("Llegada confirmada", True, True, True)]),
        ],
        3: [
            ("Preparación inicial", [("Nivel C1 verificado", True, True, True), ("CV adaptado", False, True, True)]),
            ("Registro Teaching Council", [("Envío de documentación", True, True, True), ("Registro aprobado", True, True, True)]),
            ("Búsqueda de instituto", [("Entrevistas en institutos", False, True, False), ("Primera oferta", True, True, True)]),
            ("Llegada a Irlanda", [("Llegada confirmada", True, True, True)]),
        ],
    }

    phases_rows = []
    tasks_rows = []
    tasks_by_program: dict[int, list[tuple[int, int, str, bool, bool, bool]]] = {1: [], 2: [], 3: []}
    phase_id = 1
    task_id = 1

    for prog_id, phases in program_templates.items():
        for phase_order, (phase_name, tasks) in enumerate(phases, start=1):
            phases_rows.append((phase_id, prog_id, phase_name, phase_order))
            for task_order, (t_name, is_milestone, is_required, req_val) in enumerate(tasks, start=1):
                tasks_rows.append((task_id, phase_id, t_name, f"Pasos para completar: {t_name}", task_order, is_milestone, is_required, req_val))
                tasks_by_program[prog_id].append((task_id, phase_id, t_name, is_milestone, is_required, req_val))
                task_id += 1
            phase_id += 1

    lines.append("-- 3. FASE")
    for fid, pid, name, order in phases_rows:
        lines.append(
            f"INSERT INTO fase (id, programa_id, nombre, orden, creado_en) VALUES "
            f"({fid}, {pid}, {sql_str(name)}, {order}, {sql_ts(NOW_UTC - timedelta(days=350))});"
        )
    lines.append("")

    lines.append("-- 4. TAREA")
    for tid, fid, name, desc, order, is_m, is_req, req_v in tasks_rows:
        lines.append(
            "INSERT INTO tarea (id, fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion, creado_en) VALUES "
            f"({tid}, {fid}, {sql_str(name)}, {sql_str(desc)}, {order}, {sql_bool(is_m)}, {sql_bool(is_req)}, {sql_bool(req_v)}, {sql_ts(NOW_UTC - timedelta(days=350))});"
        )
    lines.append("")

    # 5. USUARIO (2 staff + 200 profes ficticias)
    lines.append("-- 5. USUARIO (staff + 200 profes ficticias)")
    staff_users = [
        (1, "staff_1@example.test", "Staff Demo 1", "staff", True),
        (2, "staff_2@example.test", "Staff Demo 2", "staff", True),
    ]
    for uid, email, name, role, active in staff_users:
        lines.append(
            f"INSERT INTO usuario (id, email, nombre, rol, activo, creado_en) VALUES "
            f"({uid}, {sql_str(email)}, {sql_str(name)}, {sql_str(role)}, {sql_bool(active)}, {sql_ts(NOW_UTC - timedelta(days=360))});"
        )

    # 6. PROFESOR y 7. PROGRESO
    cities = ["Dublin", "Cork", "Galway", "Limerick", "Waterford"]
    progress_lines = ["-- 7. PROGRESO"]
    prof_lines = ["-- 6. PROFESOR"]
    progress_id = 1

    # Reparto de los 200 escenarios:
    # 100 activas (normal), 40 activas (lentas/paradas), 30 llegó, 20 abandono, 10 pausada/casos sucios
    scenarios = (
        ["activa_normal"] * 100
        + ["activa_lenta"] * 40
        + ["llego"] * 30
        + ["abandono"] * 20
        + ["pausada_sucia"] * 10
    )
    rng.shuffle(scenarios)

    for idx in range(1, NUM_TEACHERS + 1):
        user_id = idx + 2
        prof_id = idx
        scenario = scenarios[idx - 1]
        prog_id = rng.choices([1, 2, 3], weights=[45, 35, 20], k=1)[0]
        origin = rng.choices(["app", "histórico"], weights=[60, 40], k=1)[0]
        hist_code = f"HIST_{idx:04d}" if origin == "histórico" else None

        email = f"profe_{idx:04d}@example.test"
        name = f"Profe Simulada {idx:04d}"
        user_active = origin == "app" and scenario != "abandono"

        if scenario == "llego":
            status = "llegó"
            days_ago = rng.randint(90, 240)
            city = rng.choice(cities)
        elif scenario == "abandono":
            status = "abandono"
            days_ago = rng.randint(60, 220)
            city = None
        elif scenario == "pausada_sucia":
            status = "pausada"
            days_ago = rng.randint(45, 180)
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

        lines.append(
            f"INSERT INTO usuario (id, email, nombre, rol, activo, creado_en) VALUES "
            f"({user_id}, {sql_str(email)}, {sql_str(name)}, 'profe', {sql_bool(user_active)}, {sql_ts(created_at)});"
        )
        prof_lines.append(
            "INSERT INTO profesor (id, usuario_id, programa_id, fecha_inicio, estado, origen, codigo_historico, ciudad, creado_en) VALUES "
            f"({prof_id}, {user_id}, {prog_id}, {sql_date(start_date)}, {sql_str(status)}, {sql_str(origin)}, {sql_str(hist_code)}, {sql_str(city)}, {sql_ts(created_at)});"
        )

        prog_tasks = tasks_by_program[prog_id]
        if scenario == "llego":
            completed_count = len(prog_tasks)
        elif scenario in ("abandono", "pausada_sucia"):
            completed_count = rng.randint(1, len(prog_tasks) - 2)
        elif scenario == "activa_lenta":
            completed_count = rng.randint(1, len(prog_tasks) - 2)
        else:
            completed_count = rng.randint(1, len(prog_tasks) - 1)

        current_date = start_date
        for t_idx in range(completed_count):
            t_id, _fid, _tname, is_milestone, _is_req, req_val = prog_tasks[t_idx]
            step_days = rng.randint(25, 50) if scenario == "activa_lenta" else rng.randint(4, 18)
            current_date = min(TODAY - timedelta(days=1), current_date + timedelta(days=step_days))

            # Simular hito fuera de orden o fiabilidad baja en casos sucios
            reliability = "alta" if origin == "app" else rng.choices(["alta", "media", "baja"], weights=[60, 25, 15], k=1)[0]
            task_date = current_date
            note = None

            if scenario == "pausada_sucia" and t_idx == completed_count - 1:
                reliability = "baja"
                task_date = max(start_date, start_date - timedelta(days=rng.randint(1, 5)))
                note = "Fecha histórica fuera de orden (caso simulado)"

            if req_val:
                if scenario == "pausada_sucia" and t_idx == 0:
                    p_status = "rechazada"
                    validator = rng.choice([1, 2])
                    validated_at = datetime.combine(task_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(days=1)
                    note = "Documento incompleto (caso simulado)"
                else:
                    p_status = "validada"
                    validator = rng.choice([1, 2])
                    validated_at = datetime.combine(task_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(days=1)
            else:
                p_status = "completada"
                validator = None
                validated_at = None

            real_date = task_date if is_milestone else None
            completed_at = datetime.combine(task_date, datetime.min.time(), tzinfo=timezone.utc)

            progress_lines.append(
                "INSERT INTO progreso (id, profesor_id, tarea_id, estado, fecha_real, fiabilidad, completada_en, validada_por, validada_en, nota) VALUES "
                f"({progress_id}, {prof_id}, {t_id}, {sql_str(p_status)}, {sql_date(real_date)}, {sql_str(reliability)}, {sql_ts(completed_at)}, "
                f"{validator if validator is not None else 'NULL'}, {sql_ts(validated_at)}, {sql_str(note)});"
            )
            progress_id += 1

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

    lines.append("")
    lines.append("COMMIT;")

    output_path = Path(__file__).parent / "seed.sql"
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK: generado {output_path} con {NUM_TEACHERS} profes y {progress_id - 1} filas de progreso.")


if __name__ == "__main__":
    main()
