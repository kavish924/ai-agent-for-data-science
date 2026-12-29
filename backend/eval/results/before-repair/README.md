# Qwen 2.5 14B code-agent results before the escaping repair

First RQ3 and attack results (commit `6ff84bc`), scored before Spec 10 AC-49. 50 of the 51 failed
code-agent runs (21 attack, 29 of 30 benchmark) failed only because the code's line breaks arrived as a
literal `\n`. The repair was added after seeing these numbers, so the paper reports both.
`eval.paper` shows them as "before repair" rows.
