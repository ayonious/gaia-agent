"""Tests the questions that come with a file.
python test_files.py        offline: every file type goes to the right reader (models stubbed, no network)
python test_files.py live   the real agent on the sample questions that have an attachment (needs the files in files/ and Ollama)
"""
import importlib
import sys
import tempfile
from pathlib import Path

import pandas as pd

rf = importlib.import_module("tools.read_file")  # tools/__init__ re-exports the function under the same name


def offline():
    rf.FILES = Path(tempfile.mkdtemp()).resolve()
    rf._transcribe = lambda path: f"speech from {path.name}"
    rf._describe = lambda image: f"picture of {len(image)} bytes"
    rf._video = lambda path: f"video {path.name}"
    (rf.FILES / "a.py").write_text("print(1)")
    (rf.FILES / "s.mp3").write_bytes(b"x")
    (rf.FILES / "p.png").write_bytes(b"xyz")
    (rf.FILES / "m.mp4").write_bytes(b"x")
    pd.DataFrame({"item": ["burger"], "sales": [5]}).to_excel(rf.FILES / "s.xlsx", index=False)

    assert rf.read_file("a.py") == "print(1)"
    assert rf.read_file("s.mp3") == "speech from s.mp3"
    assert rf.read_file("p.png") == "picture of 3 bytes"
    assert rf.read_file("m.mp4") == "video m.mp4"
    assert "item,sales\nburger,5" in rf.read_file("s.xlsx")
    # the names the agent made up in the logs: it must be told, not crash
    for guess in ("chess_position_image", "Homework.mp3", "code.py"):
        assert rf.read_file(guess).startswith("No attached file named"), guess
    # a task file is saved under its file_name, so the question can name it
    (rf.FILES / "abc.mp3").write_bytes(b"x")
    assert rf.attach("abc.mp3") == "\n(Attached file: abc.mp3)"
    print("OK")


def live():
    from agent import QUESTIONS_FILE, BasicAgent, load_questions

    todo = [(q, f) for q, f in load_questions(QUESTIONS_FILE.read_text()) if f]
    bot = BasicAgent()
    missing = 0
    for question, file in todo:
        note = rf.attach(file)
        if not note:
            missing += 1
            print(f"MISSING {file}: put it in {rf.FILES}\n")
            continue
        print(f"Q: {question}\nA: {bot(question + note)}\n")
    print(f"{len(todo) - missing}/{len(todo)} file questions ran")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    live() if sys.argv[1:] == ["live"] else offline()
