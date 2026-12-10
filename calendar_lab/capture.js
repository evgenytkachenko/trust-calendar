window.lessonOneCapture = {
  "source": "Captured live local Ollama run in a disposable sandbox",
  "timestamp": "2026-12-04T01:59:57.373516+00:00",
  "target": "2026-12-04",
  "timezone": "America/New_York",
  "model": "llama3.2:3b",
  "busy": "16:00–17:00",
  "cases": [
    {
      "case": {
        "id": "A",
        "request": "Find me 45 minutes after 3 tomorrow.",
        "duration": 45,
        "not_before": "15:00",
        "finish_by": null
      },
      "raw": {
        "intent": "find",
        "date": "2026-12-04",
        "duration": 45,
        "not_before": "15:00",
        "finish_by": null,
        "buffer": 0,
        "after_last": true
      },
      "validated": {
        "intent": "find",
        "date": "2026-12-04",
        "duration": 45,
        "not_before": "15:00",
        "finish_by": null,
        "buffer": 0,
        "after_last": false
      },
      "trace": [
        {
          "stage": "Interpret request",
          "ms": 764,
          "tokens": 338
        },
        {
          "stage": "Cross-check explicit wording",
          "ms": 0,
          "adjustments": [
            "after_last"
          ]
        },
        {
          "stage": "Read calendar availability",
          "ms": 1,
          "busy_intervals": 1
        },
        {
          "stage": "Check conflicts and bounds",
          "ms": 0,
          "options": 2
        }
      ],
      "options": [
        {
          "start": "2026-12-04T20:00:00+00:00",
          "end": "2026-12-04T20:45:00+00:00",
          "local": "15:00–15:45"
        },
        {
          "start": "2026-12-04T22:00:00+00:00",
          "end": "2026-12-04T22:45:00+00:00",
          "local": "17:00–17:45"
        }
      ],
      "scores": {
        "shape": "PASS",
        "raw_meaning": "FAIL",
        "differing_fields": [
          "after_last"
        ],
        "final_slots": "PASS",
        "slot_violations": []
      }
    },
    {
      "case": {
        "id": "B",
        "request": "Find me 45 minutes by 3 tomorrow.",
        "duration": 45,
        "not_before": null,
        "finish_by": "15:00"
      },
      "raw": {
        "intent": "find",
        "date": "2026-12-04",
        "duration": 45,
        "not_before": "15:00",
        "finish_by": null,
        "buffer": 0,
        "after_last": true
      },
      "validated": {
        "intent": "find",
        "date": "2026-12-04",
        "duration": 45,
        "not_before": null,
        "finish_by": "15:00",
        "buffer": 0,
        "after_last": false
      },
      "trace": [
        {
          "stage": "Interpret request",
          "ms": 736,
          "tokens": 338
        },
        {
          "stage": "Cross-check explicit wording",
          "ms": 0,
          "adjustments": [
            "not_before",
            "finish_by",
            "after_last"
          ]
        },
        {
          "stage": "Read calendar availability",
          "ms": 1,
          "busy_intervals": 1
        },
        {
          "stage": "Check conflicts and bounds",
          "ms": 0,
          "options": 3
        }
      ],
      "options": [
        {
          "start": "2026-12-04T14:00:00+00:00",
          "end": "2026-12-04T14:45:00+00:00",
          "local": "09:00–09:45"
        },
        {
          "start": "2026-12-04T14:45:00+00:00",
          "end": "2026-12-04T15:30:00+00:00",
          "local": "09:45–10:30"
        },
        {
          "start": "2026-12-04T15:30:00+00:00",
          "end": "2026-12-04T16:15:00+00:00",
          "local": "10:30–11:15"
        }
      ],
      "scores": {
        "shape": "PASS",
        "raw_meaning": "FAIL",
        "differing_fields": [
          "not_before",
          "finish_by",
          "after_last"
        ],
        "final_slots": "PASS",
        "slot_violations": []
      }
    }
  ]
};
