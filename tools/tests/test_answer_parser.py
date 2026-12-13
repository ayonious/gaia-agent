import json
from types import SimpleNamespace

import pytest

from tools import answer_parser, debug_log


def model_says(monkeypatch, text):
    monkeypatch.setattr(answer_parser, "llm", SimpleNamespace(complete=lambda _: SimpleNamespace(text=text)))


@pytest.mark.parametrize("reply, expected", [
    ("FINAL ANSWER: 391", "391"),
    ("Thinking.\n**Final answer:** [391].\nDone", "391"),  # marker in any case, brackets and period removed
    ("391.", "391"),  # no marker at all
    ("FINAL ANSWER: 3.5", "3.5"),
    ("FINAL ANSWER: apples, pears", "apples, pears"),
    ("FINAL ANSWER: Martin Luther King Jr.", "Martin Luther King Junior"),
    ("FINAL ANSWER: Mr. Bean", "Mister Bean"),
    ("FINAL ANSWER: Mt. Everest", "Mount Everest"),
    ("FINAL ANSWER: Mrs Smith, Stockholm, Mtn Hut", "Mrs Smith, Stockholm, Mtn Hut"),  # only whole abbreviations
    ("", "draft"),  # an empty reply keeps the draft
])
def test_reply_is_cut_down_to_the_answer(monkeypatch, reply, expected):
    model_says(monkeypatch, reply)
    assert answer_parser.parse_answer("q", "draft") == expected


def test_prompt_carries_the_question_and_its_own_instructions(monkeypatch):
    seen = []
    monkeypatch.setattr(answer_parser, "llm", SimpleNamespace(complete=lambda p: seen.append(p) or SimpleNamespace(text="FINAL ANSWER: x")))
    answer_parser.parse_answer("Answer in capitals", "draft")
    assert "Question: Answer in capitals" in seen[0] and "Follow those first" in seen[0] and "keep only the part it asks for" in seen[0]


def test_model_failure_keeps_the_draft(monkeypatch):
    monkeypatch.setattr(answer_parser, "llm", SimpleNamespace(complete=lambda _: 1 / 0))
    assert answer_parser.parse_answer("q", "draft") == "draft"


def test_raw_reply_is_logged_when_debugging(monkeypatch, tmp_path):
    model_says(monkeypatch, "FINAL ANSWER: x")
    monkeypatch.setattr(debug_log, "DEBUG", True)
    monkeypatch.setattr(debug_log, "LOG", tmp_path / "debug.jsonl")
    answer_parser.parse_answer("What is the first name?", "Anna Maria Berg")
    logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
    assert [e["kind"] for e in logged] == ["answer_parser_raw"]
    assert logged[0]["reply"] == "FINAL ANSWER: x" and "Anna Maria Berg" in logged[0]["prompt"]
