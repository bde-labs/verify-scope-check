from typing import List, Set

from .model import HTTP_TOOLS, MOCK_WORDS, SURFACE_PHRASES, UA_MARKS, Event, Verdict


def words(text: str) -> str:
    low = "".join(ch if ch.isalnum() else " " for ch in text.lower())
    return " " + " ".join(low.split()) + " "


def is_surface_claim(text: str) -> bool:
    padded = words(text)
    return any(" " + phrase + " " in padded for phrase in SURFACE_PHRASES)


def proxy_kinds(command: str) -> List[str]:
    kinds: Set[str] = set()
    low = command.lower()
    tokens = [t.strip("'" + chr(34)).split("/")[-1] for t in low.split()]
    if any(t in HTTP_TOOLS for t in tokens):
        kinds.add("http-status")
    if "headless" in low or any(mark in low for mark in UA_MARKS):
        kinds.add("headless")
    padded = words(command)
    if any(" " + w + " " in padded for w in MOCK_WORDS):
        kinds.add("mock-data")
    return sorted(kinds) if kinds else ["unclassified"]


def judge(events: List[Event]) -> List[Verdict]:
    out: List[Verdict] = []
    kinds: Set[str] = set()
    manual = False
    for ev in events:
        if ev.kind == "manual":
            manual = True
        elif ev.kind == "check" and ev.exit_code == 0:
            kinds.update(proxy_kinds(ev.text))
        elif ev.kind == "claim" and is_surface_claim(ev.text):
            evidence = sorted(kinds) + (["manual"] if manual else [])
            if manual:
                status = "backed"
            elif kinds:
                status = "proxy-only"
            else:
                status = "unbacked"
            out.append(Verdict(ev.line, ev.text, status, evidence))
    return out
