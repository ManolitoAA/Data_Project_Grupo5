"""JSON of the journey configuration screen (/admin, issue #42). Contract: docs/api/contrato-admin.md."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, ConfigDict, Field, StringConstraints

from app.schemas import ApiModel

VersionStatus = Literal["borrador", "publicada", "reemplazada"]
MaterialType = Literal["video", "pdf", "imagen"]


# Same maximum lengths as db/schema.sql.
Name100 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Name150 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)
]
Title200 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Url = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^https?://\S+$", max_length=500),
]


CountryCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z]{2}$"),
    AfterValidator(str.upper),
]
Position = Annotated[int, Field(gt=0)]


class UpdateModel(ApiModel):
    """Body of a PATCH: only the fields that change (read it with exclude_unset).

    The None defaults only mean "not sent": an explicit null is a 422 unless the type allows it.
    Unknown fields are rejected, so nobody believes they changed something that is not editable here.
    """

    model_config = ConfigDict(extra="forbid")


class Problem(ApiModel):
    code: str
    message: str


class Country(ApiModel):
    id: int
    code: str
    name: str
    is_active: bool


class CountryCreate(ApiModel):
    code: CountryCode
    name: Name100


class CountryUpdate(UpdateModel):
    name: Name100 = None
    is_active: bool = None


class VersionSummary(ApiModel):
    id: int
    number: int
    status: VersionStatus
    published_at: datetime | None
    phase_count: int
    task_count: int


class Program(ApiModel):
    id: int
    country_id: int
    country_name: str
    name: str
    is_active: bool
    draft_version_id: int | None
    published_version_id: int | None
    versions: list[VersionSummary]


class ProgramCreate(ApiModel):
    country_id: int
    name: Name100
    copy_from_version_id: int | None = None


class ProgramUpdate(UpdateModel):
    name: Name100 = None


class Material(ApiModel):
    id: int
    title: str
    type: MaterialType
    url: str
    archived_at: datetime | None
    archive_reason: str | None = None


class MaterialCreate(ApiModel):
    title: Title200
    type: MaterialType
    url: Url


class MaterialUpdate(UpdateModel):
    title: Title200 = None
    type: MaterialType = None
    url: Url = None


class Task(ApiModel):
    id: int
    name: str
    description: str | None
    order: int
    is_milestone: bool
    is_mandatory: bool
    requires_validation: bool
    is_final: bool
    archived_at: datetime | None
    archive_reason: str | None = None
    is_new: bool
    materials: list[Material] = Field(default_factory=list)


class TaskCreate(ApiModel):
    name: Name150
    description: str | None = None
    order: Position
    is_milestone: bool = False
    is_mandatory: bool = True
    requires_validation: bool = False
    is_final: bool = False


class TaskUpdate(UpdateModel):
    name: Name150 = None
    description: str | None = None
    is_milestone: bool = None
    is_mandatory: bool = None
    requires_validation: bool = None
    is_final: bool = None


class TaskOrder(ApiModel):
    task_ids: list[int]


class Phase(ApiModel):
    id: int
    name: str
    order: int
    archived_at: datetime | None
    archive_reason: str | None = None
    tasks: list[Task] = Field(default_factory=list)


class PhaseCreate(ApiModel):
    name: Name150
    order: Position


class PhaseUpdate(UpdateModel):
    name: Name150 = None


class PhaseOrder(ApiModel):
    phase_ids: list[int]


class VersionTree(ApiModel):
    id: int
    program_id: int
    program_name: str
    country_name: str
    is_program_active: bool
    number: int
    status: VersionStatus
    published_at: datetime | None
    phases: list[Phase]
    versions: list[VersionSummary]
    publish_issues: list[Problem]
