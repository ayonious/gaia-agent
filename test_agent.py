"""Checks the step pipeline without model or network: python test_agent.py"""
import contextlib
import io
import json
import tempfile
from pathlib import Path

import agent
from tools import debug_log

calls = []


class FakeWorkflow:
    async def run(self, prompt, **options):
        calls.append((prompt, options))
        return f"answer {len(calls)}"


bot = agent.BasicAgent()
bot.agent = FakeWorkflow()
parsed = []
agent.parse_question = lambda question: question
seen = []
agent.parse_answer = lambda question, draft: parsed.append(draft) or seen.append(question) or draft

agent.split = lambda _: ["step one", "step two"]
assert bot("big question") == "answer 3"  # 2 steps, then the combining run
assert parsed == ["answer 3"], "only the last reply is parsed"
assert [p.split(": ")[-1] for p, _ in calls] == ["step one", "step two", "big question"]
assert len({id(o["memory"]) for _, o in calls}) == 1, "steps must share one memory"
assert sum(o["max_iterations"] for _, o in calls) <= agent.MAX_ITERATIONS

first_memory = calls[0][1]["memory"]
calls.clear()
agent.split = lambda _: []  # nothing to split: ask the question as it is
assert bot("2+2?") == "answer 1" and calls[0][0] == "2+2?"
assert calls[0][1]["memory"] is not first_memory, "next question must start fresh"
sample = "# Title\n\n## 1\n\n~~~text\nfirst\nline two\n~~~\n\n## 2\n\nAttachment: `x.png`\n\n~~~text\nsecond\n~~~\n"
assert agent.load_questions(sample) == [("first\nline two", ""), ("second", "x.png")]
calls.clear()
agent.split = lambda _: ["must not", "be used"]
bot("what is said?\n(Attached file: a.mp3)")
assert len(calls) == 1, "file questions are not split into web searches"
calls.clear()
bot("What is said in https://www.youtube.com/watch?v=abc?")
assert len(calls) == 1, "video questions are not split into web searches"

calls.clear()
agent.split = lambda _: []
agent.parse_question = lambda question: f"parsed {question}"
bot("x")
assert calls[0][0] == "parsed x", "the agent must work on the parsed question"
assert seen[-1] == "x\n(Read as: parsed x)", "the answer parser must see the question as asked"
agent.parse_question = lambda question: question

from llama_index.core.agent.workflow import ToolCall


class FakeHandler:
    async def stream_events(self):
        yield ToolCall(tool_name="web_search", tool_kwargs={"query": "x"}, tool_id="1")

    def __await__(self):
        yield from ()
        return "traced"


bot.agent.run = lambda prompt, **options: FakeHandler()
debug_log.DEBUG = True
debug_log.LOG = Path(tempfile.mkdtemp()) / "debug.jsonl"
out = io.StringIO()
with contextlib.redirect_stdout(out):
    assert bot("q\n(Attached file: a.mp3)") == "traced"
assert "[debug] call web_search({'query': 'x'})" in out.getvalue()
logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
assert [(e["kind"], e["question"]) for e in logged if e["kind"] in ("tool_call", "answer_parser")] == [("tool_call", "q\n(Attached file: a.mp3)"), ("answer_parser", "q\n(Attached file: a.mp3)")]
assert [e["arguments"] for e in logged if e["kind"] == "tool_call"] == [{"query": "x"}]
print("OK")
