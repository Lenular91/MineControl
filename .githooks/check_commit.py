"""Fast checks before a commit, whatever tool makes it. Under a second: nothing is built or tested here.

    check_commit.py staged         what is about to be committed (pre-commit, pre-merge-commit)
    check_commit.py message FILE   the message (commit-msg)
    check_commit.py all            every tracked file, to check the repository itself

Turned on once per clone: git config core.hooksPath .githooks
"""

import getpass
import io
import json
import re
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "backend/src/minecontrol/assets/minigames.zip"
GENERATOR = "tools/minigames/"
RUFF = next((r for r in (ROOT / "backend/.venv/Scripts/ruff.exe", ROOT / "backend/.venv/bin/ruff") if r.is_file()), ROOT / "ruff")
NAME, MAIL = "ABP", "@users.noreply.github.com"  # the repository is public

# A line that is a false alarm ends with this word.
ALLOW = "commit-check: allow"
SECRETS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,})",
    "API key": r"\bsk-[A-Za-z0-9_-]{24,}|\bAKIA[0-9A-Z]{16}\b|\bAIza[\w-]{35}\b|\btskey-\w+-\w{8,}",
    "Discord webhook": r"discord(?:app)?\.com/api/webhooks/\d{15,}/[\w-]{40,}",
    "Discord bot token": r"\b[MN][\w-]{23,}\.[\w-]{6}\.[\w-]{27,}",
}
MAILS = re.compile(r"(?<![\w.%+/-])[\w.%+-]+@((?:[\w-]+\.)+[a-z]{2,})\b", re.IGNORECASE)
# Folders of a person. Placeholders (<you>, %USERNAME%, $USER) do not match.
HOMES = re.compile(r"(?:\b[a-z]:|/[a-z])[\\/]+Users[\\/]+([\w.-]+)|(?<![\w.])/home/([\w.-]+)", re.IGNORECASE)
NOBODY = {"public", "default", "runneradmin", "user", "you", "vous", "me", "moi", "name", "nom", "someone", "minecontrol"}
MAIL_OK = re.compile(r"(?:^|\.)(?:example|test|invalid|localhost)(?:\.\w+)?$|^users\.noreply\.github\.com$|^anthropic\.com$")
FILES = re.compile(r"\.(?:jar|db|sqlite3?|pem|key|p12|pfx|jks|keystore|mca)$|(?:^|/)\.env(?:\.(?!example$)[^/]+)?$", re.IGNORECASE)


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=False).stdout


def text(*args: str) -> str:
    return git(*args).decode("utf-8", "replace").strip()


def names(*args: str) -> list[str]:
    return [name for name in git(*args, "-z").decode("utf-8", "replace").split("\0") if name]


def own_words() -> list[str]:
    """What names the person at this computer: read here, written nowhere."""
    found = [getpass.getuser(), text("config", "--global", "user.name"), text("config", "--global", "user.email")]
    return [w for w in found if len(w) >= 5 and w != NAME and w.lower() not in NOBODY and not w.endswith(MAIL)]


def faults(line: str, own: list[str]) -> list[str]:
    """What must not be published in one line."""
    if ALLOW in line:
        return []
    found = [what for what, pattern in SECRETS.items() if re.search(pattern, line)]
    if any(not MAIL_OK.search(m[1].lower()) for m in MAILS.finditer(re.sub(r"\\[nrt]", " ", line))):  # a written \n ends a word
        found.append("e-mail address")
    if any((m[1] or m[2]).lower() not in NOBODY for m in HOMES.finditer(line)):
        found.append("folder of a person")
    # The login may be a part of the GitHub name: only whole words count.
    if any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", line, re.IGNORECASE) for word in own):
        found.append("name, login or address of this computer's user")
    return found


def added(diff: str) -> list[tuple[str, int, str]]:
    """(file, line number, text) of every line that a diff adds."""
    lines, name, number, inside = [], "", 0, False
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            inside = False
        elif not inside and line.startswith("+++ "):
            name = line[4:].removeprefix("b/").strip('"\t')
        elif line.startswith("@@"):
            inside, number = True, int(line.split("+")[1].split(",")[0].split(" ")[0])
        elif inside and line.startswith("+"):
            lines.append((name, number, line[1:]))
            number += 1
    return lines


def identity(ident: str) -> list[str]:
    who, _, rest = ident.partition(" <")
    if who == NAME and rest.split(">")[0].endswith(MAIL):
        return []
    return [f"identity: commits are signed {NAME} with the GitHub noreply address (git config user.name / user.email)"]


def archive(staged: set[str], unstaged: set[str]) -> tuple[list[str], list[str]]:
    """Do the minigames' sources and their archive go together? Returns (errors, notes)."""
    sources = [n for n in staged if n.startswith(GENERATOR) and n.endswith(".py")]
    if ARCHIVE not in staged:
        note = "minigames: sources changed without the archive. Rebuild and commit it before the merge."
        return [], [note] if sources else []
    errors = []
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(git("show", f":{ARCHIVE}"))).read("manifest.json"))
    wanted = re.search(r"^REVISION = (\d+)", text("show", f":{GENERATOR}build.py"), re.MULTILINE)
    if wanted and int(wanted[1]) != manifest["revision"]:
        errors.append(f"minigames: build.py says revision {wanted[1]}, the archive {manifest['revision']}: rebuild")
    pack = "resource-packs/" + manifest["properties"]["resource-pack"].rsplit("/", 1)[1]
    if not names("ls-files", "--", pack):
        errors.append(f"minigames: {pack} is not in git, players could not download it")
    built = (ROOT / ARCHIVE).stat().st_mtime if (ROOT / ARCHIVE).is_file() else 0
    later = [n for n in sources if (ROOT / n).is_file() and (ROOT / n).stat().st_mtime > built]
    if later and not text("rev-parse", "-q", "--verify", "MERGE_HEAD") and "merge" not in sys.argv:
        errors.append(f"minigames: changed after the build, rebuild: {', '.join(sorted(later)[:4])}")
    # Changed before the build and not staged: the archive holds what the commit does not.
    hidden = [n for n in unstaged if n.startswith(GENERATOR) and n.endswith(".py")]
    hidden = [n for n in hidden if not (ROOT / n).is_file() or (ROOT / n).stat().st_mtime <= built]
    if hidden:
        errors.append(f"minigames: the archive was built with changes that are not staged: {', '.join(sorted(hidden)[:4])}")
    return errors, []


def ruff(args: list[str], name: str = "") -> tuple[int, str]:
    """Ruff on files, or on what is staged of one file: same settings, found from its name."""
    given = {"input": git("show", f":{name}")} if name else {"stdin": subprocess.DEVNULL}
    order = [str(RUFF), *args, *(["--stdin-filename", name, "-"] if name else [])]
    done = subprocess.run(order, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, **given)
    # `format --check` of a text given this way prints nothing useful; the rest says where and why.
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace").strip()


def lint(staged: set[str], unstaged: set[str]) -> list[str]:
    """What will be committed, not what is on the disk: files that differ are read from git."""
    files = sorted(n for n in staged if n.endswith(".py"))
    if not files:
        return []
    if not RUFF.is_file():
        return ["ruff is missing: run `uv sync` in backend/"]
    jobs = []
    for backend in (True, False):
        mine = [n for n in files if n.startswith("backend/") == backend]
        # The generators are not written for the full set of rules: real mistakes only.
        kinds = [["check", "--quiet"], ["format", "--check", "--quiet"]] if backend else [["check", "--quiet", "--select", "F"]]
        same = [n for n in mine if n not in unstaged]
        for kind in kinds:
            # A merge may hold hundreds of files, and Windows limits the length of a command.
            jobs += [([*kind, *same[k : k + 200]], "") for k in range(0, len(same), 200)]
            jobs += [(kind, n) for n in mine if n in unstaged]
    with ThreadPoolExecutor(8) as pool:
        said = list(pool.map(lambda job: ruff(*job), jobs))
    return [
        f"ruff {args[0]}{f' ({name}, as staged)' if name else ''}: {out or 'files to format (uv run ruff format)'}"
        for (args, name), (code, out) in zip(jobs, said)
        if code
    ]


def scan(lines: list[tuple[str, int, str]], files: list[str]) -> list[str]:
    own = own_words()
    found = [f"{n}: this kind of file is never committed" for n in files if FILES.search(n) and "/fixtures/" not in n]
    return found + [f"{n}:{k}: {what}" for n, k, line in lines for what in faults(line, own)]


def staged_checks() -> tuple[list[str], list[str]]:
    files = names("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    # An old personal mail or path already in the repository is not this commit's fault: new lines only.
    diff = git("diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff", "--diff-filter=ACMR")
    unstaged = set(names("diff", "--name-only"))  # the disk is not what is about to be committed
    errors, notes = archive(set(files), unstaged)
    ident = identity(text("var", "GIT_AUTHOR_IDENT")) + identity(text("var", "GIT_COMMITTER_IDENT"))
    return sorted(set(ident)) + scan(added(diff.decode("utf-8", "replace")), files) + errors + lint(set(files), unstaged), notes


def message_checks(message: str) -> list[str]:
    lines = [line for line in message.split("\n") if not line.startswith("#")]
    subject = next((line for line in lines if line.strip()), "")
    if "[skip ci]" not in subject.lower():
        return ["add [skip ci] to the subject: a push to main would use the limited Actions minutes"]
    return [f"message: {what}" for line in lines for what in faults(line, own_words())]


def all_checks() -> list[str]:
    files, lines = names("ls-files"), []
    for name in files:
        data = (ROOT / name).read_bytes() if (ROOT / name).is_file() else b""
        if b"\0" not in data[:8000]:
            lines += [(name, k, line) for k, line in enumerate(data.decode("utf-8", "replace").split("\n"), 1)]
    return scan(lines, files)


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")
    what, notes = (sys.argv[1:] or ["staged"])[0], []
    if what == "message":
        errors = message_checks(Path(sys.argv[2]).read_text("utf-8", "replace"))
    elif what == "all":
        errors = all_checks()
    else:
        errors, notes = staged_checks()
    for line in notes:
        print(f"note: {line}", file=sys.stderr)
    if errors:
        print("Commit refused:\n" + "\n".join(f"- {line}" for line in errors[:40]), file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
