from pydantic import Field

from src.common.schemas import Schema


class Chat(Schema):
    id: int
    type: str


class Sender(Schema):
    language_code: str | None = None


class Message(Schema):
    chat: Chat
    sender: Sender | None = Field(None, alias="from")
    text: str | None = None


class Update(Schema):
    """Only the parts of a Telegram update the bot uses."""

    message: Message | None = None
