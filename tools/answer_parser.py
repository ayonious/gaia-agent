import re

from .debug_log import debug
from .split_search import llm

# The format rules are the GAIA team's example prompt: https://huggingface.co/spaces/gaia-benchmark/leaderboard
PARSE = """You are given a question and a draft answer to it. Rewrite the draft as the final answer, using this template: FINAL ANSWER: [YOUR FINAL ANSWER]. YOUR FINAL ANSWER should be a number OR as few words as possible OR a comma separated list of numbers and/or strings. If you are asked for a number, don't use comma to write your number neither use units such as $ or percent sign unless specified otherwise. If you are asked for a string, don't use articles, neither abbreviations (e.g. for cities), and write the digits in plain text unless specified otherwise. If you are asked for a comma separated list, apply the above rules depending of whether the element to be put in the list is a number or a string.
The question may give its own instructions for the answer (format, order, rounding, units, how many items, language) and may ask for only a part of something (a first name, a year, one word). Follow those first: the rules above only apply where the question says nothing. If the draft holds more than the question asks for, keep only the part it asks for.
Do not solve the question again: use only what the draft says.

Question: {question}
Draft answer: {draft}"""


def parse_answer(question: str, draft: str) -> str:
    """Cuts the agent's last reply down to the bare answer the course compares by exact match."""
    try:
        prompt = PARSE.format(question=question, draft=draft)
        reply = llm.complete(prompt).text
        debug("answer_parser_raw", prompt=prompt, reply=reply)
    except Exception as e:  # an unformatted answer is better than none
        print(f"Answer parser failed, keeping the draft: {e}")
        return draft
    # shortcut: only the first line after the marker is kept, as GAIA answers are one line
    answer = re.split(r"final answer\s*:", reply, flags=re.I)[-1].strip().split("\n")[0]
    answer = answer.strip(' *"`').rstrip(".")
    if answer.startswith("[") and answer.endswith("]"):  # the model copied the template's brackets
        answer = answer[1:-1]
    # shortcut: only St/St. is expanded, the small model keeps it from the source text; add more abbreviations when one shows up
    answer = re.sub(r"\bSt\.?(?=\s)", "Saint", answer)
    return answer or draft


# Self-check without model or network: python -m tools.answer_parser
if __name__ == "__main__":
    from types import SimpleNamespace

    def says(text):
        return SimpleNamespace(complete=lambda _: SimpleNamespace(text=text))

    for reply, expected in (
        ("FINAL ANSWER: 391", "391"),
        ("Thinking.\n**Final answer:** [391].\nDone", "391"),
        ("391.", "391"),
        ("FINAL ANSWER: 3.5", "3.5"),
        ("FINAL ANSWER: apples, pears", "apples, pears"),
        ("FINAL ANSWER: St. Petersburg", "Saint Petersburg"),
        ("", "draft"),
    ):
        llm = says(reply)
        assert parse_answer("q", "draft") == expected, reply
    seen = []
    llm = SimpleNamespace(complete=lambda p: seen.append(p) or SimpleNamespace(text="FINAL ANSWER: x"))
    parse_answer("Answer in capitals", "draft")
    assert "Question: Answer in capitals" in seen[0] and "Follow those first" in seen[0] and "keep only the part it asks for" in seen[0]

    import json
    import tempfile
    from pathlib import Path

    from . import debug_log

    debug_log.DEBUG, debug_log.LOG = True, Path(tempfile.mkdtemp()) / "debug.jsonl"
    parse_answer("What is the first name?", "Claus Peter Flor")
    logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
    assert [e["kind"] for e in logged] == ["answer_parser_raw"] and logged[0]["reply"] == "FINAL ANSWER: x" and "Claus Peter Flor" in logged[0]["prompt"]
    debug_log.DEBUG = False
    llm = SimpleNamespace(complete=lambda _: 1 / 0)
    assert parse_answer("q", "draft") == "draft"
    print("OK")
