import importlib
import json
from types import SimpleNamespace

import pandas as pd
import pytest
import requests

from tools import debug_log

rf = importlib.import_module("tools.read_file")  # tools/__init__ hides the module behind the function


@pytest.fixture
def files(monkeypatch, tmp_path):
    """An empty files/ folder, and the sound, picture and video readers replaced by stubs."""
    monkeypatch.setattr(rf, "FILES", tmp_path.resolve())
    monkeypatch.setattr(rf, "_transcribe", lambda path: f"speech from {path.name}")
    monkeypatch.setattr(rf, "_describe", lambda image: f"picture of {len(image)} bytes")
    monkeypatch.setattr(rf, "_video", lambda path: f"video {path.name}")
    return rf.FILES


@pytest.mark.parametrize("name, content, expected", [
    ("a.py", b"print(1)", "print(1)"),
    ("s.mp3", b"x", "speech from s.mp3"),
    ("p.png", b"xyz", "picture of 3 bytes"),
    ("m.mp4", b"x", "video m.mp4"),
])
def test_each_file_type_goes_to_its_reader(files, name, content, expected):
    (files / name).write_bytes(content)
    assert rf.read_file(name) == expected


def test_excel_sheets_are_read_as_csv(files):
    pd.DataFrame({"item": ["burger"], "sales": [5]}).to_excel(files / "s.xlsx", index=False)
    assert "item,sales\nburger,5" in rf.read_file("s.xlsx")


def test_long_files_are_cut(files):
    (files / "long.txt").write_text("x" * 30000)
    assert rf.read_file("long.txt").endswith("(cut: the file is longer)")


@pytest.mark.parametrize("name", ["photo_of_board", "lecture.mp3", "script.py"])  # names a model may invent
def test_missing_file_is_reported_not_raised(files, name):
    assert rf.read_file(name).startswith("No attached file named")


@pytest.mark.parametrize("name", ["../a.py", "/etc/hosts"])
def test_files_outside_the_folder_are_refused(files, name):
    assert rf.read_file(name) == "Only attached files can be read."


def test_attach_names_a_file_that_is_already_there(files):
    (files / "abc").mkdir()
    (files / "abc" / "abc.mp3").write_bytes(b"x")
    assert rf.attach("abc.mp3") == "\n(Attached file: abc/abc.mp3)"


def test_attach_only_uses_the_file_name_not_a_path(files):
    (files / "a").mkdir()
    (files / "a" / "a.py").write_text("x")
    assert rf.attach("../../a.py") == "\n(Attached file: a/a.py)"


def test_failed_download_gives_no_note_and_is_logged(files, monkeypatch):
    reply = SimpleNamespace(status_code=404, headers={"content-type": "application/json"}, content=b"{}", ok=False, text='{"detail":"No file path"}')

    def refuse():
        raise requests.HTTPError("404 Client Error")

    reply.raise_for_status = refuse
    monkeypatch.setattr(rf.requests, "get", lambda url, timeout: reply)
    monkeypatch.setattr(debug_log, "DEBUG", True)
    monkeypatch.setattr(debug_log, "LOG", files / "debug.jsonl")
    assert rf.attach("zzz.py") == ""
    logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
    assert [e.get("status") for e in logged] == [None, 404, None]
    assert logged[1]["body"] == '{"detail":"No file path"}' and logged[2]["error"].startswith("HTTPError")


@pytest.mark.parametrize("asked", ["abc.mp3", "abc", "abc/abc.mp3"])
def test_read_file_finds_the_file_in_its_task_folder(files, asked):
    (files / "abc").mkdir()
    (files / "abc" / "abc.mp3").write_bytes(b"x")
    assert rf.read_file(asked) == "speech from abc.mp3"
