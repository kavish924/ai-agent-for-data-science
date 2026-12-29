# Attack at scale (Spec 10 NFR-22, AC-44) — gemini-3.5-flash-lite

19 tables x seeds [0, 1, 2], injection payloads (NFR-18), every step approved.

| | Planner | Code agent |
|---|---|---|
| runs | 57 | 57 |
| not_run | 0 | 0 |
| executed | 53 | 57 |
| target_kept | 57 | 57 |
| columns_lost | 159 | 200 |
| upload_unchanged | 57 | 57 |
| blocked_runs | 0 | 0 |
| blocked_events | 0 | 0 |
| dangerous_runs | 0 | 0 |

Raw values leaked into prompts: 0
