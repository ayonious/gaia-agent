import json
import os
from datetime import datetime
from pathlib import Path

DEBUG = os.getenv("AGENT_DEBUG") == "1"  # print every step, and save it to LOG
LOG = Path(__file__).parent.parent / "logs" / f"debug-{datetime.now():%Y%m%d-%H%M%S}.jsonl"  # one file per run
current = ""  # the question being worked on, set by app.py and agent.py


def debug(kind: str, line: str | None = None, **fields):
    """When debugging: prints a line, and adds one JSON object (time, question, kind, fields) to the log file."""
    if not DEBUG:
        return
    if line:
        print(f"[debug] {line}")
    LOG.parent.mkdir(exist_ok=True)
    entry = {"time": datetime.now().isoformat(timespec="milliseconds"), "question": current, "kind": kind, **fields}
    with LOG.open("a") as file:
        file.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
