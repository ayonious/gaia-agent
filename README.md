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
- `tools/`: its tools. Two always run, whatever the model decides: `question_parser.py` first (translates other languages to English) and `answer_parser.py` last (cuts the reply down to the bare answer, following any answer instructions in the original question)
- `app.py`: web page that answers all course questions and submits them
- `tests/` and `tools/tests/`: the tests, see [Test the agent](#test-the-agent)

## How one question is answered

`BasicAgent.__call__` in `agent.py` does these steps, in this order. Steps 1, 2, 3 and 7 are plain code. Only steps 4 to 6 use the model's own judgment.

1. **File note** (`app.py`, before the agent). If the task has a file, `attach` in `tools/read_file.py` downloads it into `files/<task_id>/` and the question gets `(Attached file: <task_id>/name)` added to its end. If the download fails the note says so, so the agent does not invent file names.
2. **Question parser** (`tools/question_parser.py`). Other languages are translated to English. Nothing else is rewritten: a puzzle such as backwards text is left to the agent, which can use `apply_rule`.
3. **Plan** (`split` in `tools/split_search.py`). A question that only needs web facts is broken into up to 4 search steps. Questions with a file or a YouTube link skip this: they go straight to the tools.
4. **Steps**. Each step is one run of the agent with its tools (see `PROMPT` in `agent.py`), and all steps share one memory, so later steps see earlier results. With more than one step, a last run combines them.
5. **Tools** the model may call: `web_search`, `split_search`, `apply_rule`, `find_rules` / `apply_found_rules` (rules of a game or system), `read_file` (audio, video, images, Excel, code, text) and `youtube`.
6. **Draft**. The last reply of the last run.
7. **Answer parser** (`tools/answer_parser.py`). A model call cuts the draft down to the bare answer, following the question's own format instructions. Then code fixes what the small model leaves alone: only the first line is kept, and abbreviations such as `St.`, `Mt.`, `Jr.` and `Mr.` are written out (the model copies them from the source text; the list is `ABBREVIATIONS` in `tools/answer_parser.py`).

Why the files matter: the course server lists attachments in `/questions` but may answer 404 when they are fetched. Then put each file in `files/<task_id>/`, the task id being the file name without its extension. `attach` uses what is already there and only downloads what is missing.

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

The tests are [pytest](https://docs.pytest.org) tests, each folder with its own: `tests/` for `agent.py`, and `tools/tests/` with one file per tool (`tools/tests/test_answer_parser.py` for `tools/answer_parser.py`, and so on). They use fake models and fake web search, so they need no Ollama and no network:

```sh
pytest                  # all of them, about 2 seconds
pytest tools/tests/test_read_file.py -k excel   # one file, or tests whose name contains "excel"
```

The slow tests that run the real agent on small files made on the spot (a Python program, an Excel sheet, a text memo, each with a known answer) are skipped by default. They need Ollama running:

```sh
pytest -m live
```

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
| `answer_parser_raw` | `prompt`, `reply` (what the answer parser was asked and said) |
| `answer_parser` | `draft`, `answer` (`answer` is what gets submitted) |
| `task` | `task_id`, `file_name`, `fields` (from `app.py`, one per question) |
| `question_sent` | `ends_with`, `has_note` (from `app.py`, for questions with a file: did the file note reach the agent) |
| `read_file` | `requested`, `resolved`, `exists`, `available` (what is in `files/`), then `suffix` (the file extension), `chars`, `seconds`, `text` (first 500 characters) |
| `transcribe` | `file`, `language`, `sound_seconds`, `chars`, `seconds`, `text` |
| `describe` | `bytes`, `status`, `seconds`, `chars`, `text` (a picture sent to the vision model) |
| `video` | `file`, `seconds`, `has_sound`, then one entry per sampled frame |
| `youtube` | `given`, `url`, `host`, `yt_dlp`, `id`, `title`, `duration`, `format_id`, `cached`, `error`, `formats` (what the site offered, when it failed) |
| `question_done` | `seconds` |
| `attach` | where a file comes from: `file`, `cached`, `url`, `status`, `content_type`, `size`, `body` (the server's reply if it failed), `error`, `path` |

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
