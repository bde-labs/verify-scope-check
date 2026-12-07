import sys
from typing import Callable, List, Optional

from .judge import judge
from .model import MAX_BYTES, NL, InputError
from .parse import parse_events, read_text

USAGE = "error: expected one FILE (or - for standard input)"
SHOWN = 60


def read_file(path: str) -> bytes:
    if path == "-":
        return sys.stdin.buffer.read(MAX_BYTES + 1)
    with open(path, "rb") as fh:
        return fh.read(MAX_BYTES + 1)


def ascii_text(value: str) -> str:
    return "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in value)


def shorten(text: str) -> str:
    one = ascii_text(" ".join(text.split())).replace(chr(34), chr(39))
    return one[:SHOWN]


def main(argv: List[str], read: Optional[Callable[[str], bytes]] = None) -> int:
    reader = read or read_file
    if len(argv) != 1 or argv[0] == "" or (argv[0].startswith("--") and argv[0] != "-"):
        sys.stderr.write(USAGE + NL)
        return 2
    path = argv[0]
    try:
        events = parse_events(read_text(reader(path), MAX_BYTES))
    except OSError:
        sys.stderr.write("error: " + ascii_text(path) + ": cannot read file" + NL)
        return 2
    except InputError as exc:
        sys.stderr.write("error: " + ascii_text(path) + ": " + ascii_text(str(exc)) + NL)
        return 2
    verdicts = judge(events)
    counts = {"backed": 0, "proxy-only": 0, "unbacked": 0}
    for v in verdicts:
        counts[v.status] += 1
        line = ascii_text(path) + ":" + str(v.line) + " " + v.status + " " + chr(34) + shorten(v.text) + chr(34) + " evidence: " + (", ".join(v.evidence) if v.evidence else "none")
        if "manual" not in v.evidence:
            line += "; not covered: user-surface"
        print(line)
    other = sum(1 for e in events if e.kind == "claim") - len(verdicts)
    print("events: " + str(len(events)) + ", surface claims: " + str(len(verdicts)) + ", backed: " + str(counts["backed"]) + ", proxy-only: " + str(counts["proxy-only"]) + ", unbacked: " + str(counts["unbacked"]) + ", other claims: " + str(other))
    return 0 if counts["proxy-only"] + counts["unbacked"] == 0 else 1


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:])
