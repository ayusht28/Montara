"""The power rule: pause off mains power or below 30% battery, then resume the same command."""

import sys
import time

import pytest
import run_long


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Now drawing from 'AC Power'\n -InternalBattery-0\t40%; charging;", (True, 40)),
        ("Now drawing from 'Battery Power'\n -InternalBattery-0\t48%; discharging;", (False, 48)),
        ("Now drawing from 'AC Power'\n", (True, None)),
        ("", (False, None)),
    ],
)
def test_parse_power(text, expected):
    assert run_long.parse_power(text) == expected


@pytest.mark.parametrize(
    ("text", "safe"),
    [
        ("Now drawing from 'AC Power'\n 30%; charging", True),
        ("Now drawing from 'AC Power'\n 29%; charging", False),
        ("Now drawing from 'Battery Power'\n 100%; discharging", False),
        ("", False),
    ],
)
def test_power_limit(monkeypatch, text, safe):
    class Done:
        stdout = text

    monkeypatch.setattr(run_long.subprocess, "run", lambda *a, **k: Done)
    assert (run_long.power_problem() is None) is safe


def test_unreadable_power_is_unsafe(monkeypatch):
    def broken(*_args, **_kwargs):
        raise OSError

    monkeypatch.setattr(run_long.subprocess, "run", broken)
    assert run_long.power_problem()


@pytest.mark.skipif(sys.platform != "darwin", reason="the launcher uses macOS tools")
def test_pause_saves_and_resumes(tmp_path, monkeypatch):
    job = tmp_path / "job.py"
    job.write_text(
        "import signal,sys,time,pathlib\n"
        "p=pathlib.Path(sys.argv[1]); n=int(p.read_text()) if p.exists() else 0\n"
        "stop=[]; signal.signal(signal.SIGTERM,lambda *a:stop.append(1)); print('start',n,flush=True)\n"
        "while n<8:\n"
        "    time.sleep(.2); n+=1\n"
        "    if stop: p.write_text(str(n)); sys.exit(0)\n"
        "print('done',n,flush=True)\n"
    )
    begin = time.monotonic()
    monkeypatch.setattr(run_long, "ROOT", tmp_path)
    monkeypatch.setattr(run_long, "CHECK_SECONDS", 0.1)
    monkeypatch.setattr(
        run_long, "power_problem", lambda: "unplugged" if 0.7 < time.monotonic() - begin < 1.2 else None
    )
    monkeypatch.setattr(
        sys, "argv", ["x", "--name", "t", "--", sys.executable, str(job), str(tmp_path / "n")]
    )
    assert run_long.main() == 0
    log = (tmp_path / "logs/t.log").read_text().split("\n")
    assert log[0] == "start 0" and "done 8" in log
    resumed = [line for line in log if line.startswith("start")]
    assert len(resumed) == 2 and int(resumed[1].split()[1]) > 0
