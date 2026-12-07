from dataclasses import dataclass
from typing import List, Optional

NL = chr(10)
MAX_BYTES = 1000000
MAX_EVENTS = 20000
SURFACE_PHRASES = ("live", "working", "works", "verified", "in production", "end to end", "ready to merge")
HTTP_TOOLS = ("curl", "wget", "http", "https", "httpie", "xh", "invoke-webrequest", "iwr")
MOCK_WORDS = ("mock", "mocks", "mocked", "fake", "fakes", "faked", "stub", "stubs", "stubbed", "fixture", "fixtures", "placeholder", "placeholders")
UA_MARKS = ("user-agent", "user agent", "useragent", "user_agent")
STATUSES = ("backed", "proxy-only", "unbacked")


class InputError(Exception):
    pass


@dataclass
class Event:
    line: int
    kind: str
    text: str
    exit_code: Optional[int]


@dataclass
class Verdict:
    line: int
    text: str
    status: str
    evidence: List[str]
