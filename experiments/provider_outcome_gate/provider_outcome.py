"""Fail-closed response eligibility for completed OpenAI-compatible turns.

No network calls, retries, tool execution or data mutation. Accept only
coherent terminal responses; preserve provider metadata by returning the
original message object. This does not authorize tools, validate semantics or
prove a deliverable was produced.
"""
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class Outcome:
    code: str
    message: dict[str, Any] | None = None

    @property
    def accepted(self) -> bool:
        return self.message is not None

def gate_response(response: Any) -> Outcome:
    if not isinstance(response, dict):
        return Outcome("invalid_response")
    choices = response.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return Outcome("invalid_choices")
    choice = choices[0]
    finish = choice.get("finish_reason")
    # Never examine or relay content from an explicitly incomplete turn.
    if finish == "length":
        return Outcome("incomplete_length")
    if finish == "content_filter":
        return Outcome("incomplete_content_filter")
    if finish not in ("stop", "tool_calls"):
        return Outcome("unsupported_finish")
    msg = choice.get("message")
    if not isinstance(msg, dict) or msg.get("role") != "assistant":
        return Outcome("invalid_message")
    calls = msg.get("tool_calls")
    if finish == "stop":
        if calls or not isinstance(msg.get("content"), str) or not msg["content"].strip():
            return Outcome("incoherent_stop")
        return Outcome("complete_text", msg)
    if not isinstance(calls, list) or not calls:
        return Outcome("incoherent_tools")
    ids = set()
    for call in calls:
        if not isinstance(call, dict) or call.get("type") != "function":
            return Outcome("invalid_tool_envelope")
        ident = call.get("id")
        func = call.get("function")
        if (not isinstance(ident, str) or not ident or ident in ids
            or not isinstance(func, dict) or not isinstance(func.get("name"), str)
            or not func["name"] or not isinstance(func.get("arguments"), str)):
            return Outcome("invalid_tool_envelope")
        ids.add(ident)
    return Outcome("complete_tool_turn", msg)

def gate_transport(http_status: int | None, error_kind: str | None,
                   observed_response: bool) -> str:
    """Classify only observed transport evidence, not inferred semantics."""
    if http_status is not None and not 200 <= http_status < 300:
        return "http_" + str(http_status)
    if error_kind == "URLError":
        return "transport_error"
    if error_kind:
        return "provider_error"
    if not observed_response:
        return "response_unobserved"
    return "response_observed"
