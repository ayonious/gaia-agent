import re

from .split_search import llm

# Share of words that are common English words: a cheap way to see whether a text is readable English
COMMON = set("the of and to in is a an what how who which when where why if you are this that for as on with be it by from at or was were many give write answer not do does".split())
MIN_SHARE = 0.15
MIN_WORDS = 4  # shortcut: shorter texts (a sum, a name) are left alone, there is too little to judge
NOTE = re.compile(r"\n\(Attached file: .+\)$")  # added by app.py: it must reach the agent untouched
LANGUAGE = "Which language is the text below written in? Reply with the language name only.\n\nText: {text}"
TRANSLATE = "Translate the text below into English. Keep names, numbers, links and quotes as they are. Write only the translation.\n\nText: {text}"


def english_share(text: str) -> float:
    words = re.findall(r"[a-z]+", text.lower())
    return sum(w in COMMON for w in words) / len(words) if words else 0


def fix(text: str) -> str:
    if english_share(text) >= MIN_SHARE:
        return text
    # shortcut: only backwards text is tried as "another way to read it", not ciphers or other encodings
    backwards = text[::-1]
    if english_share(backwards) >= MIN_SHARE:
        return backwards
    if len(re.findall(r"\w+", text)) < MIN_WORDS:
        return text
    try:
        language = re.match(r"[a-z]+", llm.complete(LANGUAGE.format(text=text)).text.strip().lower())
        if not language or language[0] in ("english", "unknown", "none"):
            return text
        return llm.complete(TRANSLATE.format(text=text)).text.strip() or text
    except Exception as e:  # the question as it was asked is better than none
        print(f"Question parser failed, keeping the question: {e}")
        return text


def parse_question(question: str) -> str:
    """Makes a question readable for the agent: backwards text is turned around, other languages are translated to English."""
    note = NOTE.search(question)
    return fix(question[:note.start()] if note else question) + (note[0] if note else "")


# Self-check without model or network: python -m tools.question_parser
if __name__ == "__main__":
    from types import SimpleNamespace

    def model(language, translation="How tall is the Eiffel tower in Paris today"):
        return SimpleNamespace(complete=lambda p: SimpleNamespace(text=language if p.startswith("Which") else translation))

    english = 'If you understand this sentence, write the opposite of the word "left" as the answer.'
    for text in (english, "What is the capital of France?", "17 * 23", "Paris"):
        assert parse_question(text) == text, text
    assert parse_question(english[::-1]) == english
    assert parse_question(english[::-1] + "\n(Attached file: a.png)") == english + "\n(Attached file: a.png)"
    german = "Wie hoch ist der Eiffelturm in Paris heute"
    llm = model("German.")
    assert parse_question(german + "\n(Attached file: a.png)") == "How tall is the Eiffel tower in Paris today\n(Attached file: a.png)"
    llm = model("English")  # the model says it is English: nothing is translated
    assert parse_question(german) == german
    llm = model("Unknown")
    assert parse_question(german) == german
    llm = SimpleNamespace(complete=lambda _: 1 / 0)
    assert parse_question(german) == german
    print("OK")
