from types import SimpleNamespace

import pytest

from tools import question_parser as qp

ENGLISH = 'If you understand this sentence, write the opposite of the word "left" as the answer.'
GERMAN = "Wie hoch ist der Eiffelturm in Paris heute"
TRANSLATION = "How tall is the Eiffel tower in Paris today"
NOTE = "\n(Attached file: a.png)"


def model(monkeypatch, language, translation=TRANSLATION):
    reply = lambda p: SimpleNamespace(text=language if p.startswith("Which") else translation)
    monkeypatch.setattr(qp, "llm", SimpleNamespace(complete=reply))


@pytest.mark.parametrize("text", [ENGLISH, "What is the capital of France?", "17 * 23", "Paris"])
def test_english_and_short_texts_are_left_alone(text):
    assert qp.parse_question(text) == text


def test_backwards_text_is_turned_around():
    assert qp.parse_question(ENGLISH[::-1]) == ENGLISH


def test_file_note_survives_untouched():
    assert qp.parse_question(ENGLISH[::-1] + NOTE) == ENGLISH + NOTE


def test_other_language_is_translated(monkeypatch):
    model(monkeypatch, "German.")
    assert qp.parse_question(GERMAN + NOTE) == TRANSLATION + NOTE


@pytest.mark.parametrize("language", ["English", "Unknown"])
def test_nothing_is_translated_when_the_model_says_english_or_unknown(monkeypatch, language):
    model(monkeypatch, language)
    assert qp.parse_question(GERMAN) == GERMAN


def test_model_failure_keeps_the_question(monkeypatch):
    monkeypatch.setattr(qp, "llm", SimpleNamespace(complete=lambda _: 1 / 0))
    assert qp.parse_question(GERMAN) == GERMAN
