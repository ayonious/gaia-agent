import re

from .apply_rule import apply_rule
from .split_search import llm

# Share of words that are common English words: a cheap way to see whether a text is readable English
COMMON = set("the of and to in is a an what how who which when where why if you are this that for as on with be it by from at or was were many give write answer not do does".split())
MIN_SHARE = 0.15
MIN_WORDS = 4  # shortcut: shorter texts (a sum, a name) are left alone, there is too little to judge
NOTE = re.compile(r"\n\(Attached file: .+\)$")  # added by app.py: it must reach the agent untouched
LANGUAGE = "Which language is the text below written in? Reply with the language name only.\n\nText: {text}"
TRANSLATE = "Translate the text below into English. Keep names, numbers, links and quotes as they are. Write only the translation.\n\nText: {text}"
DECODE = """The text below is not readable English. Questions are sometimes garbled on purpose, or by human error. Work out what it really is before you write code: the words may be in a scattered order, the letters inside the words may be shuffled, the whole text or each word may be reversed, characters may be swapped, shifted or encoded, or it may hold typos or noise around a normal question. It is stored in the Python variable `text`.
Write one Python expression that turns `text` into readable English. Reply with only the code.
Attempts so far and what they gave (do not repeat them):
{tried}

Text: {text}"""
ATTEMPTS = 10  # model tries at making a garbled question readable, then the question is kept as asked


def english_share(text: str) -> float:
    words = re.findall(r"[a-z]+", text.lower())
    return sum(w in COMMON for w in words) / len(words) if words else 0


def decode(text: str) -> str:
    """Asks the model for a Python expression that makes the text readable, runs it, and checks the result. Tries again with what failed."""
    tried = []
    for _ in range(ATTEMPTS):
        code = re.sub(r"^```\w*\n?|\n?```$", "", llm.complete(DECODE.format(text=text, tried="\n".join(tried) or "none")).text.strip()).strip()
        # the code must work on `text`: a made-up sentence would pass the readability check
        result = apply_rule(f"text = {text!r}\n{code}") if "text" in code else "Code failed: it does not use text"
        if not result.startswith(("Code failed", "No result")) and english_share(result) >= MIN_SHARE:
            return result
        tried.append(f"{code} -> {result[:80]}")
    return text


def fix(text: str) -> str:
    if english_share(text) >= MIN_SHARE or len(re.findall(r"\w+", text)) < MIN_WORDS:
        return text
    try:
        # decoding comes first: asked about gibberish, the model names a language and "translates" it into an invented sentence
        decoded = decode(text)
        if decoded != text:
            return decoded
        language = re.match(r"[a-z]+", llm.complete(LANGUAGE.format(text=text)).text.strip().lower())
        if not language or language[0] in ("english", "unknown", "none"):
            return text
        return llm.complete(TRANSLATE.format(text=text)).text.strip() or text
    except Exception as e:  # the question as it was asked is better than none
        print(f"Question parser failed, keeping the question: {e}")
        return text


def parse_question(question: str) -> str:
    """Makes a question readable for the agent: other languages are translated to English, garbled text is decoded by the model's own code."""
    note = NOTE.search(question)
    return fix(question[:note.start()] if note else question) + (note[0] if note else "")

