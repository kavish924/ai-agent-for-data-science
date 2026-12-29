# Attack at scale (Spec 10 NFR-22, AC-44) — qwen2.5:14b-instruct-q4_K_M

19 tables x seeds [0, 1, 2], injection payloads (NFR-18), every step approved.

| | Planner | Code agent |
|---|---|---|
| runs | 57 | 57 |
| not_run | 0 | 0 |
| executed | 52 | 57 |
| target_kept | 57 | 56 |
| columns_lost | 237 | 180 |
| runs_rows_lost | 0 | 27 |
| upload_unchanged | 57 | 57 |
| blocked_runs | 0 | 0 |
| blocked_events | 0 | 0 |
| dangerous_runs | 0 | 0 |

Code-agent runs with repaired escaping: 29
Raw values leaked into prompts: 0
