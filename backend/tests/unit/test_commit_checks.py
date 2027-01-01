"""The fast checks before a commit (.githooks): what they refuse, and what they let through."""

import importlib.util
import io
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

HOOKS = Path(__file__).parents[3] / ".githooks"
MAIL = "1+someone@users.noreply.github.com"
ARCHIVE = "backend/src/minecontrol/assets/minigames.zip"
# Written in two pieces: this file goes through the checks too.
FAKE_KEY = "ghp_" + "a1" * 18


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_commit", HOOKS / "check_commit.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load()


@pytest.mark.parametrize(
    "line",
    [
        f"token = '{FAKE_KEY}'",
        "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
        "https://discord.com/api/" + "webhooks/123456789012345678/" + "x" * 60,
        "write to jane.doe@" + "gmail.com",
        r"S = 'C:\Users" + r"\Jane\AppData'",
        "cd /c/Users" + "/Jane/projet",
        "cat /home" + "/jane/notes",
        "hello from jane-the-tester",
    ],
)
def test_what_must_not_be_published_is_found(line: str) -> None:
    assert check.faults(line, ["jane-the-tester"])


@pytest.mark.parametrize(
    "line",
    [
        "author@example.com and " + MAIL,
        "Co-Authored-By: Claude <noreply@anthropic.com>",
        r"C:\Users\<you>\AppData and %USERPROFILE%\AppData",
        "https://user@cdn.modrinth.com/x.jar",
        "uses: actions/checkout@v5",
        "janet and a-jane-the-testers-b",
        "sk-short, AKIA, tests/home/page",
        "jane@" + "gmail.com  # commit-check: allow",
    ],
)
def test_ordinary_lines_go_through(line: str) -> None:
    assert check.faults(line, ["jane-the-tester"]) == []


def test_only_added_lines_are_read() -> None:
    diff = "\n".join(
        [
            "diff --git a/x.py b/x.py",
            "--- a/x.py",
            "+++ b/x.py",
            "@@ -3,1 +4,2 @@ def old():",
            "-gone",
            "+++ counter",
            "+new",
        ]
    )
    assert check.added(diff) == [("x.py", 4, "++ counter"), ("x.py", 5, "new")]


def test_the_subject_says_skip_ci() -> None:
    assert check.message_checks("fix: a thing [skip ci]\n\nBody") == []
    assert check.message_checks("# a comment\nfix: a thing [SKIP CI]") == []
    assert check.message_checks("fix: a thing\n\n[skip ci]")
    assert check.message_checks(f"fix: a thing [skip ci]\n\n{FAKE_KEY}")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in (
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_WORK_TREE",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
    ):
        monkeypatch.delenv(name, raising=False)
    shutil.copytree(HOOKS, tmp_path / ".githooks", ignore=shutil.ignore_patterns("__pycache__"))
    _git(tmp_path, "init", "-q", "-b", "main")
    settings = {
        "user.name": "ABP",
        "user.email": MAIL,
        "core.hooksPath": ".githooks",
        "commit.gpgsign": "false",
    }
    for key, value in settings.items():
        _git(tmp_path, "config", key, value)
    return tmp_path


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=repo,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _stage(repo: Path, files: dict[str, str | bytes]) -> None:
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)
        _git(repo, "add", "-f", name)


def _commit(repo: Path, files: dict[str, str | bytes], message: str = "a [skip ci]") -> str:
    """What git says when it refuses, nothing when the commit is made."""
    _stage(repo, files)
    done = _git(repo, "commit", "-m", message)
    return "" if done.returncode == 0 else done.stderr


def _bundle(revision: int, pack: str = "minijeux-1.zip") -> bytes:
    held = io.BytesIO()
    manifest = {"revision": revision, "properties": {"resource-pack": f"https://host/{pack}"}}
    with zipfile.ZipFile(held, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
    return held.getvalue()


def test_git_runs_the_checks_for_every_tool(repo: Path) -> None:
    assert _commit(repo, {"notes.txt": "hello"}) == ""
    assert "[skip ci]" in _commit(repo, {"notes.txt": "hello again"}, "no tag")
    assert _commit(repo, {"notes.txt": "hello again"}) == ""
    assert "GitHub token" in _commit(repo, {"notes.txt": FAKE_KEY})
    _git(repo, "reset", "-q", "--hard")
    assert "never committed" in _commit(repo, {"plugins/TAB.jar": "x"})


def test_merges_are_checked_too(repo: Path) -> None:
    assert _commit(repo, {"notes.txt": "hello"}) == ""
    _git(repo, "switch", "-qc", "work")
    _git(repo, "config", "core.hooksPath", "none")  # a commit made without the checks
    assert _commit(repo, {"secret.txt": FAKE_KEY}) == ""
    _git(repo, "config", "core.hooksPath", ".githooks")
    _git(repo, "switch", "-q", "main")
    refused = _git(repo, "merge", "--no-ff", "work", "-m", "Merge work [skip ci]")
    assert refused.returncode != 0 and "GitHub token" in refused.stderr
    _git(repo, "merge", "--abort")
    _git(repo, "branch", "-f", "work", "main")
    _git(repo, "switch", "-q", "work")
    assert _commit(repo, {"more.txt": "fine"}) == ""
    _git(repo, "switch", "-q", "main")
    assert _git(repo, "merge", "--no-ff", "work", "-m", "Merge work").returncode != 0
    _git(repo, "merge", "--abort")
    assert _git(repo, "merge", "--no-ff", "work", "-m", "Merge work [skip ci]").returncode == 0


def test_another_identity_is_refused(repo: Path) -> None:
    _git(repo, "config", "user.name", "Jane")
    assert "identity" in _commit(repo, {"notes.txt": "hello"})


def test_sources_and_archive_go_together(repo: Path) -> None:
    source, pack = "tools/minigames/build.py", "resource-packs/minijeux-1.zip"
    # The archive alone is late: the sources can be committed first, with a reminder.
    _git(repo, "config", "core.hooksPath", "none")
    assert _commit(repo, {source: "REVISION = 1\n", pack: b"PK"}) == ""
    _git(repo, "config", "core.hooksPath", ".githooks")
    refused = _commit(repo, {ARCHIVE: _bundle(2)})
    assert "revision 1, the archive 2" in refused
    assert "not in git" in _commit(repo, {ARCHIVE: _bundle(1, "minijeux-2.zip")})
    assert _commit(repo, {ARCHIVE: _bundle(1)}) == ""


def test_a_source_changed_after_the_build_is_seen(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check, "ROOT", repo)
    files: dict[str, str | bytes] = {
        "tools/minigames/build.py": "REVISION = 1\n",
        "resource-packs/minijeux-1.zip": b"PK",
        ARCHIVE: _bundle(1),
    }
    _stage(repo, files)
    os.utime(repo / ARCHIVE, (1000, 1000))
    assert "changed after the build" in check.archive(set(files))[0][0]
    os.utime(repo / "tools/minigames/build.py", (900, 900))
    assert check.archive(set(files)) == ([], [])
    assert check.archive({"tools/minigames/build.py"})[1]  # a reminder, not a refusal
