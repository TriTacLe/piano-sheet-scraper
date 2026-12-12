import subprocess

import pytest

from piano.printer import PrintError, send


def run_with(results):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return results[cmd[0]]

    return run, calls


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


def test_missing_cups_names_prepared_file():
    with pytest.raises(PrintError, match="CUPS is not installed.*/tmp/x.pdf"):
        send("/tmp/x.pdf", which=lambda name: None)


def test_lp_failure_shows_lpstat():
    # Fake lp/lpstat output, not real CUPS wording.
    run, _ = run_with(
        {
            "lp": done(1, err="lp: No default destination."),
            "lpstat": done(0, out="no system default destination\n"),
        }
    )
    with pytest.raises(
        PrintError, match="(?s)No default destination.*no system default"
    ):
        send("/tmp/x.pdf", run=run, which=lambda n: "/usr/bin/lp")


def test_duplex_two_up_uses_short_edge():
    run, calls = run_with({"lp": done(0, out="request id is P-1")})
    result = send(
        "/tmp/x.pdf",
        copies=2,
        duplex=True,
        twoup=True,
        run=run,
        which=lambda n: "/usr/bin/lp",
    )
    assert result == "request id is P-1"
    assert calls[0] == [
        "lp",
        "-n",
        "2",
        "-o",
        "sides=two-sided-short-edge",
        "/tmp/x.pdf",
    ]
