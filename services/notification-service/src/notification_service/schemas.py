"""Response bodies. JSON uses camelCase like the other services."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class NotificationOut(CamelModel):
    id: int
    #: EXERCISE_ASSIGNED or EXERCISE_DUE_SOON
    kind: str
    title: str
    body: str
    link: str | None
    created_at: datetime
    read: bool


class InboxOut(CamelModel):
    unread: int
    items: list[NotificationOut]
