"""The inputs of the agent tools. Hermes builds the schema the model sees from these classes."""

from __future__ import annotations

from typing import Annotated, Any

from hermes_sdk import ToolParams
from pydantic import BeforeValidator, Field, model_validator


def _text(value: Any) -> Any:
    """Models often send a uid as a number."""
    return str(value) if isinstance(value, int) and not isinstance(value, bool) else value


Uid = Annotated[str, BeforeValidator(_text)]


class Inputs(ToolParams, extra="ignore"):
    """Unknown keys are ignored and null means: not given. Small models send both."""

    @model_validator(mode="before")
    @classmethod
    def _without_null(cls, data: Any) -> Any:
        return {k: v for k, v in data.items() if v is not None} if isinstance(data, dict) else data


class ListMails(Inputs):
    folder: str = Field("INBOX", description="IMAP folder, default INBOX")
    limit: int = Field(20, description="Maximum number of mails, default 20")
    offset: int = Field(0, description="Number of mails to skip (paging)")
    unread_only: bool = Field(False, description="Only unread mails, default false")


class ReadMail(Inputs):
    uid: Uid = Field(description='uid of the mail, as a string, e.g. "2672"')
    folder: str = Field("INBOX", description="IMAP folder, default INBOX")
    mark_seen: bool = Field(True, description="Mark as read, default true")
    max_chars: int = Field(6000, description="Maximum text length, default 6000")


class Triage(Inputs):
    folder: str = Field("INBOX", description="IMAP folder, default INBOX")
    limit: int = Field(20, description="Maximum number of mails, default 20")
    include_read: bool = Field(False, description="Also list read mails, default false")


class PrepareReply(Inputs):
    uid: Uid = Field(description='uid of the mail (from brieftaube_triage), as a string, e.g. "2672"')
    folder: str = Field("INBOX", description="IMAP folder, default INBOX")


class CreateDraft(Inputs):
    body: str = Field(description="Plain-text mail body the user will review")
    case_id: str = Field("", description="case_id from brieftaube_prepare_reply")
    subject: str = Field("", description="Subject that says what the reply is about, without Re: (empty with case_id: Re: and the old subject)")
    to: str = Field("", description="Recipient (only without case_id)")
    replace_existing: bool = Field(False, description=(
        "Default false: a mail that already has a draft gets no second one. Set true only when the "
        "user asks in this chat for a new or changed draft; an open draft is then discarded. Never "
        "set it in a scheduled job."))


class DeleteMail(Inputs):
    uid: Uid = Field(description='uid of the mail, as a string, e.g. "2672"')
    folder: str = Field("INBOX", description="Folder of the mail, default INBOX")
