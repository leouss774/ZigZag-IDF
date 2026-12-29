"""Messages between agents, after FIPA ACL.

Large shared data (places, travel times, the plan) stays in the graph state, used as a
blackboard. Decisions go from one agent to another as messages. A message advises: the
receiver decides, and may refuse. No hard rule depends on a message arriving.
"""

import uuid
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

ONTOLOGY = "zigzag-trip"

TRAVELLER = "traveller"
GUARDIAN = "guardian"
RECOMMENDER = "recommender"
PLANNER = "planner"
VALIDATOR = "validator"
REPLANNER = "replanner"


class Performative(StrEnum):
    REQUEST = "request"
    AGREE = "agree"
    REFUSE = "refuse"
    INFORM = "inform"
    FAILURE = "failure"
    PROPOSE = "propose"
    ACCEPT_PROPOSAL = "accept-proposal"
    REJECT_PROPOSAL = "reject-proposal"
    NOT_UNDERSTOOD = "not-understood"


class AgentMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    performative: Performative
    sender: str
    receiver: str
    content: dict[str, Any] = Field(default_factory=dict)
    conversation_id: str = "local"
    protocol: str = "fipa-request"
    in_reply_to: str | None = None
    language: str = "json"
    ontology: str = ONTOLOGY


def message(
    state: Mapping[str, Any],
    performative: Performative,
    sender: str,
    receiver: str,
    content: dict[str, Any],
    *,
    reply_to: Mapping[str, Any] | None = None,
    protocol: str = "fipa-request",
) -> dict[str, Any]:
    """Build one message in the current conversation, as a JSON-friendly dict."""
    return AgentMessage(
        performative=performative,
        sender=sender,
        receiver=receiver,
        content=content,
        conversation_id=str(state.get("conversation_id") or "local"),
        protocol=protocol,
        in_reply_to=reply_to["message_id"] if reply_to else None,
    ).model_dump(mode="json")


def posted(state: Mapping[str, Any], *new: dict[str, Any]) -> list[dict[str, Any]]:
    """The log with ``new`` messages appended, to return as the ``messages`` state key."""
    return [*(state.get("messages") or []), *new]


def inbox(
    state: Mapping[str, Any], receiver: str, *performatives: Performative
) -> list[dict[str, Any]]:
    """Messages of the current conversation addressed to ``receiver``, oldest first."""
    conversation = str(state.get("conversation_id") or "local")
    return [
        m
        for m in state.get("messages") or []
        if m["receiver"] == receiver
        and m["conversation_id"] == conversation
        and (not performatives or m["performative"] in performatives)
    ]


def format_log(messages: Sequence[Mapping[str, Any]]) -> str:
    """One readable line per message, for the demo."""
    lines = []
    for m in messages:
        details = ", ".join(f"{key}={value}" for key, value in m["content"].items())
        lines.append(
            f"[{m['conversation_id'][-8:]}] {m['sender']} -> {m['receiver']}: "
            f"{m['performative'].upper()} {details}"
        )
    return "\n".join(lines)
