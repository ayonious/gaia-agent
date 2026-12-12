import re

from .debug_log import debug
from .split_search import llm

# The format rules are the GAIA team's example prompt: https://huggingface.co/spaces/gaia-benchmark/leaderboard
PARSE = """You are given a question and a draft answer to it. Rewrite the draft as the final answer, using this template: FINAL ANSWER: [YOUR FINAL ANSWER]. YOUR FINAL ANSWER should be a number OR as few words as possible OR a comma separated list of numbers and/or strings. If you are asked for a number, don't use comma to write your number neither use units such as $ or percent sign unless specified otherwise. If you are asked for a string, don't use articles, neither abbreviations (e.g. for cities), and write the digits in plain text unless specified otherwise. If you are asked for a comma separated list, apply the above rules depending of whether the element to be put in the list is a number or a string.
The question may give its own instructions for the answer (format, order, rounding, units, how many items, language) and may ask for only a part of something (a first name, a year, one word). Follow those first: the rules above only apply where the question says nothing. If the draft holds more than the question asks for, keep only the part it asks for.
Do not solve the question again: use only what the draft says.

Question: {question}
Draft answer: {draft}"""
# shortcut: only these, followed by a space or the end; add more when one shows up (not "Dr", it can be "Drive")
ABBREVIATIONS = {"St": "Saint", "Mt": "Mount", "Ft": "Fort", "Jr": "Junior", "Sr": "Senior", "Mr": "Mister"}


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
    # the small model copies abbreviations from the source text, so they are written out by code
    answer = re.sub(r"\b(" + "|".join(ABBREVIATIONS) + r")\.?(?=\s|$)", lambda m: ABBREVIATIONS[m[1]], answer)
    return answer or draft

