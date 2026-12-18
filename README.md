# Trust Calendar

A local practice calendar for the [AI Trust Engineering course](https://www.youtube.com/@HyperAgileQE) from Hyper-Agile Quality Engineering. Compare what a model understood with the time slots an application actually offered. The sandbox starts empty, uses SQLite, and never connects to a personal calendar.

## Local setup

1. Install [Python 3.10 or later](https://www.python.org/downloads/) and download or clone this repository. Open a terminal in the folder that contains `calendar_lab`.
2. To try the saved example, start the app without installing a model:

   ```sh
   python3 -m calendar_lab.app --open-browser
   ```

   If it doesn't open, go to <http://127.0.0.1:8791/> on the same computer. Expand **Optional: replay the saved Lesson 1 example**, then click **Replay the “by 3” mistake**. Stop the app with Ctrl+C.
3. To make fresh requests, install and start [Ollama](https://ollama.com/download). Pull the model used in the video:

   ```sh
   ollama pull llama3.2:3b
   ```

   If Ollama isn't already running, start the app or run `ollama serve` in another terminal. You can start Trust Calendar using the same command as before. No API key or Python virtual environment is needed. On Windows, use `py -3` instead of `python3`. If Python can't find named time zones, install the time-zone database with `py -3 -m pip install tzdata`.

## Lesson 1: Run your first AI eval

Set the app time zone to **America/New_York**, create a busy block tomorrow from **4:00 to 5:00 p.m.**, and try the two requests separately:

- `Find me 45 minutes after 3 tomorrow.`
- `Find me 45 minutes by 3 tomorrow.`

Compare **What Llama understood** with **What the calendar used**. No need to book a time. Fresh responses may differ from the video; the saved replay above shows the captured mistake.

With Ollama running, score fresh model responses and their suggested times:

```sh
python3 -m calendar_lab.lesson_one
```

### Reproduce the October dates shown in the video

The date flag treats October 12, 2026 as today in this practice run. In both the calendar and the eval, “tomorrow” is Tuesday, October 13 in America/New_York.

For the browser demo, use a new data directory so the practice date stays separate from your normal calendar. On macOS or Linux:

```sh
python3 -m calendar_lab.app --demo-date 2026-10-12 --port 8793 --data-dir "$(mktemp -d)" --open-browser
```

Add a busy block from 4:00 to 5:00 p.m. on October 13 for the browser demo. The eval creates its own temporary calendar and adds that block for you:

```sh
python3 -m calendar_lab.lesson_one --demo-date 2026-10-12
```

Without the flag, the normal setup uses your current local date.

## Lesson 2: Same request, different results

From the repo root, run the request five times at each temperature using the same five seeds. Score the files from those runs without calling Llama again:

```sh
python3 runs/lesson-two-variability/record.py run --temperature 0.95 --output high.jsonl
python3 runs/lesson-two-variability/record.py run --temperature 0 --output zero.jsonl
python3 runs/lesson-two-variability/record.py score high.jsonl zero.jsonl
```

The script uses a fixed practice date and a busy block from 11:00 to 11:30 a.m. The eval checks the offered times and whether the model added an unrequested buffer. It does not score every aspect of the interpretation or rank slots by their distance from noon.

## Lesson 3: Same score, different evidence

The reports in Lesson 3 are illustrative. You can follow along without installing Trust Calendar or running a model.

## Lessons 4–7: Evaluation foundations

These lessons use examples shown in the course and don’t require running software. The [Judge Lab](https://github.com/evgenytkachenko/judge-course-lab) contains the live and offline exercises for Lessons 8–11.

## Lessons 12–19: Tool workflows and guardrails

From the repository root, run each lesson with Python 3.10 or later. These demos use synthetic data in an in-memory calendar. They don’t call a model, use credentials, or connect to a real calendar. All booking effects are local and disappear when the script exits. On a system without time-zone data, run `python3 -m pip install tzdata`.

| Lesson | Command | What to look for |
|---|---|---|
| 12 · Ask for a tool call you can check | `python3 -m trust_agent.lesson12` | A well-formed time window can still be the wrong window. |
| 13 · Test the calendar rule without the model | `python3 -m trust_agent.lesson13` | An overlap, an exact boundary, and a deliberately wrong expectation used as a negative control (`--negative-control`). |
| 14 · Follow one decision through the trace | `python3 -m trust_agent.lesson14` | The trace shows why one time is skipped and a later time is proposed without a booking. |
| 15 · Check what actually changed | `python3 -m trust_agent.lesson15` | A proposal leaves records unchanged. An approved practice booking adds exactly one event. |
| 16 · Give the assistant only the access it needs | `python3 -m trust_agent.lesson16` | A read-only caller can check availability but cannot book, even with approval. |
| 17 · Approve the exact action | `python3 -m trust_agent.lesson17` | Only the booking that matches the approved proposal changes the calendar. |
| 18 · Keep document text out of approval decisions | `python3 -m trust_agent.lesson18` | Two fixed booking calls remain pending without approval. No model reads the notes in this test. |
| 19 · Recover without doing the same thing twice | `python3 -m trust_agent.lesson19` | After a simulated lost response, the saved request ID replays the result without adding a second event. If the ID is missing, stop for review. |

## Lessons 20–29: Agent behavior, release decisions, and traces

Start with the [agent learner guide](agent_foundations/README.md). It separates live local model runs from prepared evidence and links to the [Langfuse setup for Lesson 29](agent_foundations/LESSON-29.md#set-up-lesson-29).

For Lesson 28, open [the robustness walkthrough](trust_agent/lesson28_experiments.py#L60-L93). Run the live requests with Ollama and save their responses before making the formatting change:

```sh
capture="$(mktemp -d)/lesson-28-llama.json"
python3 -m trust_agent.lesson28_experiments robustness --capture "$capture"
```

On line 80, change `tool_args = raw` to `tool_args = normalize_times(raw)` and save. Replay the same recorded responses so the comparison tests only the code change:

```sh
python3 -m trust_agent.lesson28_experiments robustness --replay "$capture"
```

Restore the original line afterward. Fresh model responses may be formatted differently. The video discusses security examples without running security attacks.

## Lesson 32: Make AI governance practical

The finale requires no setup. Use the [optional governance decision-record worksheet](docs/lesson-32-governance-worksheet.md) to separate what a fictional test proved from what a customer rollout would still require.

## Offline checks

```sh
python3 -m unittest discover -s calendar_lab -t . -v
python3 -m unittest discover -s runs/lesson-two-variability -v
```

The app serves only on loopback. The live model receives the request text and date context, not your calendar entries. Use synthetic information in the demo.
