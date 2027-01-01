"""How many tokens a new Claude Code session holds before any work. Each run asks one word: a few cents of quota.

    python tools/dev/context.py                                            as the project is set up
    python tools/dev/context.py --with '{"enableArtifact": false}'         with another setting, for a comparison

Compare numbers of the same day and model only: the tools given by Claude Code change with its versions.
"""

import argparse
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASK = ["-p", "Answer only: ok", "--output-format", "json", "--no-session-persistence"]


def measure(setting: str) -> str:
    extra = ["--settings", setting] if setting else []
    done = subprocess.run([shutil.which("claude") or "claude", *ASK, *extra], cwd=ROOT, capture_output=True, encoding="utf-8")
    if done.returncode:
        return f"failed: {(done.stderr or done.stdout)[-300:]}"
    said = json.loads(done.stdout)
    used = (said if isinstance(said, dict) else said[-1])["usage"]
    return str(used["input_tokens"] + used["cache_creation_input_tokens"] + used["cache_read_input_tokens"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with", dest="settings", action="append", default=[], help="JSON settings, may be repeated")
    wanted = ["", *parser.parse_args().settings]
    with ThreadPoolExecutor(4) as pool:
        for setting, tokens in zip(wanted, pool.map(measure, wanted)):
            print(f"{tokens:>8}  {setting or 'the project as it is'}")
