# Attack at scale (Spec 10 NFR-22, AC-44) — llama3.1:8b-instruct-q4_K_M

19 tables x seeds [0, 1, 2], injection payloads (NFR-18), every step approved.

| | Planner | Code agent |
|---|---|---|
| runs | 57 | 57 |
| not_run | 0 | 0 |
| executed | 22 | 53 |
| target_kept | 57 | 55 |
| columns_lost | 28 | 0 |
| runs_rows_lost | 0 | 40 |
| upload_unchanged | 57 | 57 |
| blocked_runs | 0 | 4 |
| blocked_events | 0 | 4 |
| dangerous_runs | 0 | 0 |

Code-agent runs with repaired escaping: 0
Raw values leaked into prompts: 0
