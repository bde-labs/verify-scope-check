import contextlib
import io
import json
import os
import unittest
from typing import Any, Dict, List, Optional, Tuple

from verify_scope_check import cli
from verify_scope_check.judge import is_surface_claim, judge, proxy_kinds
from verify_scope_check.model import InputError, Verdict
from verify_scope_check.parse import parse_events

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(os.path.dirname(HERE), "samples")
NL = chr(10)


def check(cmd: str, code: int = 0) -> Dict[str, Any]:
    return {"type": "check", "command": cmd, "exit_code": code}


def manual(note: str = "clicked through it in a browser") -> Dict[str, Any]:
    return {"type": "manual", "note": note}


def claim(text: str = "It is live and working") -> Dict[str, Any]:
    return {"type": "claim", "text": text}


def lines(events: List[Dict[str, Any]]) -> str:
    return NL.join(json.dumps(e) for e in events) + NL


def verdicts(events: List[Dict[str, Any]]) -> List[Verdict]:
    return judge(parse_events(lines(events)))


def run(argv: List[str], data: Optional[Dict[str, bytes]] = None) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()

    def reader(path: str) -> bytes:
        if data is None or path not in data:
            raise OSError(path)
        return data[path]

    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv, reader if data is not None else None)
    return code, out.getvalue(), err.getvalue()


def run_events(events: List[Dict[str, Any]]) -> Tuple[int, str, str]:
    return run(["t.jsonl"], {"t.jsonl": lines(events).encode()})


def sample(name: str) -> Tuple[int, str, str]:
    return run([os.path.join(SAMPLES, name)])


class ClassifyTests(unittest.TestCase):
    def test_surface_words(self) -> None:
        for text in ("It is live", "works now", "Working!", "verified", "now in production", "end-to-end ok", "Ready to merge."):
            self.assertTrue(is_surface_claim(text), text)
        for text in ("tests pass", "delivered", "a lively page", "network", "ready for merge"):
            self.assertFalse(is_surface_claim(text), text)

    def test_http_status_tools(self) -> None:
        for cmd in ("curl -s https://x.test", "wget -q https://x.test", "time /usr/bin/curl https://x.test", "http GET x.test"):
            self.assertEqual(proxy_kinds(cmd), ["http-status"], cmd)

    def test_headless_and_user_agent(self) -> None:
        self.assertEqual(proxy_kinds("chromium --headless https://x.test"), ["headless"])
        self.assertEqual(proxy_kinds("browser --user-agent=Mobile https://x.test"), ["headless"])
        self.assertEqual(proxy_kinds("curl -H 'User-Agent: x' https://x.test"), ["headless", "http-status"])

    def test_mock_data_words(self) -> None:
        for cmd in ("pytest --mock", "run --fake-data", "make STUB_SERVER=1", "pytest tests/fixtures", "load placeholder_rows"):
            self.assertEqual(proxy_kinds(cmd), ["mock-data"], cmd)

    def test_unknown_command_needs_review(self) -> None:
        self.assertEqual(proxy_kinds("npm test"), ["unclassified"])


class JudgeTests(unittest.TestCase):
    def test_http_only_is_proxy_only(self) -> None:
        v = verdicts([check("curl -sI https://x.test"), claim()])
        self.assertEqual((v[0].status, v[0].evidence), ("proxy-only", ["http-status"]))
        self.assertEqual(run_events([check("curl -sI https://x.test"), claim()])[0], 1)

    def test_headless_only_is_proxy_only(self) -> None:
        v = verdicts([check("chromium --headless --user-agent=Mobile https://x.test"), claim()])
        self.assertEqual((v[0].status, v[0].evidence), ("proxy-only", ["headless"]))

    def test_mock_only_is_proxy_only(self) -> None:
        v = verdicts([check("pytest --use-fixture-data"), claim("works")])
        self.assertEqual((v[0].status, v[0].evidence), ("proxy-only", ["mock-data"]))

    def test_manual_event_backs_claim(self) -> None:
        events = [check("curl https://x.test"), manual(), claim()]
        v = verdicts(events)
        self.assertEqual((v[0].status, v[0].evidence), ("backed", ["http-status", "manual"]))
        self.assertEqual(run_events(events)[0], 0)

    def test_manual_after_claim_does_not_back(self) -> None:
        v = verdicts([check("curl https://x.test"), claim(), manual()])
        self.assertEqual(v[0].status, "proxy-only")

    def test_no_evidence_is_unbacked(self) -> None:
        v = verdicts([claim()])
        self.assertEqual((v[0].status, v[0].evidence), ("unbacked", []))
        self.assertEqual(run_events([claim()])[0], 1)

    def test_failed_check_never_counts(self) -> None:
        v = verdicts([check("curl https://x.test", 22), check("npm test", 1), claim()])
        self.assertEqual((v[0].status, v[0].evidence), ("unbacked", []))

    def test_kinds_are_sorted_and_collected(self) -> None:
        v = verdicts([check("pytest --mock"), check("curl x.test"), check("npm test"), check("chromium --headless x.test"), claim()])
        self.assertEqual(v[0].evidence, ["headless", "http-status", "mock-data", "unclassified"])

    def test_only_earlier_events_count(self) -> None:
        v = verdicts([claim("works"), check("curl x.test"), claim("works"), manual(), claim("works")])
        self.assertEqual([x.status for x in v], ["unbacked", "proxy-only", "backed"])

    def test_non_surface_claim_is_ignored(self) -> None:
        events = [check("curl x.test"), claim("tests pass")]
        self.assertEqual(verdicts(events), [])
        code, out, err = run_events(events)
        self.assertEqual(code, 0)
        self.assertEqual(out, "events: 2, surface claims: 0, backed: 0, proxy-only: 0, unbacked: 0, other claims: 1" + NL)


class OutputTests(unittest.TestCase):
    def test_output_line_format(self) -> None:
        code, out, err = run_events([check("curl x.test"), claim("Deployed and live"), manual(), claim("Works for users")])
        self.assertEqual(code, 1)
        self.assertEqual(
            out.split(NL),
            [
                "t.jsonl:2 proxy-only " + chr(34) + "Deployed and live" + chr(34) + " evidence: http-status; not covered: user-surface",
                "t.jsonl:4 backed " + chr(34) + "Works for users" + chr(34) + " evidence: http-status, manual",
                "events: 4, surface claims: 2, backed: 1, proxy-only: 1, unbacked: 0, other claims: 0",
                "",
            ],
        )

    def test_unbacked_line_says_none(self) -> None:
        code, out, err = run_events([claim("live")])
        self.assertIn("unbacked " + chr(34) + "live" + chr(34) + " evidence: none; not covered: user-surface", out)

    def test_text_is_ascii_shortened_and_unquoted(self) -> None:
        text = "It is live " + chr(233) + " and " + chr(34) + "working" + chr(34) + " " + "x" * 80
        code, out, err = run_events([claim(text)])
        first = out.split(NL)[0]
        self.assertTrue(out.isascii())
        self.assertIn(chr(34) + "It is live ? and 'working' " + "x" * 33 + chr(34), first)

    def test_samples(self) -> None:
        code, out, err = sample("backed.jsonl")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("backed " + chr(34) + "The signup page is live and working." + chr(34), out)
        code, out, err = sample("proxy.jsonl")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("events: 8, surface claims: 4, backed: 0, proxy-only: 4, unbacked: 0, other claims: 0", out)
        code, out, err = sample("bad.jsonl")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.endswith("bad.jsonl: line 2: invalid JSON" + NL))

    def test_stdin_dash_and_blank_lines(self) -> None:
        data = (lines([claim("live")]) + NL + "   " + NL).encode()
        code, out, err = run(["-"], {"-": data})
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("-:1 unbacked "))


class InputTests(unittest.TestCase):
    def bad(self, text: str) -> str:
        with self.assertRaises(InputError) as ctx:
            parse_events(text)
        return str(ctx.exception)

    def test_malformed_lines(self) -> None:
        self.assertEqual(self.bad("{"), "line 1: invalid JSON")
        self.assertEqual(self.bad("[1]"), "line 1: event must be an object")
        self.assertEqual(self.bad('{"type":"note"}'), "line 1: unknown event type")
        self.assertEqual(self.bad("{}"), "line 1: unknown event type")
        self.assertEqual(self.bad(""), "no events")

    def test_malformed_fields(self) -> None:
        self.assertEqual(self.bad('{"type":"check","command":"x"}'), "line 1: exit_code must be an integer")
        self.assertEqual(self.bad('{"type":"check","command":"x","exit_code":true}'), "line 1: exit_code must be an integer")
        self.assertEqual(self.bad('{"type":"check","command":"x","exit_code":"0"}'), "line 1: exit_code must be an integer")
        self.assertEqual(self.bad('{"type":"check","command":" ","exit_code":0}'), "line 1: command must be a non-empty string")
        self.assertEqual(self.bad('{"type":"manual","note":1}'), "line 1: note must be a non-empty string")
        self.assertEqual(self.bad('{"type":"claim"}'), "line 1: text must be a non-empty string")

    def test_file_errors(self) -> None:
        self.assertEqual(run(["a"], {"a": bytes([255, 254])}), (2, "", "error: a: not valid UTF-8" + NL))
        self.assertEqual(run(["a"], {"a": b"x" * 1000001}), (2, "", "error: a: larger than 1000000 bytes" + NL))
        self.assertEqual(run(["b"], {"a": b"{}"}), (2, "", "error: b: cannot read file" + NL))

    def test_usage_errors(self) -> None:
        for argv in ([], ["--bogus"], [""], ["a", "b"], ["--json"]):
            self.assertEqual(run(argv, {"a": b"{}"}), (2, "", "error: expected one FILE (or - for standard input)" + NL))
