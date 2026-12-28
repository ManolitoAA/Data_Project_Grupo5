import datetime
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

ProgressStatus = Literal["completada", "validada", "rechazada"]
PhaseState = Literal["done", "current", "next", "archived"]
ReviewDecision = Literal["validada", "rechazada", "completada"]
Pace = Literal["on_track", "slow", "stalled"]
ContactChannel = Literal["llamada", "whatsapp", "email"]
ContactSource = Literal["manual", "crm"]
# Same limit as contacto.nota: a short summary, never the conversation (ADR-009).
ContactNote = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class ApiModel(BaseModel):
    """Python names in snake_case, JSON in camelCase (what the frontend reads)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    @field_validator("*")
    @classmethod
    def text_has_no_null_character(cls, value: object) -> object:
        # PostgreSQL cannot store it: without this, a 500 instead of a 422.
        if isinstance(value, str) and "\0" in value:
            raise ValueError("El texto tiene un carácter no válido")
        return value


class Material(ApiModel):
    type: str
    title: str
    url: str


class JourneyTask(ApiModel):
    id: int
    name: str
    description: str | None
    order: int
    is_required: bool
    is_milestone: bool
    requires_validation: bool
    is_final: bool
    is_extra: bool
    is_archived: bool
    # Only for the rules in journey.py: not sent to the frontend.
    archived_on: date | None = Field(default=None, exclude=True)
    progress_id: int | None
    progress_status: ProgressStatus | None
    completed_at: date | None
    note: str | None
    # Only for the traffic light (ADR-012): not sent to the frontend.
    reviewed_at: date | None = Field(default=None, exclude=True)
    # Only for the pending tasks of the current phase; null without enough history (ADR-012).
    pace: Pace | None = None
    materials: list[Material] = []


class JourneyPhase(ApiModel):
    id: int
    name: str
    order: int
    is_archived: bool
    archived_on: date | None = Field(default=None, exclude=True)
    state: PhaseState = "next"
    started_at: date | None = None
    completed_at: date | None = None
    tasks: list[JourneyTask]


class Journey(ApiModel):
    teacher_code: str
    program_id: int
    program: str
    country: str
    country_name: str
    status: str
    progress_percent: int
    days_in_current_phase: int | None
    # Traffic light: the pace of her worst pending task (ADR-012).
    pace: Pace | None = None
    current_phase_id: int | None
    phases: list[JourneyPhase]


class TaskCompletionRequest(ApiModel):
    is_completed: bool


class PendingValidation(ApiModel):
    progress_id: int
    teacher_code: str
    program_id: int
    program: str
    country: str
    phase_name: str
    task_name: str
    submitted_at: date


class ReviewRequest(ApiModel):
    decision: ReviewDecision
    note: str | None = None

    @model_validator(mode="after")
    def rejection_needs_a_note(self) -> "ReviewRequest":
        if self.decision == "rechazada" and not (self.note and self.note.strip()):
            raise ValueError(
                "Para rechazar una tarea hace falta una nota para la profe"
            )
        return self


class ReviewResult(ApiModel):
    progress_id: int
    progress_status: ProgressStatus
    teacher_code: str
    teacher_status: str


class TeacherFile(Journey):
    """The team's view of one teacher: her journey plus when her case started and its status."""

    started_at: date
    status_since: date
    slow_task_name: str | None


class TeamTeacher(ApiModel):
    teacher_code: str
    program_id: int
    program: str
    country: str
    status: str
    phase_id: int | None
    phase_name: str | None
    phase_order: int | None
    days_in_phase: int | None
    progress_percent: int
    pace: Pace | None
    slow_task_name: str | None


class PhaseDistribution(ApiModel):
    # A program name is only unique within its country: the id identifies it.
    program_id: int
    program: str
    country: str
    order: int
    phase_name: str
    teachers: int
    # Keyed by pace value ("on_track", "slow", "stalled"), as the traffic light names them.
    counts: dict[str, int]


class TeamOverview(ApiModel):
    counts: dict[str, int]
    teachers: list[TeamTeacher]
    distribution: list[PhaseDistribution]
    pending_validations: list[PendingValidation]


# The fields named "date" hide the class inside these models, hence datetime.date.
class Contact(ApiModel):
    id: int
    date: datetime.date
    channel: ContactChannel
    note: str | None
    by: str | None
    source: ContactSource


class TeacherContacts(ApiModel):
    teacher_code: str
    last_contact: Contact | None
    contacts: list[Contact]


class ContactRequest(ApiModel):
    date: datetime.date
    channel: ContactChannel
    note: ContactNote | None = None

    @model_validator(mode="after")
    def blank_note_is_no_note(self) -> "ContactRequest":
        self.note = self.note or None
        return self
