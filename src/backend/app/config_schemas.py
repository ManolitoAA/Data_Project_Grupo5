"""JSON of the journey configuration screen (/admin, issue #42). Contract: docs/api/contrato-admin.md."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints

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


class Material(ApiModel):
    id: int
    title: str
    type: MaterialType
    url: str
    archived_at: datetime | None


class MaterialCreate(ApiModel):
    title: Title200
    type: MaterialType
    url: Url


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


class Phase(ApiModel):
    id: int
    name: str
    order: int
    archived_at: datetime | None
    tasks: list[Task] = Field(default_factory=list)


class PhaseCreate(ApiModel):
    name: Name150
    order: Position


class VersionTree(ApiModel):
    id: int
    program_id: int
    program_name: str
    country_name: str
    number: int
    status: VersionStatus
    published_at: datetime | None
    phases: list[Phase]
    versions: list[VersionSummary]
    publish_issues: list[Problem]
