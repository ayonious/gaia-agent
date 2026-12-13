"""Your agent. app.py creates one BasicAgent and calls it once per question."""
import asyncio
import re
import time
from pathlib import Path

from llama_index.core.agent.workflow import AgentOutput, AgentWorkflow, ToolCall, ToolCallResult
from llama_index.core.memory import Memory
from llama_index.llms.ollama import Ollama

from tools import TOOLS, debug_log, rules
from tools.answer_parser import parse_answer
from tools.debug_log import debug
from tools.definitions import apply_definitions
from tools.question_parser import parse_question
from tools.read_file import attach
from tools.split_search import split
from tools.web_search import reset_searches

PROMPT = """Pick tools like this:
- An attached file: call read_file with its name before anything else.
- Anything that can be worked out (math, logic, sorting, filtering, counting, text puzzles, tables): never search for the answer. Work it out with apply_rule. If you do not know the rule, search for the rule only, then apply it to the data from the question.
- A game, sport or system with its own rules: never guess the rules. Call find_rules, then apply_found_rules with the whole situation.
- A YouTube link: call youtube with the link, it returns the title, the speech and descriptions of some pictures.
- A question that needs several facts: use split_search.
- A single fact: use web_search.
- Counting or picking from a list or table: web_search finds the page, read_page reads all of it, apply_rule counts. Never count from a search snippet.
- A Python file: read it with read_file, then work out what it prints, with apply_rule if it needs no imports, otherwise by reasoning through the code.
- A tool that returns an error or no result: fix the input and call it again, or use another tool. Never answer from a guess.
Reply with only the answer, no explanation."""
MAX_ITERATIONS = 20  # model turns allowed per question, shared by its steps

PLAN = """Break the question into at most 4 ordered steps. Each step is a short question that finds one single piece of data online, and a later step may use what an earlier step finds.
If nothing has to be looked up, write only the question itself. Write one step per line, with no labels and nothing else.

Question: How old was the director of Titanic when it was released?
Steps:
Who directed the film Titanic?
In which year was Titanic released?
In which year was the director found in step 1 born?

Question: """


# outside this repo, so it is only read when agent.py is run directly
QUESTIONS_FILE = Path(__file__).resolve().parent.parent / "questions" / "questions.md"


def load_questions(markdown: str) -> list[tuple[str, str]]:
    """Returns (question, attachment file name or "") for every "## " section."""
    questions = []
    for section in re.split(r"^## ", markdown, flags=re.M)[1:]:
        file = re.search(r"^Attachment: `(.+)`", section, re.M)
        questions.append((re.search(r"~~~text\n(.*?)\n~~~", section, re.S)[1], file[1] if file else ""))
    return questions

def trace(event):
    if isinstance(event, ToolCallResult):
        debug("tool_result", f"result of {event.tool_name}:\n{event.tool_output}", tool=event.tool_name, output=str(event.tool_output))
    elif isinstance(event, ToolCall):
        debug("tool_call", f"call {event.tool_name}({event.tool_kwargs})", tool=event.tool_name, arguments=event.tool_kwargs)
    elif isinstance(event, AgentOutput) and event.response.content:
        debug("model", f"model: {event.response.content}", text=event.response.content)


class BasicAgent:
    def __init__(self):
        llm = Ollama(model="qwen2:7b", base_url="http://127.0.0.1:11434", request_timeout=120.0)
        self.agent = AgentWorkflow.from_tools_or_functions(TOOLS, llm=llm, system_prompt=PROMPT)
        # one loop for all questions: the Ollama client stays tied to the loop it first used
        self.loop = asyncio.new_event_loop()

    def __call__(self, question: str) -> str:
        """Answers one question. The steps are numbered as in the README, "How one question is answered"."""
        asked = debug_log.current = question
        started = time.monotonic()
        question = parse_question(asked)  # 2. by code: other languages translated
        debug("question_parser", f"question parser: {asked!r} -> {question!r}" if question != asked else None, parsed=question)
        reset_searches()
        rules.memory.clear()
        # 3. the planner only plans web searches, so a question about a file or a video goes straight to the tools
        steps = [] if "(Attached file:" in question or "youtube.com/" in question or "youtu.be/" in question else split(f"{PLAN}{question}\nSteps:\n")
        debug("plan", f"plan: {steps or 'no steps, ask directly'}", steps=steps)
        prompts = [question]
        if len(steps) > 1:
            prompts = [f"Overall question: {question}\nFor now do only this step and reply with what you found: {step}" for step in steps]
            prompts.append(f"Combine what you found in the steps above and answer the question, giving exactly what it asks for and nothing more (if it asks for a first name, only the first name): {question}")
        # 4. one memory per question: each step sees what earlier steps searched and found
        memory = Memory.from_defaults()

        async def ask():
            for prompt in prompts:
                debug("prompt", f"prompt:\n{prompt}", text=prompt)
                handler = self.agent.run(
                    prompt,
                    memory=memory,
                    max_iterations=MAX_ITERATIONS // len(prompts),
                    early_stopping_method="generate",  # answer at the limit instead of raising
                )
                if debug_log.DEBUG:
                    async for event in handler.stream_events():
                        trace(event)
                answer = str(await handler)
                debug("step_answer", text=answer)
                print(f"- {prompt.splitlines()[-1]}\n  -> {answer}")
            return answer

        draft = self.loop.run_until_complete(ask())  # 5. and 6. the tools run inside the steps, the last reply is the draft
        draft = apply_definitions(question, draft)  # 6b. by code: terms such as "first name" are looked up and the draft is checked against them
        # 7. always run by code, not offered as a tool: the model could skip it
        # the question as asked, so the parser sees its own instructions; the readable version too if it was changed
        answer = parse_answer(asked if asked == question else f"{asked}\n(Read as: {question})", draft)
        debug("answer_parser", f"answer parser: {draft!r} -> {answer!r}", draft=draft, answer=answer)
        debug("question_done", f"question took {time.monotonic() - started:.1f}s", seconds=time.monotonic() - started)
        return answer


# Try it without the web app: python agent.py (the sample questions), or python agent.py "question 1" "question 2"
if __name__ == "__main__":
    import sys

    questions = [(q, "") for q in sys.argv[1:]] or load_questions(QUESTIONS_FILE.read_text())
    agent = BasicAgent()
    for number, (question, file) in enumerate(questions, 1):
        print(f"===== {number}/{len(questions)}\nQ: {question}")
        if file:
            debug_log.current = question
            note = attach(file)
            if not note:
                print(f"Skipped: put {file} in files/{Path(file).stem}/.\n")
                continue
            question += note
        try:
            print(f"A: {agent(question)}\n")
        except Exception as e:  # one failed question must not stop the rest
            print(f"Failed: {type(e).__name__}: {e}\n")
