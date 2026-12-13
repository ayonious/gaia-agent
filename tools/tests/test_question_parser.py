from types import SimpleNamespace

import pytest

from tools import question_parser as qp

ENGLISH = 'If you understand this sentence, write the opposite of the word "left" as the answer.'
SHIFTED = "".join(chr((ord(c) - 97 + 1) % 26 + 97) if c.islower() else c for c in ENGLISH)  # every letter moved one on
GERMAN = "Wie hoch ist der Eiffelturm in Paris heute"
TRANSLATION = "How tall is the Eiffel tower in Paris today"
NOTE = "\n(Attached file: a.png)"


def model(monkeypatch, language="Unknown", translation=TRANSLATION, codes=("text",)):
    """A fake model: language questions get `language`, translations get `translation`, decode requests get the next of `codes`.
    Returns the list of prompts it was asked."""
    asked, codes = [], iter(codes)

    def complete(prompt):
        asked.append(prompt)
        if prompt.startswith("Which"):
            return SimpleNamespace(text=language)
        if prompt.startswith("Translate"):
            return SimpleNamespace(text=translation)
        return SimpleNamespace(text=next(codes, "text"))  # the default code changes nothing, so it never helps

    monkeypatch.setattr(qp, "llm", SimpleNamespace(complete=complete))
    return asked


def decode_prompts(asked):
    return [p for p in asked if p.startswith("The text below")]


@pytest.mark.parametrize("text", [ENGLISH, "What is the capital of France?", "17 * 23", "Paris"])
def test_english_and_short_texts_are_left_alone(monkeypatch, text):
    asked = model(monkeypatch)
    assert qp.parse_question(text) == text and asked == []


def test_garbled_text_is_decoded_with_the_models_own_code(monkeypatch):
    model(monkeypatch, codes=["text.upper()", "```python\ntext[::-1]\n```"])  # the first try fails the check, the second works
    assert qp.parse_question(ENGLISH[::-1] + NOTE) == ENGLISH + NOTE


def test_a_different_disguise_needs_different_code(monkeypatch):
    model(monkeypatch, codes=["''.join(chr((ord(c) - 98) % 26 + 97) if c.islower() else c for c in text)"])
    assert qp.parse_question(SHIFTED) == ENGLISH


def test_failed_attempts_are_told_to_the_next_one(monkeypatch):
    asked = model(monkeypatch, codes=["text.upper()", "text[::-1]"])
    qp.parse_question(ENGLISH[::-1])
    first, second = decode_prompts(asked)
    assert "none" in first and "text.upper() ->" in second


@pytest.mark.parametrize("bad", ["1/0", "import os", "", "'still gibberish ' + text", "'What is the capital of France? The answer is the city'"])
def test_broken_or_made_up_code_counts_as_an_attempt(monkeypatch, bad):
    model(monkeypatch, codes=[bad, "text[::-1]"])
    assert qp.parse_question(ENGLISH[::-1]) == ENGLISH


def test_ten_attempts_then_other_languages_are_tried(monkeypatch):
    asked = model(monkeypatch, language="German.")
    assert qp.parse_question(GERMAN + NOTE) == TRANSLATION + NOTE
    assert len(decode_prompts(asked)) == qp.ATTEMPTS == 10
    assert asked.index(next(p for p in asked if p.startswith("Which"))) == 10, "decoding comes before the language question"


@pytest.mark.parametrize("language", ["English", "Unknown"])
def test_nothing_is_translated_when_the_model_says_english_or_unknown(monkeypatch, language):
    model(monkeypatch, language=language)
    assert qp.parse_question(GERMAN) == GERMAN


def test_model_failure_keeps_the_question(monkeypatch):
    monkeypatch.setattr(qp, "llm", SimpleNamespace(complete=lambda _: 1 / 0))
    assert qp.parse_question(GERMAN) == GERMAN
