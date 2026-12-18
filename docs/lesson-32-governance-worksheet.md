# Lesson 32: AI governance decision record

Optional reference. No exercise is required to follow the lesson.

| Record | Example: Langfuse Cloud tracing for customer calendars |
| --- | --- |
| Proposed change | Send traces from customer calendars to Langfuse Cloud. |
| Requirement and source | Example internal privacy rule: private event titles stay out of the trace export. Have legal and compliance identify any applicable external obligations separately. |
| Control | Export only approved fields, including attached trace details. |
| Evidence | In Lesson 29, a real export used a fictional calendar and selected fields. In the hypothetical trial in Lesson 32, the received trace contains no private event title. Neither establishes production access or retention. |
| Decision and owner | Hold the export for customer calendars. The release owner records the decision and names the owner of follow-up. |
| Reconsider and monitor | Verify trace access and retention against the requirements before reconsidering. Save the version, checks, results, and decision. Recheck on the agreed schedule and when the data or destination changes. |

The [NIST AI RMF Govern playbook](https://airc.nist.gov/airmf-resources/playbook/govern/) is a voluntary reference, not a determination of which regulations apply.
