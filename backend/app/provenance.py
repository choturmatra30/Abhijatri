"""Where a published fact came from (PF 17), as every public response shows it."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models import SourceType


class Provenance(BaseModel):
    """Public source metadata. Researcher and reviewer names stay internal."""

    model_config = ConfigDict(from_attributes=True)

    source_type: SourceType
    source_ref: str
    publisher: str
    effective_on: date
    verified_on: date
    next_review_on: date | None
    licence: str
