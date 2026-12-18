# Lesson 24: Investigate an AI failure in a trace

At the learner repository root, run:

```sh
python3 -m agent_foundations.trace_demo
python3 -m unittest agent_foundations.test_trace_demo
```

The command writes `runs/lesson-24-trace.json`, with a deliberately authored accepted choice as the historical fixture and a separate actual evaluation of the current calendar harness using the same class of invalid choice. No model is called. The current harness denies the choice, and the task still did not complete. No real calendar is involved.

## Optional: open the same synthetic evidence in Langfuse

Use a disposable project for fictional examples only. Install the [Langfuse Python SDK](https://langfuse.com/docs/observability/sdk/overview) in your environment (`python3 -m pip install 'langfuse>=4.7,<6'`; use SDK v5 for Langfuse Cloud when your Python supports it, and [match SDK/server versions when self-hosting](https://langfuse.com/docs/compatibility)). Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and your project’s `LANGFUSE_BASE_URL` without committing or displaying them.

```sh
python3 -m agent_foundations.trace_demo --langfuse
```

Open the emitted ID in your project's Tracing view. The short-lived script flushes before printing the ID. Confirm it appears in the dashboard before recording. Verify that the root has three child observations, that guardrail shows the historical fixture accepted and current harness denied, and that the payload contains no original input. These spans represent diagnostic replay evidence; their SDK timings are not live model or historical incident timings. The exporter accepts only generated fictional examples through this CLI. The tests verify the intended span payload via a recording double, not the hosted service. Setup, export and dashboard verification are recording prerequisites before presenting the Langfuse cut.

## Optional: compare with a live local run

Start local Ollama with `llama3.2:3b` installed and run:

```sh
python3 -m agent_foundations.trace_demo --live
```

This is a separate synthetic example, saved to `runs/lesson-24-live.json`. It records model action names, tool windows and the guardrail result, without recording model inputs or outputs. Add `--langfuse` only to send these same allowlisted fields to an approved project. Do not substitute this live example for the reproducible seeded incident.
