---
paths:
  - "v2/api/mise_v2/**"
  - "v2/api/evals/**"
  - "v2/ops/**"
---

# AI code in v2

- Get every model from `ai.model(kind, purpose=...)` and pass its logger as a callback. That one door gives the cost log (`ai_calls`), the daily spending cap and the test stand-in. Kinds: `chat` and `light` run Haiku, `main` runs Sonnet (the kitchen agent).
- Every AI feature has a plain fallback that keeps the product working when Claude is unavailable: numbers-only kitchen brief, template win-back email, an offer to reach a person in chat. Catch broadly around the call and keep going.
- Chat tools share one database session and LangChain may run them in parallel; `build_tools` serialises them with a lock. Put new tools in that list.
- Member chats stay inside the app: tracing is forced off in `config.py` unless `MISE_ALLOW_TRACING=1`.
- Tests use `ScriptedChat` from `tests/fakes.py` and `MISE_NO_AI=1`; they never call the API. Measure real model behaviour with the evals instead: add a case to `evals/chat_scenarios.json` or `evals/complaint_tags.json` for each behaviour you change, then run `make evals-ai` (about $0.03).
- Scores and their cost go in `eval_runs`; the staff Evals page reads them.
