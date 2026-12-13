"""The real agent on small files made here, with known answers. Needs Ollama running: pytest -m live"""
import importlib

import pandas as pd
import pytest

import agent

rf = importlib.import_module("tools.read_file")  # tools/__init__ hides the module behind the function

CASES = [  # (question, file, expected answer)
    ("What number does the attached Python program print?", "calc.py", "30"),
    ("How many kilograms of apple and pear are in the attached sheet in total?", "stock.xlsx", "7"),
    ("On which day of the week is the meeting, according to the attached memo?", "memo.txt", "Thursday"),
]


@pytest.fixture(scope="module")
def bot():
    return agent.BasicAgent()


@pytest.fixture
def files(monkeypatch, tmp_path):
    monkeypatch.setattr(rf, "FILES", tmp_path.resolve())
    for name in ("calc", "stock", "memo"):
        (tmp_path / name).mkdir()
    (tmp_path / "calc" / "calc.py").write_text("total = 0\nfor n in range(1, 5):\n    total += n * n\nprint(total)\n")
    pd.DataFrame({"fruit": ["apple", "pear", "plum"], "kg": [4, 3, 5]}).to_excel(tmp_path / "stock" / "stock.xlsx", index=False)
    (tmp_path / "memo" / "memo.txt").write_text("The meeting moved from Tuesday to Thursday. The room stays 12B.")


@pytest.mark.live
@pytest.mark.parametrize("question, file, expected", CASES)
def test_file_question(bot, files, question, file, expected):
    assert bot(question + rf.attach(file)).strip().lower() == expected.lower()
