"""Team view: contacts (calls, WhatsApp, emails) between the team and a teacher (ADR-009)."""

from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, status

from app.admin import DEMO_STAFF_USER_ID
from app.database import Connection
from app.errors import api_error
from app.journey import get_today
from app.schemas import Contact, ContactRequest, TeacherContacts
from app.teachers import find_case

router = APIRouter(prefix="/admin", tags=["equipo"])
Today = Annotated[date, Depends(get_today)]

# Contacts read from the CRM have no author: it does not say for sure who wrote.
CONTACTS_QUERY = """
SELECT c.id, c.fecha AS date, c.canal AS channel, c.nota AS note,
       u.nombre AS "by", c.origen AS source
FROM contacto c
LEFT JOIN usuario u ON u.id = c.registrado_por
WHERE c.profesor_id = %(case_id)s
ORDER BY c.fecha, c.id
"""

SAVE_CONTACT = """
INSERT INTO contacto (profesor_id, fecha, canal, registrado_por, nota)
VALUES (%(case_id)s, %(date)s, %(channel)s, %(author)s, %(note)s)
"""


def fetch_contacts(connection: psycopg.Connection, case_id: int) -> list[Contact]:
    """Oldest first, so the last one is the most recent."""
    rows = connection.execute(CONTACTS_QUERY, {"case_id": case_id})
    return [Contact(**row) for row in rows]


def load_teacher_contacts(
    connection: psycopg.Connection, code: str, case_id: int
) -> TeacherContacts:
    contacts = fetch_contacts(connection, case_id)
    return TeacherContacts(
        teacher_code=code,
        last_contact=contacts[-1] if contacts else None,
        contacts=contacts,
    )


def ensure_date_is_not_future(contact_date: date, today: date) -> None:
    if contact_date > today:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "contact_in_future",
            "La fecha del contacto no puede ser futura",
        )


@router.get("/teachers/{code}/contacts")
def list_contacts(code: str, connection: Connection) -> TeacherContacts:
    """Contactos del equipo con la profe, del más antiguo al más reciente, y el último."""
    case = find_case(connection, code)
    return load_teacher_contacts(connection, case.code, case.id)


@router.post("/teachers/{code}/contacts", status_code=status.HTTP_201_CREATED)
def add_contact(
    code: str, contact: ContactRequest, connection: Connection, today: Today
) -> TeacherContacts:
    """Registra a mano un contacto, también de un caso cerrado. Devuelve la lista actualizada."""
    case = find_case(connection, code)
    ensure_date_is_not_future(contact.date, today)
    params = {
        "case_id": case.id,
        "date": contact.date,
        "channel": contact.channel,
        "author": DEMO_STAFF_USER_ID,
        "note": contact.note,
    }
    connection.execute(SAVE_CONTACT, params)
    return load_teacher_contacts(connection, case.code, case.id)
