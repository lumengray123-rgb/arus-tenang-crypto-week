"""Sandbox entrypoint: hand the bind receipt to the grader.

The live trading loop lives in bot.py and runs on the entrant's own
machine. This file runs offline in the make.fun sandbox and does one
job only: copy PREDICTED.json from the repository root (/bot) into
/output/PREDICTED.json, byte for byte, so the scorer can read the
signed bind receipt and fetch the agent's window snapshot itself.
"""

import os
import shutil
import sys


def main() -> int:
    source_dir = os.environ.get("MAKEFUN_BOT_DIR", "/bot")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    # When run locally from the repo root, fall back to this file's folder.
    if not os.path.exists(os.path.join(source_dir, "PREDICTED.json")):
        source_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(output_dir, exist_ok=True)
    src = os.path.join(source_dir, "PREDICTED.json")
    dst = os.path.join(output_dir, "PREDICTED.json")
    try:
        shutil.copyfile(src, dst)
    except OSError as exc:
        print(f"cannot copy PREDICTED.json from {src}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
