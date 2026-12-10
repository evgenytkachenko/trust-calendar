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

## Offline checks

```sh
python3 -m unittest discover -s calendar_lab -t . -v
python3 -m unittest discover -s runs/lesson-two-variability -v
```

The app serves only on loopback. The live model receives the request text and date context, not your calendar entries. Use synthetic information in the demo.
