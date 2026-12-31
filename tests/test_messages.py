import json
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from satchel.core.messages import (
    Author,
    Message,
    ProviderBlock,
    TextBlock,
    ToolCallBlock,
    ToolResultBlock,
)

HISTORY = TypeAdapter(list[Message])

CLAUDE = Author(provider="claude", model="some-claude-model")
GROQ = Author(provider="groq", model="some-groq-model")

THINKING = {
    "type": "thinking",
    "thinking": "Look in the notes, then for the file.",
    "signature": "c2lnbmF0dXJl",
    "nested": {"list": [1, 2.5, None, True], "text": "ünïcode"},
}


def conversation() -> list[Message]:
    """Two tool calls in one turn, one of which fails, then a second provider."""
    return [
        Message(role="user", content=[TextBlock(text="Is there a backup.sh?")]),
        Message(
            role="assistant",
            author=CLAUDE,
            content=[
                ProviderBlock(data=THINKING),
                TextBlock(text="Let me check."),
                ToolCallBlock(
                    tool_call_id="t1",
                    name="search_knowledge_base",
                    arguments={"query": "backups"},
                ),
                ToolCallBlock(
                    tool_call_id="t2",
                    name="read_file",
                    arguments={"path": "backup.sh"},
                ),
            ],
        ),
        Message(
            role="tool",
            content=[
                ToolResultBlock(
                    tool_call_id="t1", content=[TextBlock(text="Back up weekly.")]
                ),
                ToolResultBlock(
                    tool_call_id="t2",
                    content=[TextBlock(text="File not found: backup.sh")],
                    is_error=True,
                ),
            ],
        ),
        Message(role="assistant", author=GROQ, content=[TextBlock(text="No.")]),
    ]


# Round trips


def test_a_conversation_survives_json() -> None:
    history = conversation()

    assert HISTORY.validate_json(HISTORY.dump_json(history)) == history


def test_blocks_keep_their_class_and_order() -> None:
    loaded = HISTORY.validate_json(HISTORY.dump_json(conversation()))

    assert [type(block) for block in loaded[1].content] == [
        ProviderBlock,
        TextBlock,
        ToolCallBlock,
        ToolCallBlock,
    ]


def test_provider_data_comes_back_unchanged() -> None:
    block = ProviderBlock(data=THINKING)

    assert ProviderBlock.model_validate_json(block.model_dump_json()).data == THINKING


def test_tool_result_content_is_a_list_of_labelled_parts() -> None:
    # A saved result must already have this shape for an image part to be added
    # later without breaking old sessions (A-09).
    block = ToolResultBlock(tool_call_id="t1", content=[TextBlock(text="done")])

    assert json.loads(block.model_dump_json())["content"] == [
        {"type": "text", "text": "done"}
    ]


# Tool calls: parsed arguments or the text that could not be parsed, never both


@pytest.mark.parametrize("arguments", [{}, {"path": "a.txt"}])
def test_a_tool_call_can_have_parsed_arguments(arguments: dict[str, Any]) -> None:
    block = ToolCallBlock(tool_call_id="t1", name="tool", arguments=arguments)

    assert block.arguments == arguments
    assert block.raw_arguments is None


@pytest.mark.parametrize("raw", ["", '{"path": "a'])
def test_a_broken_tool_call_has_no_arguments(raw: str) -> None:
    block = ToolCallBlock(tool_call_id="t1", name="tool", raw_arguments=raw)

    assert block.arguments is None
    assert block.raw_arguments == raw


@pytest.mark.parametrize("arguments", [{}, {"path": "a.txt"}])
def test_a_tool_call_cannot_have_both(arguments: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="exactly one of"):
        ToolCallBlock(
            tool_call_id="t1", name="tool", arguments=arguments, raw_arguments="{"
        )


def test_a_tool_call_cannot_have_neither() -> None:
    with pytest.raises(ValidationError, match="exactly one of"):
        ToolCallBlock(tool_call_id="t1", name="tool")


def test_a_tool_result_is_a_success_by_default() -> None:
    assert ToolResultBlock(tool_call_id="t1", content=[]).is_error is False


# Authors


def test_an_assistant_message_needs_an_author() -> None:
    with pytest.raises(ValidationError, match="must have an author"):
        Message(role="assistant", content=[TextBlock(text="hi")])


@pytest.mark.parametrize("role", ["user", "tool"])
def test_other_messages_cannot_have_an_author(role: str) -> None:
    with pytest.raises(ValidationError, match="other roles must not"):
        Message.model_validate({"role": role, "content": [], "author": CLAUDE})


# Strictness


def test_the_system_prompt_is_not_a_message() -> None:
    with pytest.raises(ValidationError, match="role"):
        Message.model_validate({"role": "system", "content": []})


def test_an_unknown_block_type_is_rejected() -> None:
    with pytest.raises(ValidationError, match="'video' found using 'type'"):
        Message.model_validate({"role": "user", "content": [{"type": "video"}]})


def test_an_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        TextBlock.model_validate({"text": "hi", "colour": "red"})


def test_fields_cannot_be_reassigned() -> None:
    message = Message(role="user", content=[TextBlock(text="hi")])

    with pytest.raises(ValidationError, match="frozen"):
        message.content = []  # type: ignore[misc]
