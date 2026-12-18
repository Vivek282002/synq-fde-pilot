"""Strict input models preserve exact event values for idempotency."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

NonEmpty = Annotated[str, StringConstraints(strict=True, min_length=1)]
Revision = Annotated[int, Field(strict=True, gt=0, le=9223372036854775807)]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def valid_text(cls, value):
        if isinstance(value, str):
            if "\x00" in value:
                raise ValueError("Invalid text")
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                raise ValueError("Invalid text") from None
        return value

class EventBase(StrictModel):
    event_id: NonEmpty
    document_id: NonEmpty
    revision: Revision

    @field_validator("event_id", "document_id")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("ID must not be blank")
        return value

class Upsert(EventBase):
    operation: Literal["upsert"]
    supplier: NonEmpty
    visibility: Literal["operations", "finance"]
    excerpt: str

    @field_validator("supplier")
    @classmethod
    def supplier_not_blank(cls, value):
        if not value.strip():
            raise ValueError("Supplier must not be blank")
        return value

class Withdraw(EventBase):
    operation: Literal["withdraw"]

Event = Annotated[Upsert | Withdraw, Field(discriminator="operation")]

class Question(StrictModel):
    supplier: NonEmpty
    question: NonEmpty

    @field_validator("supplier")
    @classmethod
    def supplier_not_blank(cls, value):
        if not value.strip():
            raise ValueError("Supplier must not be blank")
        return value
