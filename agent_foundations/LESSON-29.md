# Lesson 29 · Diagnose an AI failure in Langfuse

Use the same Python calendar agent and revised instructions from Lesson 26. The calendar is fictional and read-only. The model runs in Ollama on the same computer. This lab instruments one request and keeps Lesson 26’s report untouched.

If `python3` is missing, install [Python 3](https://www.python.org/downloads/), reopen Terminal, and run `python3 --version`. Activate this lesson’s virtual environment before running the demo.

## Set up Lesson 29

### 1. Get Ollama and the practice model running

Install [Ollama](https://ollama.com/download) if you don’t have it. Launch the app, or run `ollama serve` in a separate terminal if your installation doesn’t start the server automatically. From the course root, the folder that contains `agent_foundations/`, run:

```sh
ollama pull llama3.2:3b
ollama list
```

Look for `llama3.2:3b` in the list. The lesson connects to Ollama on your computer.

### 2. Install the Langfuse Python SDK

Use Python **3.11 or newer** for the dashboard route. Check the version first. These commands are for macOS or Linux and use a separate environment for this lesson:

```sh
python3 --version
python3 -m venv "$HOME/.venvs/ai-trust-lesson29"
source "$HOME/.venvs/ai-trust-lesson29/bin/activate"
python3 -m pip install "langfuse==5.3.0"
python3 -m pip check
```

If `python3 --version` reports an older version, install a current [Python 3 release](https://www.python.org/downloads/) and use that interpreter to create the environment. On the course recording Mac, the SDK is already installed at `advanced_tools/.venv/bin/python`.

### 3. Connect to the dashboard

Open [Langfuse Cloud](https://langfuse.com/cloud) and sign up or sign in. Choose your region, create an organization if prompted, and make a project called `AI Trust Lesson 29` for fictional data only. In the project, open **Settings → API Keys → Create new API keys**. Name the key `Lesson 29`, select **Application**, and choose an expiration. Keep the public key, secret key, and base URL from the setup dialog handy. The secret is shown only once. If you use Cloud, there’s no Langfuse server to install. An existing self-hosted project also works; [self-hosting](https://langfuse.com/self-hosting) is optional and outside this lab.

Paste this whole block into the **same Terminal tab** you’ll use for the demo. Enter each value at its prompt. The secret input is hidden, and the block confirms whether all three values are set without printing them.

```sh
{
  printf 'Langfuse base URL: '
  IFS= read -r LANGFUSE_BASE_URL
  printf 'Langfuse public key: '
  IFS= read -r LANGFUSE_PUBLIC_KEY
  printf 'Langfuse secret key (hidden): '
  IFS= read -rs LANGFUSE_SECRET_KEY
  printf '\n'
  export LANGFUSE_BASE_URL LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY
  if [ -n "$LANGFUSE_BASE_URL" ] && [ -n "$LANGFUSE_PUBLIC_KEY" ] && [ -n "$LANGFUSE_SECRET_KEY" ]; then
    printf 'All three Langfuse settings are loaded in this terminal.\n'
  else
    printf 'A Langfuse setting is missing. Run this block again.\n'
  fi
}
```

Use the base URL shown in the project setup, for example `https://us.cloud.langfuse.com` for US or `https://cloud.langfuse.com` for EU. The keys and base URL must belong to the same project region. Use the base URL only, without a project path or API suffix. Keep this step off camera and never paste keys into a repo or chat. See [Langfuse setup](https://langfuse.com/docs/observability/get-started) and [region URLs](https://langfuse.com/security/data-regions).

### 4. Run the demo and find your trace

With the environment active, run from the course root:

```sh
python3 -m agent_foundations.lesson29 --langfuse
```

On the course recording Mac, use `advanced_tools/.venv/bin/python -m agent_foundations.lesson29 --langfuse` with the same project environment variables.

Open the same project in Langfuse, go to **Tracing**, and find the trace whose ID matches the one Terminal printed. It’s named `lesson-29-afternoon-full`. Wait for the trace to appear and refresh if needed. Open the matching result and verify that it includes the calendar lookups, model decisions, and guardrail summary. An export message alone does not confirm ingestion.

- **SDK missing:** Activate the lesson’s environment and rerun the SDK installation with `python3 -m pip`.
- **Missing Langfuse settings:** Rerun step 3 in the current Terminal tab. Browser sign-in doesn’t set these variables. In a new tab, reactivate the environment, then repeat step 3 before running the demo.
- **Authentication check failed:** Verify the project key pair and base URL. Check that you’re in the same Terminal session where you exported them.
- **Model error:** Confirm Ollama is running and `ollama list` shows `llama3.2:3b`. The demo does not substitute a prepared response.
- **Trace missing:** Confirm you’re viewing the project that issued the keys, clear dashboard filters, and look for the exact trace ID.

### What to look for

In the live rehearsal, the first lookup returned `p1` (10:00 a.m.). The model asked for the afternoon, found no slots there, and stopped. The guardrail showed `pass` and the calendar was unchanged, even though the agent failed to offer the expected time. A new run can behave differently. Follow the steps in the trace you actually collected.

The trace contains example slot and window IDs, selected model decisions, case/version details, and outcomes. It excludes raw prompts, raw model replies, event titles, and calendar records. The guardrail entry summarizes the result; its duration is not a guardrail timing measurement.

## Run it without a Langfuse account

From the course root, with Ollama running and the model downloaded:

```sh
python3 -m agent_foundations.lesson29
```

This still calls local Llama and prints the trace fields in Terminal. It needs no Langfuse SDK, project, or keys, and sends nothing to a dashboard.

## Follow along in the source

- `agent_foundations/lesson29.py`, lines 45–50 (lookup), 52–62 (model call), 15–21 (allowlisted fields), and 65–79 (root and guardrail result).
- `agent_foundations/paired_eval.py`, lines 10–15 (same fictional case).
- `agent_foundations/test_lesson29.py` (expected offer, observed miss, and privacy checks).

```sh
python3 -m unittest agent_foundations.test_lesson29
```

**Recording gate:** two live local rehearsals reproduced the missed morning offer. The SDK export was tested separately against a local HTTP receiver. Verify the matching trace in the practice project before recording the dashboard. Label any dashboard footage taken from a rehearsal and show its own trace ID. The local route is for practice; it does not verify the dashboard.

[Langfuse SDK instrumentation](https://langfuse.com/docs/observability/sdk/instrumentation)
