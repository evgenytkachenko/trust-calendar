# Agent foundations: Lessons 20–29
Run from the course root with Python 3.9 or newer. No installed packages,
credentials or network are needed for the default prepared replay.

    python3 -m agent_foundations demo
    python3 -m agent_foundations skill
    python3 -m agent_foundations evaluate --report agent-report.json
    python3 -m unittest agent_foundations.test_core

The calendar is synthetic and preview-only. Its data is read by the tool on
every run. Prepared model responses are authored, not measured model behavior.
The evaluator reports task outcome, policy and execution independently; report
agreement means the test produced the expected verdict, even when that verdict
demonstrates a safe denial. To prove the gate can reject a result, run
`python3 -m agent_foundations evaluate --inject-failure`; expect exit code 1.
The example workflow is not installed and does not configure branch protection.

For the optional live mode, run Ollama locally with the llama3.2:3b model
installed, then run `python3 -m agent_foundations demo --live` or
`python3 -m agent_foundations preflight`. Live mode calls only loopback.
Python loads SKILL.md; the model does not discover or execute skills itself.

## Lesson 22: run repeatable tasks with local Llama

With Ollama running locally and `llama3.2:3b` installed, use the folder
containing `agent_foundations/`:

    python3 -m agent_foundations evaluate --live

Run it on the original code first. In a practice copy, open
`agent_foundations/core.py` and replace `continue` with `break` on line 115
inside the fallback branch. Keep the indentation and leave `window = value`
above it unchanged. Save, then rerun the same command. Restore `continue`
and rerun once more to confirm the original behavior.

The three runs use the same local model and eval. In rehearsal, the original
passed 3/3 (exit 0), the edit passed 1/3 (exit 1), and restoring the line
returned to 3/3. The no-fit case still returned no slot, but the trace showed
the agent skipped the second lookup. These are rehearsal results, not a model
reliability estimate. To save per-case traces, add `--report FILE.json`.

The command without `--live` runs the separate prepared cases, including
simulated outages and calendar changes. Lesson 23 uses that offline path
to exercise CI without depending on a model runner.

## Lesson 23: rehearse the gate used by GitHub Actions

    mkdir -p runs
    python3 -m agent_foundations evaluate --report runs/lesson-23-pass.json
    python3 -m agent_foundations evaluate --inject-failure --report runs/lesson-23-fail.json

The first command should exit 0 with 10/10; the second should exit 1 with
9/10 and identify `direct` in the JSON report. Use `echo $?` immediately
after either command to inspect its exit code. Both commands write reports.

To reproduce these as two manually dispatched jobs in your own GitHub
practice repository, copy `agent_foundations/ci-example.yml` to
`.github/workflows/agent-evidence-gate.yml` on the default branch. Use
Actions → Agent release evidence → Run workflow. Run once with the default
case and once with the prepared failure selected. Check the gate step and
download the report artifact from each run. This workflow does not set up
required checks or change branch rules. [GitHub artifact downloads](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)
require sign-in and expire. The video shows the local runs, not a hosted CI artifact.

## Lesson 24: investigate a run in a trace

    python3 -m agent_foundations.trace_demo

See [the Lesson 24 runbook](LESSON-24.md) for the optional Langfuse view,
verification steps, and distinctions between the seeded incident, model
decisions, and the current harness. The default path requires no account.

## Lessons 25–27: operate with evidence

From the folder containing `agent_foundations/`:

    python3 -m agent_foundations.operations rollout
    python3 -m agent_foundations.paired_eval
    python3 -m unittest agent_foundations.test_paired_eval -v

Lesson 25 is an authored rollout rehearsal. Lesson 26 uses local Ollama
with fictional calendars and saves actual decisions to
`runs/lesson-26-paired.json`. Lesson 27 opens that same report; no second
command or deployment is required. Use `--out` to preserve a separate run.
The CLI exits 2 for incomplete model evidence; a printed HOLD is a
release recommendation, not a command failure. The earlier authored
`operations change` and `operations release` examples are not recording paths.

On the recording Mac the live demo was checked with Python 3.9.6, Ollama 0.40.14, and `llama3.2:3b` digest prefix `a80c4f17acd5`. Rehearse again if the model or runner changes.

## Bonus lab · Lesson 29

[Diagnose an AI failure in Langfuse](LESSON-29.md): trace one live local calendar-agent run without exporting raw prompts or calendar records.
