import json

import pytest
from llama_index.core.agent.workflow import ToolCall

import agent
from tools import debug_log


class FakeWorkflow:
    """Stands in for the model: records every prompt and answers "answer N"."""
    def __init__(self):
        self.calls = []

    async def run(self, prompt, **options):
        self.calls.append((prompt, options))
        return f"answer {len(self.calls)}"


@pytest.fixture
def bot(monkeypatch):
    """An agent with a fake model, no question parsing, and an answer parser that records what it got."""
    bot = agent.BasicAgent()
    bot.agent = FakeWorkflow()
    bot.parsed, bot.seen = [], []
    monkeypatch.setattr(agent, "parse_question", lambda question: question)
    monkeypatch.setattr(agent, "parse_answer", lambda question, draft: bot.parsed.append(draft) or bot.seen.append(question) or draft)
    monkeypatch.setattr(agent, "split", lambda _: [])
    monkeypatch.setattr(agent, "apply_definitions", lambda question, draft: draft)
    return bot


def test_steps_share_memory_and_only_the_last_reply_is_parsed(bot, monkeypatch):
    monkeypatch.setattr(agent, "split", lambda _: ["step one", "step two"])
    calls = bot.agent.calls
    assert bot("big question") == "answer 3"  # 2 steps, then the combining run
    assert bot.parsed == ["answer 3"]
    assert [p.split(": ")[-1] for p, _ in calls] == ["step one", "step two", "big question"]
    assert len({id(o["memory"]) for _, o in calls}) == 1
    assert sum(o["max_iterations"] for _, o in calls) <= agent.MAX_ITERATIONS


def test_nothing_to_split_asks_the_question_as_it_is_with_fresh_memory(bot):
    bot("first?")
    first_memory = bot.agent.calls[0][1]["memory"]
    bot.agent.calls.clear()
    assert bot("2+2?") == "answer 1" and bot.agent.calls[0][0] == "2+2?"
    assert bot.agent.calls[0][1]["memory"] is not first_memory


@pytest.mark.parametrize("question", ["what is said?\n(Attached file: a.mp3)", "What is said in https://www.youtube.com/watch?v=abc?"])
def test_file_and_video_questions_are_not_split_into_web_searches(bot, monkeypatch, question):
    monkeypatch.setattr(agent, "split", lambda _: ["must not", "be used"])
    bot(question)
    assert len(bot.agent.calls) == 1


def test_agent_works_on_the_parsed_question_and_parser_sees_the_original(bot, monkeypatch):
    monkeypatch.setattr(agent, "parse_question", lambda question: f"parsed {question}")
    bot("x")
    assert bot.agent.calls[0][0] == "parsed x"
    assert bot.seen[-1] == "x\n(Read as: parsed x)"


def test_sample_questions_file_is_read():
    sample = "# Title\n\n## 1\n\n~~~text\nfirst\nline two\n~~~\n\n## 2\n\nAttachment: `x.png`\n\n~~~text\nsecond\n~~~\n"
    assert agent.load_questions(sample) == [("first\nline two", ""), ("second", "x.png")]


def test_debug_mode_prints_and_logs_each_step(bot, monkeypatch, tmp_path, capsys):
    class FakeHandler:
        async def stream_events(self):
            yield ToolCall(tool_name="web_search", tool_kwargs={"query": "x"}, tool_id="1")

        def __await__(self):
            yield from ()
            return "traced"

    bot.agent.run = lambda prompt, **options: FakeHandler()
    monkeypatch.setattr(debug_log, "DEBUG", True)
    monkeypatch.setattr(debug_log, "LOG", tmp_path / "debug.jsonl")
    question = "q\n(Attached file: a.mp3)"
    assert bot(question) == "traced"
    assert "[debug] call web_search({'query': 'x'})" in capsys.readouterr().out
    logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
    assert [(e["kind"], e["question"]) for e in logged if e["kind"] in ("tool_call", "answer_parser")] == [("tool_call", question), ("answer_parser", question)]
    assert [e["arguments"] for e in logged if e["kind"] == "tool_call"] == [{"query": "x"}]


def test_the_draft_is_checked_against_definitions_before_it_is_parsed(bot, monkeypatch):
    monkeypatch.setattr(agent, "apply_definitions", lambda question, draft: f"{draft} checked")
    bot("q?")
    assert bot.parsed == ["answer 1 checked"]
