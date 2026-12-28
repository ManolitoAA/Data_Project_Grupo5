"""SQL shared by her journey and the traffic light history: what is archived for each case, since when.

An unarchived task she had already gone past reaches her as an extra copy; the original stays
archived for her since the day she was told so (ADR-010). Aliases: p = profesor, f = fase,
t = tarea, g = progreso.
"""

ARCHIVE_COLUMNS = """
       f.archivado_en IS NOT NULL AS phase_is_archived, f.archivado_en::date AS phase_archived_on,
       (t.archivado_en IS NOT NULL OR extra_copy.creado_en IS NOT NULL) AS is_archived,
       CASE WHEN extra_copy.creado_en IS NULL THEN t.archivado_en::date
            ELSE (SELECT max(n.creado_en)::date FROM novedad n
                  WHERE n.profesor_id = p.id AND n.tipo = 'archivo'
                    AND (n.tarea_id = t.id OR n.fase_id = f.id)
                    AND n.creado_en <= extra_copy.creado_en)
       END AS archived_on"""

EXTRA_COPY_JOIN = """
LEFT JOIN LATERAL (
    SELECT x.creado_en FROM tarea x JOIN fase xf ON xf.id = x.fase_id
    WHERE x.profesor_id = p.id AND xf.programa_version_id = p.programa_version_id
      AND x.origen_id = coalesce(t.origen_id, t.id)
    ORDER BY x.id LIMIT 1
) extra_copy ON t.profesor_id IS NULL AND (g.id IS NULL OR g.estado = 'rechazada')
"""
