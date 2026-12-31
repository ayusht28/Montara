"""The commit helper must refuse fake commits and files that have to stay local."""

import subprocess

import commit_list
import pytest


@pytest.fixture
def repo(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True).stdout

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (tmp_path / "a.py").write_text("x = 1\n")
    git("add", "a.py")
    git("commit", "-q", "-m", "start")
    monkeypatch.setattr(commit_list, "ROOT", tmp_path)
    return tmp_path, git


def test_commits_a_real_change(repo):
    path, git = repo
    (path / "a.py").write_text("x = 2\n")
    assert commit_list.commit("fix(data): correct the value", ["a.py"]) == ""
    assert git("rev-list", "--count", "HEAD").strip() == "2"
    assert git("log", "-1", "--format=%B").strip() == "fix(data): correct the value"


@pytest.mark.parametrize("content", ["x = 1\n", "x  =  1\n", "x = 1\n\n\n"])
def test_refuses_empty_and_whitespace_changes(repo, content):
    path, git = repo
    (path / "a.py").write_text(content)
    assert commit_list.commit("style(data): change spacing", ["a.py"])
    assert git("rev-list", "--count", "HEAD").strip() == "1"
    assert git("diff", "--cached", "--name-only") == ""


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".env.local",
        "data/raw/x.json",
        "data/heldout/x.txt",
        "m/model.safetensors",
        "node_modules/a.js",
        "memweight/a.py",
    ],
)
def test_refuses_local_only_files(repo, name):
    path, git = repo
    (path / name).parent.mkdir(parents=True, exist_ok=True)
    (path / name).write_text("content\n")
    assert "must stay local" in commit_list.commit("feat(data): add a file", [name])
    assert git("diff", "--cached", "--name-only") == ""


def test_refuses_secrets(repo):
    path, _ = repo
    (path / "b.py").write_text("token = 'hf_" + "A" * 34 + "'\n")
    assert "secret" in commit_list.commit("feat(data): add settings", ["b.py"])


@pytest.mark.parametrize("message", ["update", "feat: x", "wip: x"])
def test_refuses_vague_messages(repo, message):
    path, _ = repo
    (path / "a.py").write_text("x = 3\n")
    assert commit_list.commit(message, ["a.py"])


def test_refuses_files_over_20_mb(repo):
    path, git = repo
    with (path / "big.txt").open("wb") as handle:
        handle.truncate(20 * 1024 * 1024 + 1)
    assert "over 20 MB" in commit_list.commit("feat(data): add a large file", ["big.txt"])
    assert git("diff", "--cached", "--name-only") == ""


def test_refuses_the_assistant_name(repo):
    path, git = repo
    (path / "a.py").write_text("x = 4\n")
    assert "must not contain" in commit_list.commit("feat(usage): show Claude usage", ["a.py"])
    assert git("diff", "--cached", "--name-only") == ""


def test_finds_attribution_lines_and_other_identities(repo):
    path, git = repo
    assert commit_list.attribution_problems(1) == []
    git("commit", "-q", "--allow-empty", "-m", "feat: x\n\nCo-Authored-By: Someone <a@example.invalid>")
    assert "attribution line" in commit_list.attribution_problems(1)[0]
    git("commit", "-q", "--allow-empty", "--author", "Other <o@example.invalid>", "-m", "feat: y")
    assert "identity" in commit_list.attribution_problems(1)[0]
