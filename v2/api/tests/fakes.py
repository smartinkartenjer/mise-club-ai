"""A scripted stand-in for Claude, so agent plumbing can be tested without API calls or cost."""

from __future__ import annotations

from collections.abc import Iterable

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class ScriptedChat(GenericFakeChatModel):
    """Replays a list of AIMessages (which may contain tool calls), one per model call."""

    def bind_tools(self, tools, **kwargs):  # create_agent binds tools; the script already knows them
        return self

    @classmethod
    def from_script(cls, steps: Iterable[AIMessage | str]) -> "ScriptedChat":
        msgs = [s if isinstance(s, AIMessage) else AIMessage(content=s) for s in steps]
        return cls(messages=iter(msgs))


def call(name: str, args: dict, call_id: str = "c1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])
