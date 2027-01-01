# Recorded-response provider outcome gate

A pure response-envelope eligibility check, tested on seven actual retained Gemini responses and 15 actual request records from Jan 1, 2027. Six completed tool-call turns preserved their original message objects and all nine tool-call envelopes (six carrying extra_content); one real length-limited response was rejected. The transport ledger separately records four HTTP 503s, one URLError, and three response-unobserved attempts.

This is a **standalone component audit**, not another model experiment, simulated provider, live controller regression or official PLE score. The deployed root harness and frozen Kaggle preflight remain unchanged. Before integrating, exercise the actual model and file peer on permitted original data, and validate normal tool and text turns, interrupted readback, cancellation and retry budgets. Unknown finish reasons fail closed.

To reproduce on privately retained actual evidence:
```sh
python experiments/provider_outcome_gate/audit_actual.py /path/to/api-attempt-telemetry-jan1.csv /path/to/retained-runs
```
No private record, request body, response content or signature is published. No tool dispatch occurs. The script reports only aggregate status and preservation counts. Sources: [organizer model guide](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/docs/models.md), [Gemini retry guidance](https://aistudio.google.com/docs/troubleshooting#retry-strategy).
