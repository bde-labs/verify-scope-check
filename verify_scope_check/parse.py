import json
from typing import Any, Dict, List

from .model import MAX_EVENTS, Event, InputError


def read_text(raw: bytes, limit: int) -> str:
    if len(raw) > limit:
        raise InputError("larger than " + str(limit) + " bytes")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("not valid UTF-8")


def text_field(obj: Dict[str, Any], key: str, line: int) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or value.strip() == "":
        raise InputError("line " + str(line) + ": " + key + " must be a non-empty string")
    return value


def parse_events(text: str) -> List[Event]:
    events: List[Event] = []
    for number, raw in enumerate(text.split(chr(10)), 1):
        if raw.strip() == "":
            continue
        try:
            obj = json.loads(raw)
        except (ValueError, RecursionError):
            raise InputError("line " + str(number) + ": invalid JSON")
        if not isinstance(obj, dict):
            raise InputError("line " + str(number) + ": event must be an object")
        kind = obj.get("type")
        if kind == "check":
            code = obj.get("exit_code")
            if isinstance(code, bool) or not isinstance(code, int):
                raise InputError("line " + str(number) + ": exit_code must be an integer")
            events.append(Event(number, kind, text_field(obj, "command", number), code))
        elif kind == "manual":
            events.append(Event(number, kind, text_field(obj, "note", number), None))
        elif kind == "claim":
            events.append(Event(number, kind, text_field(obj, "text", number), None))
        else:
            raise InputError("line " + str(number) + ": unknown event type")
        if len(events) > MAX_EVENTS:
            raise InputError("more than " + str(MAX_EVENTS) + " events")
    if not events:
        raise InputError("no events")
    return events
