"""The provider-neutral message format (A-04, A-09, A-11).

The core only knows these models. Each provider adapter translates them to and
from its own API.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictFrozenModel(BaseModel):
    """Base configuration shared by all provider-neutral models."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class TextBlock(StrictFrozenModel):
    """Text written by the user or the model, or returned by a tool."""

    type: Literal["text"] = "text"
    text: str


class ToolCallBlock(StrictFrozenModel):
    """The model asks for a tool to be run."""

    type: Literal["tool_call"] = "tool_call"
    tool_call_id: str
    name: str
    arguments: dict[str, Any] | None = None
    raw_arguments: str | None = None

    @model_validator(mode="after")
    def _arguments_are_defined_exactly_once(self) -> "ToolCallBlock":
        if (self.arguments is None) == (self.raw_arguments is None):
            raise ValueError("exactly one of arguments and raw_arguments must be set")
        return self


class ToolResultBlock(StrictFrozenModel):
    """What came back from a tool call, including failures."""

    type: Literal["tool_result"] = "tool_result"
    tool_call_id: str
    content: list[TextBlock]
    is_error: bool = False


class ProviderBlock(StrictFrozenModel):
    """Content only one provider understands, kept exactly as received (A-11)."""

    type: Literal["provider"] = "provider"
    data: dict[str, Any]


Block = Annotated[
    TextBlock | ToolCallBlock | ToolResultBlock | ProviderBlock,
    Field(discriminator="type"),
]


class Author(StrictFrozenModel):
    """The provider and model that wrote an assistant message (A-11)."""

    provider: str
    model: str


class Message(StrictFrozenModel):
    """One entry in the conversation history."""

    role: Literal["user", "assistant", "tool"]
    content: list[Block]
    author: Author | None = None

    @model_validator(mode="after")
    def _author_matches_role(self) -> "Message":
        if (self.role == "assistant") != (self.author is not None):
            raise ValueError(
                "assistant messages must have an author; other roles must not"
            )
        return self


# NOT IN THIS FILE: the system prompt (passed separately), and the stop reason
# and token usage (they describe a provider call, so they come in step 4 of v0).
