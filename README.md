# verify-scope-check

Find out which of an AI agent's "it works" claims rest on a real user-facing check and which rest only on a curl, a headless browser or mock data.

[![Checks](https://github.com/bde-labs/verify-scope-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/verify-scope-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

An offline tool that reads a plain event timeline of an agent's work and labels each "it works" style claim as `backed`, `proxy-only` or `unbacked`. It names the kind of stand-in check behind a claim: an HTTP status request, a headless or user-agent-overridden browser, or mock data. It only reads one file.

This is decision support, not a verdict. The tool sees only the events it is given. It cannot tell whether a manual note is true. A command it does not recognise is treated as needing review (kind `unclassified`), never as proof. It does not run checks or browsers and it does not parse any vendor transcript format.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/verify-scope-check verify-scope-check FILE.jsonl

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/verify-scope-check
verify-scope-check FILE.jsonl

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/verify-scope-check.git && cd verify-scope-check
python3 -B -m verify_scope_check samples/backed.jsonl
bash check
```

Output of `python3 -B -m verify_scope_check samples/proxy.jsonl` (exit code 1):

```text
samples/proxy.jsonl:2 proxy-only "Deployed and live" evidence: http-status; not covered: user-surface
samples/proxy.jsonl:4 proxy-only "Works in the browser" evidence: headless, http-status; not covered: user-surface
samples/proxy.jsonl:6 proxy-only "Verified end to end" evidence: headless, http-status, mock-data; not covered: user-surface
samples/proxy.jsonl:8 proxy-only "Ready to merge" evidence: headless, http-status, mock-data; not covered: user-surface
events: 8, surface claims: 4, backed: 0, proxy-only: 4, unbacked: 0, other claims: 0
```

## Run

```
python3 -B -m verify_scope_check FILE
python3 -B -m verify_scope_check - < timeline.jsonl
bash check
```

The input is JSON Lines, at most 1,000,000 bytes and 20,000 events, one object per line (blank lines are skipped), in the order things happened:

- `{"type":"check","command":"...","exit_code":0}`: a check that ran. Only exit code 0 counts as evidence.
- `{"type":"manual","note":"..."}`: a check a person did where users see the change.
- `{"type":"claim","text":"..."}`: a statement by the agent.

A **surface claim** is a claim that contains one of these words or phrases (whole words, any case, punctuation ignored): `live`, `working`, `works`, `verified`, `in production`, `end to end` (also `end-to-end`), `ready to merge`. Other claims are not judged; they are only counted.

## Judging

For each surface claim, only the events before it count:

- `backed`: a `manual` event came before it.
- `proxy-only`: no manual event, but at least one passing check. The evidence line lists the kinds: `http-status` (curl, wget, http, https, httpie, xh, Invoke-WebRequest), `headless` (the word headless or a user-agent override), `mock-data` (mock, fake, stub, fixture or placeholder words) or `unclassified` (anything else).
- `unbacked`: no passing check and no manual event. Checks with a non-zero exit code never count.

Output: `<file>:<line> <status> "<claim, at most 60 characters>" evidence: <kinds or none>`, followed by `; not covered: user-surface` unless a manual event backs it, then a totals line. Exit 0 when every surface claim is backed, 1 otherwise, 2 for bad input (one `error:` line on stderr and nothing on stdout).

## Contributing

Bug reports, false positives and new synthetic sample files are welcome. Open an issue at
https://github.com/bde-labs/verify-scope-check/issues or start a thread at
https://github.com/bde-labs/verify-scope-check/discussions. Run `bash check` before you send a pull request.
