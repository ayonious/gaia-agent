---
title: Template Final Assignment
emoji: 🕵🏻‍♂️
colorFrom: indigo
colorTo: indigo
sdk: gradio
sdk_version: 5.25.2
app_file: app.py
pinned: false
hf_oauth: true
# optional, default duration is 8 hours/480 minutes. Max duration is 30 days/43200 minutes.
hf_oauth_expiration_minutes: 480
---

# gaia-agent

An agent for the Hugging Face Agents Course final assignment. It runs on local models through [Ollama](https://ollama.com), so run it on your own machine: a hosted Space cannot reach Ollama.

- `agent.py`: the agent
- `tools/`: its tools. Two always run, whatever the model decides: `question_parser.py` first (turns backwards text around and translates other languages to English) and `answer_parser.py` last (cuts the reply down to the bare answer, following any answer instructions in the original question)
- `app.py`: web page that answers all course questions and submits them

## Setup

You need Python 3.10 or newer (tested with 3.12) and Ollama running.

```sh
ollama pull qwen2:7b
ollama pull qwen2.5vl:3b   # reads images and video
python3.12 -m venv .venv
source .venv/bin/activate   # fish: source .venv/bin/activate.fish
pip install -r requirements.txt "gradio[oauth]"
```

## Test the agent

Self-checks, without models or network:

```sh
python test_agent.py
for t in answer_parser apply_rule question_parser read_file rules split_search web_search youtube; do python -m tools.$t; done
```

In fish, the loop is `for t in answer_parser apply_rule question_parser read_file rules split_search web_search youtube; python -m tools.$t; end`.

Ask your own questions, using the real model and web search:

```sh
python agent.py "What is 17 * 23?" "Who directed the film Titanic?"
```

## Debug mode

Set `AGENT_DEBUG=1` to print the plan, each prompt, every tool call with its arguments, what the tool returned and what the model said:

```sh
env AGENT_DEBUG=1 python agent.py "Who directed the film Titanic?"
```

It works the same with `app.py`; the steps appear in the terminal.

The same steps are saved for processing in `logs/debug-<date>-<time>.jsonl`, one file per run and one JSON object per line. Each object has `time`, `question` (as asked) and `kind`, plus fields that depend on the kind:

| kind | fields |
|---|---|
| `question_parser` | `parsed` |
| `plan` | `steps` |
| `prompt` | `text` |
| `tool_call` | `tool`, `arguments` |
| `tool_result` | `tool`, `output` |
| `model` | `text` |
| `step_answer` | `text` |
| `answer_parser` | `draft`, `answer` (`answer` is what gets submitted) |

For example, to list what was submitted: `jq -r 'select(.kind=="answer_parser") | [.question, .answer] | @tsv' logs/*.jsonl`

## Run for the final answer

This submits your answers to the course leaderboard.

1. Push your latest code to https://github.com/ayonious/gaia-agent and keep it public. The submission links to it.
2. Log in once with a token from https://huggingface.co/settings/tokens:
   ```sh
   hf auth login
   ```
3. Start the app:
   ```sh
   python app.py
   ```
4. Open http://127.0.0.1:7860, log in, and click **Run Evaluation & Submit All Answers**.

The questions run one at a time and can take a long while. Progress is printed in the terminal; the score appears on the page when all are done.
