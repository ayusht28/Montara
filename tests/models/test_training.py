"""Real training runs with the student encoder on the CPU, where arithmetic repeats exactly."""

import shutil
import signal
import subprocess
import sys
import time

import numpy as np
import pytest
from model_helpers import REPO, child_env, needs_student, start_module
from safetensors.torch import load_file

from smritikavach.models import common, export, gate, run_all, train
from smritikavach.models.dataset import load_train_val

pytestmark = needs_student
ARGS = ("--smoke", "--model", "student_labels", "--seed", 0, "--device", "cpu")


@pytest.fixture
def short_run(monkeypatch):
    monkeypatch.setitem(common.SMOKE_OVERRIDES["student"], "max_steps", 8)
    return train.make_config("student_labels", 0, smoke=True, device="cpu")


def outcome(root, run_id):
    folder = root / "checkpoints/smoke/runs" / run_id
    return common.read_json(folder / "run.json")["losses"], load_file(folder / "best/model.safetensors")


def assert_same(a, b):
    assert a[0] == b[0]
    assert all((a[1][k] == b[1][k]).all() for k in a[1])


def test_stop_and_resume_is_exact(smoke_root, short_run):
    assert train.train_one(short_run) == "complete"
    whole = outcome(smoke_root, short_run.run_id)
    assert np.isfinite(whole[0]).all() and len(whole[0]) == 8
    assert train.train_one(short_run, resume=False, stop_after=3) == "stopped"
    last = smoke_root / "checkpoints/smoke/runs" / short_run.run_id / "last.pt"
    assert last.exists() and not last.with_name("last.pt.tmp").exists()
    assert train.train_one(short_run) == "complete"
    assert_same(whole, outcome(smoke_root, short_run.run_id))
    assert not last.exists()
    assert gate.load_gate("student_labels").config["run_id"] == short_run.run_id
    report = common.read_json(train.report_path(short_run))
    assert report["untrained"]["step"] == 0 and report["best"]["step"] == 8


def test_a_failed_teacher_stops_the_plan(root, tmp_path, monkeypatch, capsys):
    """Exit code 4 is not retried, and the reason is printed."""
    monkeypatch.setenv("PYTHONPATH", f"{REPO / 'src'}:{tmp_path}")
    (tmp_path / "no_teacher.py").write_text("import sys; print('called'); sys.exit(4)\n")
    before = [signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGINT)]
    log = tmp_path / "log"
    later = run_all.Job("student", ["no_teacher"], lambda: False)
    code = run_all.run([run_all.Job("final_teacher", ["no_teacher"], lambda: False), later], log)
    for number, handler in zip((signal.SIGTERM, signal.SIGINT), before, strict=True):
        signal.signal(number, handler)
    assert code == 1 and log.read_text().count("called") == 1
    assert "the teacher did not learn" in capsys.readouterr().out


def test_checkpoint_from_other_settings_is_refused(smoke_root, short_run):
    assert train.train_one(short_run, stop_after=2) == "stopped"
    short_run.weight_decay = 0.5
    with pytest.raises(RuntimeError, match="other settings"):
        train.train_one(short_run)


def test_non_finite_loss_stops_the_run(smoke_root, short_run, monkeypatch):
    monkeypatch.setattr(train, "gate_loss", lambda logits, *a, **k: logits.sum() * float("nan"))
    with pytest.raises(FloatingPointError):
        train.train_one(short_run)


def test_frozen_settings_protect_final_checkpoints(root, short_run):
    (root / "configs").mkdir()
    (root / "configs/frozen.json").write_text("{}")
    short_run.smoke = False
    with pytest.raises(PermissionError):
        train.promote(short_run, None)


def test_sigterm_saves_and_the_same_command_continues(smoke_root):
    run_id = train.make_config("student_labels", 0, smoke=True).run_id
    process = start_module("smritikavach.models.train", *ARGS, root=smoke_root)
    output = process.communicate(timeout=180)[0]
    assert process.returncode == 0, output
    whole = outcome(smoke_root, run_id)

    process = start_module("smritikavach.models.train", *ARGS, "--fresh", root=smoke_root)
    for line in process.stdout:
        if "step 20/" in line:
            process.send_signal(signal.SIGTERM)
            break
    rest = process.stdout.read()
    assert process.wait(timeout=120) == train.STOPPED and "checkpoint saved" in rest
    process = start_module("smritikavach.models.train", *ARGS, root=smoke_root)
    output = process.communicate(timeout=180)[0]
    assert process.returncode == 0 and "resumed at step" in output, output
    assert_same(whole, outcome(smoke_root, run_id))

    process = start_module("smritikavach.models.train", *ARGS, root=smoke_root)
    assert "already complete" in process.communicate(timeout=180)[0]


def test_run_all_passes_sigterm_to_its_job(root, tmp_path):
    """The plan runner with a stand-in job that needs one restart."""
    (tmp_path / "stand_in_job.py").write_text(
        "import pathlib, signal, sys, time\n"
        "half, done = map(pathlib.Path, sys.argv[1:])\n"
        "if half.exists():\n    done.touch(); sys.exit(0)\n"
        "signal.signal(signal.SIGTERM, lambda *_: (half.touch(), sys.exit(3)))\n"
        "print('ready', flush=True); time.sleep(60)\n"
    )
    half, done, log = (tmp_path / n for n in ("half", "done", "log"))
    (tmp_path / "runner.py").write_text(
        "import pathlib, sys\n"
        "from smritikavach.models.run_all import Job, run\n"
        f"half, done = {str(half)!r}, {str(done)!r}\n"
        "job = Job('j', ['stand_in_job', half, done], pathlib.Path(done).exists)\n"
        f"sys.exit(run([job], pathlib.Path({str(log)!r})))\n"
    )
    env = child_env(root)
    env["PYTHONPATH"] = f"{REPO / 'src'}:{tmp_path}"
    command = [sys.executable, str(tmp_path / "runner.py")]
    process = subprocess.Popen(command, env=env)
    for _ in range(300):
        if log.exists() and "ready" in log.read_text():
            break
        time.sleep(0.1)
    process.send_signal(signal.SIGTERM)
    assert process.wait(timeout=60) == run_all.STOPPED
    assert half.exists() and not done.exists()
    assert subprocess.run(command, env=env, timeout=60).returncode == 0
    assert done.exists()


def test_distil_and_export(smoke_root, short_run):
    """A copy of the small student stands in for the teacher, so no teacher weights are needed."""
    train.train_one(short_run)
    config = train.make_config("student_distilled", 0, smoke=True, device="cpu", T=2, alpha=0.5)
    with pytest.raises(FileNotFoundError, match="teacher first"):
        train.train_one(config)
    folder = gate.gate_folder("teacher", 0)
    shutil.copytree(gate.gate_folder("student_labels", 0), folder)
    data, _, hashes = load_train_val(True)
    logits = np.random.default_rng(0).normal(size=(len(data), 2)).astype(np.float32)
    key = common.sha256_json([common.sha256_file(folder / "model.safetensors"), hashes, config.max_length])
    np.savez(folder / "train_logits.npz", logits=logits, key=key)
    train.train_one(config)
    report = export.export(0, smoke=True)
    assert max(v["max"] for v in report["logit_difference_from_pytorch"]["onnx_fp32"].values()) < 1e-3
    assert report["bytes"]["onnx_int8"] < report["bytes"]["onnx_fp32"] / 3
    int8 = gate.load_gate("student_distilled_int8")
    texts = data.texts[:6]
    alone = np.concatenate([int8.score_array([t]) for t in texts])
    assert np.array_equal(int8.score_array(texts), alone)  # a score must not depend on its neighbours
